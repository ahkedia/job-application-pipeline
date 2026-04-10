# Job Application Pipeline

A personal automation that turns a Telegram message into tailored cover letters and outreach drafts in Gmail — in under 40 seconds.

Send Lyra (or the CLI) a job link and a company name. It asks two quick questions, then does the rest: researches the role, pulls your career wiki, calls Claude Sonnet, and drops polished drafts directly into Gmail Drafts. Nothing is sent until you review and hit send.

---

## What it does

```
You → Telegram/CLI
       "Apply to this: linkedin.com/jobs/xyz — company Stripe"

Lyra asks:
  1. Cover letter / outreach / both?
  2. Tone? (default: your natural voice)

You reply: "3"  (both, default tone)

Background pipeline (~35s):
  ├── Tavily: fetches job description + company overview
  ├── Notion: pulls your personal wiki (career history + domain knowledge)
  ├── Sonnet: writes cover letter (3 paragraphs, your voice)
  ├── Sonnet: writes outreach message (5 lines, no fluff)
  └── himalaya: saves both to Gmail Drafts

You → Gmail Drafts → review, edit to/from, send
```

---

## Architecture

```
main.py                     ← CLI entry point
pipeline/
  orchestrator.py           ← Two-phase state machine (trigger → clarify → execute)
  search.py                 ← Tavily: job description + company context
  wiki.py                   ← Notion: personal wiki pages (career + domain)
  generator.py              ← Anthropic: cover letter + outreach via Sonnet
  gmail.py                  ← himalaya CLI: create Gmail Drafts
  env.py                    ← env var loader (.env fallback)
prompts/
  job-application.md        ← Sonnet prompt templates (editable)
```

**No pip dependencies.** Everything uses Python stdlib (`urllib.request`, `subprocess`, `json`, `re`). himalaya handles Gmail auth — no Google OAuth flow to manage.

---

## Two-phase design

The pipeline is split into two short interactions so you stay in control:

### Phase A — Trigger
You send any of:
```
Apply to this: https://linkedin.com/jobs/12345 — company Revolut
Write a cover letter for the PM role at N26: [url]
Draft outreach to Sarah Chen at Trade Republic
Job at Monzo: [url] — draft message to their Head of Product too
Cover letter + message to this: [url], company Stripe
```

Lyra detects the trigger, extracts company/person/URL, saves state, and responds with:
```
Got it — Revolut.

Before I draft, quick check:

1️⃣  What do you need?
   1 · Outreach message only
   2 · Cover letter only
   3 · Both

2️⃣  Tone? (optional — default is your usual voice: direct, specific, no fluff)
   Add a hint after your number — e.g. '3 more formal' or '1 warmer'

I'll pull from your wiki + domain knowledge as context.
```

### Phase B — Execute
You reply with a number and optional tone hint:
```
3                    → both, default tone
1 warmer             → outreach only, warmer tone
2 more formal        → cover letter only, more formal
both keep it short   → both, shorter tone
```

Lyra launches the pipeline in the background and responds immediately:
```
On it — generating cover letter + outreach message for Revolut.
Tone: default (direct, specific, no fluff)

Check Gmail Drafts in ~30-40 seconds.
```

State expires after 30 minutes. If you don't reply in time, just send the job link again.

---

## Context it uses

### Personal Wiki (Notion)
The pipeline fetches all pages from your Notion wiki database. It reads:
- **Career pages** — your role history, what you built, outcomes (CheQ, Flipkart Pay, Trade Republic, etc.)
- **Domain pages** — your product/industry knowledge (payments, credit, growth, AI/ML, etc.)
- **Lenny synthesis** — frameworks and insights you've internalized

This gives Sonnet the raw material to write specific cover letters, not generic ones.

