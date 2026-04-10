# Job Application Pipeline

## What this project is
A standalone Python pipeline that generates tailored cover letters and Gmail outreach drafts using:
- Anthropic Claude Sonnet (generation)
- Notion personal wiki (career + domain context)
- Tavily (job description + company research)
- himalaya CLI (Gmail draft creation)

Built for Lyra (Telegram bot) but also works as a standalone CLI.

## Stack
- Python 3.11+, stdlib only (no pip deps for core pipeline)
- Anthropic API: claude-sonnet-4-6
- Notion API: 2025-09-03 (data_sources endpoint for queries)
- Tavily API: basic search_depth
- himalaya: email CLI for Gmail Draft creation

## Architecture
```
main.py                  ← CLI entry point
pipeline/
  orchestrator.py        ← Two-phase state machine
  search.py              ← Tavily searches
  wiki.py                ← Notion wiki pages
  generator.py           ← Anthropic generation
  gmail.py               ← himalaya Gmail drafts
  env.py                 ← env var loader
prompts/
  job-application.md     ← Editable Sonnet prompt templates
```

## Key env vars
- `ANTHROPIC_API_KEY` — required
- `NOTION_API_KEY` — required
- `TAVILY_API_KEY` — required
- `NOTION_WIKI_DS_ID` — Notion data_source_id for wiki DB (has sensible default)
- `JAP_FROM_EMAIL` / `JAP_FROM_NAME` — email sender identity

## Testing
```bash
# Phase A trigger
python3 main.py "Apply to this job at Stripe: https://linkedin.com/jobs/123"

# Phase B (synchronous — no background process)
python3 main.py --sync "3"

# Debug intent detection
python3 main.py --detect "Write a cover letter for Revolut"
```

## Conventions
- No pip deps for core pipeline (urllib.request only)
- Prompt templates live in prompts/job-application.md — edit to tune voice
- State file: /tmp/jap-state.json (30-min TTL)
- Pipeline log: /tmp/jap-pipeline.log
- himalaya fallback: .eml files in /tmp/jap-drafts/

## Integration with Lyra
See README.md section "Lyra / Telegram integration" for wiring instructions.
The integration is already live in lyra-ai (github.com/ahkedia/lyra-ai).
