"""
Job Application Pipeline — Orchestrator

Two-phase flow designed for Telegram (Lyra) integration,
also usable standalone via CLI.

Phase A — Trigger:
  User sends job link + company/person →
  Pipeline detects trigger, saves state, returns clarification questions.

Phase B — Execute:
  User replies with choice (1/2/3) and optional tone hint →
  Background pipeline fetches context, calls Sonnet, creates Gmail drafts.

State: /tmp/jap-state.json (configurable, 30-min TTL)
"""

import json
import os
import re
import subprocess
import sys
import time

STATE_FILE = os.environ.get('JAP_STATE_FILE', '/tmp/jap-state.json')
PIPELINE_LOG = os.environ.get('JAP_LOG_FILE', '/tmp/jap-pipeline.log')
STATE_TTL_MIN = int(os.environ.get('JAP_STATE_TTL_MIN', '30'))

# ---------------------------------------------------------------------------
# Regex patterns
# ---------------------------------------------------------------------------

_JOB_TRIGGER_RE = re.compile(
    r'(?:apply(?:ing)?\s+to\b'
    r'|job\s+(?:link|post|opening|at)\b'
    r'|cover\s+letter\s+(?:for|to)\b'
    r'|draft\s+.*?outreach\s+(?:to|for)\b'
    r'|linkedin\.com/jobs'
    r'|write\s+.*?cover\s+letter\b'
    r'|message\s+.*?(?:and|plus)\s+cover\s+letter\b)',
    re.IGNORECASE,
)

_CLARIFICATION_REPLY_RE = re.compile(
    r'^(?:[1-3]'
    r'|both'
    r'|outreach(?:\s+only)?'
    r'|cover(?:\s+letter)?(?:\s+only)?'
    r'|message(?:\s+only)?'
    r')(?:\s+.{0,120})?$',
    re.IGNORECASE,
)

_URL_RE = re.compile(r'https?://[^\s]+', re.IGNORECASE)


# ---------------------------------------------------------------------------
# Input detection
# ---------------------------------------------------------------------------

def is_job_trigger(msg: str) -> bool:
    """Return True if the message looks like a new job application request."""
    return bool(_JOB_TRIGGER_RE.search(msg))


def is_clarification_reply(msg: str) -> bool:
    """Return True if the message looks like a reply to clarification questions."""
    return bool(_CLARIFICATION_REPLY_RE.match(msg.strip()))


def has_recent_state(state_file: str = STATE_FILE, ttl_min: int = STATE_TTL_MIN) -> bool:
    """Return True if there's a pending (non-expired) state file."""
    if not os.path.exists(state_file):
        return False
    age_min = (time.time() - os.path.getmtime(state_file)) / 60
    return age_min < ttl_min


# ---------------------------------------------------------------------------
# Input extraction
# ---------------------------------------------------------------------------

def _extract_url(msg: str) -> str:
    m = _URL_RE.search(msg)
    return m.group(0).rstrip('.,)') if m else ''


def _extract_company(msg: str) -> str:
    patterns = [
        r'company\s+(?:is\s+)?([A-Z][A-Za-z0-9\s&.]+?)(?:\s*[,\-\|:]|\s+(?:job|role|position|opening|link)|$)',
        r'(?:at|for|from)\s+([A-Z][A-Za-z0-9\s&.]+?)(?:\s*[,\-\|:]|\s+(?:job|role|position|opening|link|—)|$)',
    ]
    for pat in patterns:
        m = re.search(pat, msg)
        if m:
            candidate = m.group(1).strip().rstrip(':')
            if 2 < len(candidate) < 50:
                return candidate
    return ''


def _extract_person(msg: str) -> str:
    m = re.search(
        r'(?:message|outreach|draft|write)\s+(?:to\s+)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})',
        msg,
    )
    if m:
        return m.group(1).strip()
    m = re.search(r'to\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\s+(?:at|from)', msg)
    if m:
        return m.group(1).strip()
    return ''


def _extract_person_email(msg: str) -> str:
    m = re.search(r'[\w.+-]+@[\w-]+\.[a-zA-Z]{2,}', msg)
    return m.group(0) if m else ''


# ---------------------------------------------------------------------------
# Phase A — Trigger handler
# ---------------------------------------------------------------------------