### Job Context (Tavily)
For each application it fetches:
- Job description from the URL (LinkedIn scrape via Tavily)
- Company overview and recent news
- Role-specific signals (responsibilities, what they're hiring for)

### Voice (prompts/job-application.md)
All generation follows the voice rules in `prompts/job-application.md`:
- Lead with insight, not "I am writing to apply..."
- Concrete examples, not vague gestures
- No: "passionate about", "leveraging synergies", "excited to"
- Yes: specific numbers, decisions made, mechanisms explained
- 3 paragraphs for cover letters, 5 lines max for outreach

Edit the prompt file to tune the voice to yours.

---

## Gmail integration

Uses [himalaya](https://pimalaya.org/himalaya/) — a CLI email client. Himalaya handles Gmail OAuth and IMAP/SMTP — the pipeline just pipes email content to it:

```python
subprocess.run(['himalaya', 'message', 'save', '--folder', 'Drafts'], input=email_bytes)
```

**If himalaya is not installed**, drafts fall back to `.eml` files in `JAP_DRAFT_FALLBACK_DIR` (default `/tmp/jap-drafts/`). You can import these into any email client.

---

## Setup

### 1. Clone the repo
```bash
git clone https://github.com/ahkedia/job-application-pipeline.git
cd job-application-pipeline
```

### 2. Set environment variables
```bash
cp .env.example .env
# Edit .env with your API keys
```

Required:
| Variable | Where to get it |
|---|---|
| `ANTHROPIC_API_KEY` | [console.anthropic.com](https://console.anthropic.com) |
| `NOTION_API_KEY` | [notion.so/my-integrations](https://www.notion.so/my-integrations) |
| `TAVILY_API_KEY` | [app.tavily.com](https://app.tavily.com) (free tier available) |

### 3. Configure your Notion wiki

Your wiki must be a Notion database with at least these properties:
- `Title` (title)
- `Type` (select): Career, Domain, Lenny Synthesis, etc.
- `Domain` (select): Payments, Credit & Lending, AI/ML, etc.

Share the database with your Notion integration, then set:
```bash
NOTION_WIKI_DS_ID=your-data-source-id
```

To find your data_source_id: in Notion, open the database → Copy link → extract the ID after `/`. Or use the Notion API:
```bash
curl https://api.notion.com/v1/search \
  -H "Authorization: Bearer $NOTION_API_KEY" \
  -H "Notion-Version: 2025-09-03" \
  -d '{"query": "wiki", "filter": {"property": "object", "value": "database"}}'
```

### 4. Install himalaya (for Gmail Drafts)

```bash
# macOS
brew install himalaya

# Linux
curl -sSf https://raw.githubusercontent.com/pimalaya/himalaya/master/install.sh | sh
```

Configure himalaya with your Gmail account:
```bash
himalaya account configure
# Follow prompts — selects Gmail, walks through OAuth
```

Test it:
```bash
echo "Subject: test" | himalaya message save --folder Drafts
# Check Gmail Drafts — should appear within seconds
```

If himalaya setup is complex, skip it — the pipeline will write `.eml` files to `/tmp/jap-drafts/` instead.

### 5. Test the CLI

```bash
# Phase A — trigger
python3 main.py "Apply to this: https://linkedin.com/jobs/12345 company Stripe"

# Phase B — run synchronously (no background process)
python3 main.py --sync "3"

# Check output
ls /tmp/jap-drafts/  # if himalaya not configured
```

---

## Lyra / Telegram integration

If you're running [Lyra](https://github.com/ahkedia/lyra-ai) on a server, integrate by:

**1. Copy files to the server:**
```bash
scp -r pipeline/ prompts/ main.py hetzner:/root/lyra-ai/job-pipeline/
```

**2. Wire into Lyra's CRUD dispatcher** (`lyra-ai/crud/cli.py`):
```python
# In cmd_parse(), before health logging section:
from job_pipeline.pipeline.orchestrator import (
    is_job_trigger, is_clarification_reply,
    has_recent_state, handle_trigger, handle_clarification_reply,
)

if has_recent_state() and is_clarification_reply(raw):
    print(handle_clarification_reply(raw))
    return

if is_job_trigger(raw):
    print(handle_trigger(raw))
    return
```

**3. Add TIER0 patterns** to `plugins/lyra-model-router/index.js`:
```js
// Job application triggers (Phase A)
/(?:apply(?:ing)?\s+to\b|job\s+(?:link|post|opening|at)\b|cover\s+letter\s+(?:for|to)\b|linkedin\.com\/jobs|write\s+.*?cover\s+letter\b)/i,
// Clarification replies (Phase B — Python validates state exists)
/^(?:[1-3]|both|outreach(?:\s+only)?|cover(?:\s+letter)?(?:\s+only)?|message(?:\s+only)?)(?:\s+.{0,120})?$/i,
```

This is already done in `lyra-ai` if you're using that setup.

---

## Customising the voice

Edit `prompts/job-application.md` to match your writing style. The file has two sections:

**`COVER_LETTER_SYSTEM`** — voice rules for the cover letter. Change:
- What to lead with
- What to avoid
- Length and structure

**`OUTREACH_SYSTEM`** — voice rules for outreach messages. Change:
- What the opener should reference
- How to state what you want
- What to never say

Both support `{wiki_context}` (your wiki pages) and `{tone}` (from user input) substitutions.

---

## Cost

Per application (~35 seconds):
| Step | Cost |
|---|---|
| Tavily search (2-3 queries) | ~$0.01 |
| Claude Sonnet — cover letter (~1200 tokens) | ~$0.018 |
| Claude Sonnet — outreach (~500 tokens) | ~$0.008 |
| **Total** | **~$0.04** |

Tavily offers a free tier (1,000 searches/month). Anthropic costs depend on usage.

---

## File reference

| File | Purpose |
|---|---|
| `main.py` | CLI entry point. Handles all phases and flags. |
| `pipeline/orchestrator.py` | State machine: trigger detection, clarification, execution dispatch |
| `pipeline/search.py` | Tavily API calls for job description + company research |
| `pipeline/wiki.py` | Notion API calls to fetch personal wiki pages |
| `pipeline/generator.py` | Anthropic API calls to generate cover letter + outreach |
| `pipeline/gmail.py` | himalaya CLI calls to create Gmail Drafts |
| `pipeline/env.py` | Environment variable loader (OS env → .env fallback) |
| `prompts/job-application.md` | Editable Sonnet prompt templates |
| `.env.example` | Environment variable reference |

---

## Trigger examples

```bash
# LinkedIn job URL
python3 main.py "Apply to this: https://linkedin.com/jobs/4164832 — company is Revolut"

# Non-LinkedIn job URL
python3 main.py "Job at Monzo: https://monzo.com/careers/12345"

# Company name only (no URL)
python3 main.py "Cover letter for Trade Republic — Head of Product role"

# Outreach to a specific person
python3 main.py "Draft outreach to Sarah Chen at N26 (sarah@n26.com)"

# Both cover letter and outreach
python3 main.py "Write a cover letter + outreach message to their Head of Product: https://stripe.com/jobs/123"
```

Phase B replies:
```bash
python3 main.py --sync "1"              # outreach only, default tone
python3 main.py --sync "2"              # cover letter only, default tone
python3 main.py --sync "3"             # both, default tone
python3 main.py --sync "3 more formal" # both, more formal
python3 main.py --sync "1 warmer"      # outreach only, warmer
python3 main.py --sync "both concise"  # both, keep it short
```

---

## Limitations

- **LinkedIn job scraping** depends on Tavily's index — some postings may not be fully indexed. Paste the job description into your message as a fallback.
- **himalaya** must be configured per machine. First-time setup takes ~10 minutes.
- **Notion wiki** must be shared with your Notion integration. Check that your `NOTION_WIKI_DS_ID` is correct.
- **Recruiter Tracker** upsert is best-effort — silently skipped if the DB isn't accessible via API.

---

## Related

- [lyra-ai](https://github.com/ahkedia/lyra-ai) — the Telegram AI assistant this pipeline runs inside
- [personal-wiki](https://github.com/ahkedia/lyra-ai/tree/main/projects/personal-wiki) — the Notion knowledge base it reads from
