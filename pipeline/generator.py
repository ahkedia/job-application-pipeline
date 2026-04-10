"""Content generation via Anthropic API (Sonnet).

Loads prompt templates from prompts/job-application.md and
calls the Anthropic Messages API directly via urllib.request.

Uses only stdlib — no pip deps required.
"""

import json
import os
import re
import urllib.error
import urllib.request

from . import env

_PROMPTS_PATH = os.path.join(os.path.dirname(__file__), '..', 'prompts', 'job-application.md')

DEFAULT_MODEL = 'claude-sonnet-4-6'
DEFAULT_TONE = "direct, specific, no fluff — clear and confident without corporate buzzwords"


def _load_template(section: str) -> str:
    """Load a named section from prompts/job-application.md."""
    path = os.path.normpath(_PROMPTS_PATH)
    try:
        with open(path) as f:
            content = f.read()
    except OSError as e:
        raise FileNotFoundError(f'Prompt file not found at {path}: {e}') from e

    pattern = rf'## {re.escape(section)}\n---\n(.*?)(?=\n---\n## |\Z)'
    m = re.search(pattern, content, re.DOTALL)
    if not m:
        raise ValueError(f"Section '{section}' not found in {path}")
    return m.group(1).strip()


def _call_anthropic(system: str, user: str, max_tokens: int = 1500, model: str = DEFAULT_MODEL) -> str:
    """Call Anthropic Messages API. Raises on failure."""
    api_key = env.require('ANTHROPIC_API_KEY')

    payload = {
        'model': model,
        'max_tokens': max_tokens,
        'system': system,
        'messages': [{'role': 'user', 'content': user}],
    }
    req = urllib.request.Request(
        'https://api.anthropic.com/v1/messages',
        data=json.dumps(payload).encode(),
        headers={
            'x-api-key': api_key,
            'anthropic-version': '2023-06-01',
            'Content-Type': 'application/json',
        },
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            data = json.loads(resp.read())
        return data['content'][0]['text'].strip()
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        raise RuntimeError(f'Anthropic API {e.code}: {body[:300]}') from e


def generate_cover_letter(
    company: str,
    role: str,
    job_context: str,
    wiki_context: str,
    tone: str = DEFAULT_TONE,
    model: str = DEFAULT_MODEL,
) -> str:
    """
    Generate a tailored cover letter using Sonnet.

    Args:
        company: Target company name
        role: Job role/title
        job_context: Combined job description + company overview text
        wiki_context: Personal wiki pages (career + domain knowledge)
        tone: Writing tone instruction
        model: Anthropic model ID

    Returns:
        Cover letter body text (3 paragraphs, no Dear/sign-off)
    """
    system = _load_template('COVER_LETTER_SYSTEM').format(
        wiki_context=wiki_context,
        tone=tone,
    )
    user = _load_template('COVER_LETTER_USER').format(
        company=company or 'the company',
        role=role or 'the role',
        job_context=job_context,
    )
    return _call_anthropic(system, user, max_tokens=1200, model=model)


def generate_outreach_message(
    person: str,
    company: str,
    job_context: str,
    wiki_context: str,
    tone: str = DEFAULT_TONE,
    model: str = DEFAULT_MODEL,
) -> str:
    """
    Generate a short personal outreach message using Sonnet.

    Args:
        person: Recipient name (or empty string)
        company: Target company name
        job_context: Combined job description + company overview text
        wiki_context: Personal wiki pages (career + domain knowledge)
        tone: Writing tone instruction
        model: Anthropic model ID

    Returns:
        Outreach message body (4-5 lines, no sign-off)
    """
    system = _load_template('OUTREACH_SYSTEM').format(
        wiki_context=wiki_context,
        tone=tone,
    )
    user = _load_template('OUTREACH_USER').format(
        person=person or (f'{company} team' if company else 'the team'),
        company=company or 'the company',
        job_context=job_context,
    )
    return _call_anthropic(system, user, max_tokens=500, model=model)