def handle_trigger(msg: str, state_file: str = STATE_FILE) -> str:
    """
    Detect job trigger, save state, return clarification questions.

    Args:
        msg: Raw user message
        state_file: Path to state JSON file

    Returns:
        Clarification question text to send back to user
    """
    url = _extract_url(msg)
    company = _extract_company(msg)
    person = _extract_person(msg)
    person_email = _extract_person_email(msg)

    state = {
        'raw': msg,
        'url': url,
        'company': company,
        'person': person,
        'person_email': person_email,
        'ts': time.time(),
    }
    with open(state_file, 'w') as f:
        json.dump(state, f)

    detected = company or (url[:50] + '...' if len(url) > 50 else url) or 'this role'
    lines = [
        f"Got it — {detected}.",
        "",
        "Before I draft, quick check:",
        "",
        "1️⃣  What do you need?",
        "   1 · Outreach message only",
        "   2 · Cover letter only",
        "   3 · Both",
        "",
        "2️⃣  Tone? (optional — default is your usual voice: direct, specific, no fluff)",
        "   Add a hint after your number — e.g. '3 more formal' or '1 warmer'",
        "",
        "I'll pull from your wiki + domain knowledge as context.",
    ]
    return '\n'.join(lines)


# ---------------------------------------------------------------------------
# Phase B — Clarification reply
# ---------------------------------------------------------------------------

def _parse_reply(reply: str) -> tuple[str, str]:
    """Parse clarification reply into (needs, tone)."""
    reply_lower = reply.strip().lower()

    tone_m = re.search(
        r'^(?:[1-3]|both|outreach(?:\s+only)?|cover(?:\s+letter)?(?:\s+only)?|message(?:\s+only)?)'
        r'(?:\s+(.+))?$',
        reply_lower,
        re.IGNORECASE,
    )
    tone_raw = tone_m.group(1).strip() if (tone_m and tone_m.group(1)) else ''
    tone = tone_raw if tone_raw else "direct, specific, no fluff — Akash's natural voice"

    if re.match(r'^1\b|outreach', reply_lower, re.IGNORECASE):
        needs = 'outreach'
    elif re.match(r'^2\b|cover', reply_lower, re.IGNORECASE):
        needs = 'cover_letter'
    else:
        needs = 'both'

    return needs, tone


def handle_clarification_reply(
    reply: str,
    state_file: str = STATE_FILE,
    pipeline_log: str = PIPELINE_LOG,
    background: bool = True,
) -> str:
    """
    Parse clarification reply, launch pipeline (background by default).

    Args:
        reply: User's clarification reply
        state_file: Path to state JSON file
        pipeline_log: Path to background pipeline log
        background: If True, launch pipeline in background and return immediately.
                    If False, run pipeline synchronously (CLI mode).

    Returns:
        Response text to send back to user
    """
    if not os.path.exists(state_file):
        return "No pending job application. Send me the job link + company first."

    with open(state_file) as f:
        state = json.load(f)

    needs, tone = _parse_reply(reply)
    state['needs'] = needs
    state['tone'] = tone

    with open(state_file, 'w') as f:
        json.dump(state, f)

    if background:
        script_path = os.path.join(os.path.dirname(__file__), '..', 'main.py')
        script_path = os.path.normpath(script_path)
        try:
            subprocess.Popen(
                [sys.executable, script_path, '--execute', state_file],
                stdout=subprocess.DEVNULL,
                stderr=open(pipeline_log, 'w'),
                close_fds=True,
                start_new_session=True,
            )
        except Exception as e:
            return f"Failed to start pipeline: {e}"

        action_map = {
            'outreach': 'outreach message',
            'cover_letter': 'cover letter',
            'both': 'cover letter + outreach message',
        }
        action_desc = action_map.get(needs, 'drafts')
        company = state.get('company') or 'the role'
        return (
            f"On it — generating {action_desc} for {company}.\n"
            f"Tone: {tone}\n\n"
            f"Check Gmail Drafts in ~30-40 seconds."
        )
    else:
        # Synchronous mode (CLI)
        results = execute_pipeline(state_file)
        return _format_results(results)


# ---------------------------------------------------------------------------
# Pipeline execution
# ---------------------------------------------------------------------------

def execute_pipeline(state_file: str = STATE_FILE) -> dict:
    """
    Run the full pipeline synchronously.

    Imports pipeline modules lazily so this file can be imported without
    all deps being available.

    Returns:
        {
          'drafts': list[str],      # descriptions of created drafts
          'errors': list[str],      # any errors encountered
          'company': str,
          'role': str,
        }
    """
    from .search import fetch_job_context
    from .wiki import fetch_wiki_pages
    from .generator import generate_cover_letter, generate_outreach_message
    from .gmail import create_draft

    try:
        with open(state_file) as f:
            state = json.load(f)
    except Exception as e:
        return {'drafts': [], 'errors': [f'Could not load state: {e}'], 'company': '', 'role': ''}

    url = state.get('url', '')
    company = state.get('company', '')
    person = state.get('person', '')
    person_email = state.get('person_email', '')
    needs = state.get('needs', 'both')
    tone = state.get('tone', "direct, specific, no fluff — Akash's natural voice")

    print(f'[pipeline] Starting: needs={needs}, company={company or "(unknown)"}', file=sys.stderr)

    errors = []
    drafts_created = []

    # 1. Fetch job context
    print('[pipeline] Fetching job context...', file=sys.stderr)
    try:
        job_ctx = fetch_job_context(url=url, company=company)
    except Exception as e:
        job_ctx = {'role': '', 'job_text': f'[Error: {e}]', 'company_text': ''}
        errors.append(f'Job context: {e}')

    role = job_ctx.get('role') or 'the role'
    job_context_text = (
        f"**Job description:**\n{job_ctx['job_text']}\n\n"
        f"**Company:**\n{job_ctx['company_text']}"
    )

    # 2. Fetch wiki pages
    print('[pipeline] Fetching wiki pages...', file=sys.stderr)
    try:
        wiki_text = fetch_wiki_pages()
    except Exception as e:
        wiki_text = f'[Wiki unavailable: {e}]'
        errors.append(f'Wiki: {e}')

    # 3. Generate and draft
    if needs in ('cover_letter', 'both'):
        print('[pipeline] Generating cover letter...', file=sys.stderr)
        try:
            cover_letter = generate_cover_letter(
                company=company,
                role=role,
                job_context=job_context_text,
                wiki_context=wiki_text,
                tone=tone,
            )
            subject = f'Application — {role} at {company}' if company else f'Application — {role}'
            result = create_draft(to_addr='', subject=subject, body=cover_letter)
            if result['success']:
                suffix = f' (saved to {result["path"]})' if result.get('path') else ''
                drafts_created.append(f'📄 Cover letter — {subject}{suffix}')
                print(f'[pipeline] Cover letter draft created via {result["method"]}', file=sys.stderr)
            else:
                errors.append(f'Cover letter draft failed: {result["error"]}')
        except Exception as e:
            errors.append(f'Cover letter: {e}')
            print(f'[pipeline] Cover letter error: {e}', file=sys.stderr)

    if needs in ('outreach', 'both'):
        print('[pipeline] Generating outreach message...', file=sys.stderr)
        try:
            outreach = generate_outreach_message(
                person=person,
                company=company,
                job_context=job_context_text,
                wiki_context=wiki_text,
                tone=tone,
            )
            subj_name = person or company or 'the team'
            subject = f'Quick note — {subj_name}'
            result = create_draft(to_addr=person_email, subject=subject, body=outreach)
            if result['success']:
                suffix = f' (saved to {result["path"]})' if result.get('path') else ''
                drafts_created.append(f'💬 Outreach — {subject}{suffix}')
                print(f'[pipeline] Outreach draft created via {result["method"]}', file=sys.stderr)
            else:
                errors.append(f'Outreach draft failed: {result["error"]}')
        except Exception as e:
            errors.append(f'Outreach: {e}')
            print(f'[pipeline] Outreach error: {e}', file=sys.stderr)

    # 4. Clean up
    try:
        os.remove(state_file)
    except OSError:
        pass

    print(f'[pipeline] Done. Drafts: {drafts_created}', file=sys.stderr)
    return {
        'drafts': drafts_created,
        'errors': errors,
        'company': company,
        'role': role,
    }


def _format_results(results: dict) -> str:
    """Format pipeline results as a human-readable summary."""
    drafts = results.get('drafts', [])
    errors = results.get('errors', [])

    lines = []
    if drafts:
        lines.append('✓ Done\n')
        lines.extend(drafts)
        lines.append('\nCheck Gmail Drafts to review before sending.')
    if errors:
        lines.append('\n⚠ Errors:')
        lines.extend(f'  • {e}' for e in errors)
    return '\n'.join(lines) if lines else 'Pipeline ran but no drafts were created.'
