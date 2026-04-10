"""Job and company context fetching via Tavily API.

Uses only stdlib (urllib.request) — no pip deps required.
"""

import json
import re
import urllib.error
import urllib.request

from . import env


def _tavily_search(query: str, count: int = 3) -> str:
    """Call Tavily API and return combined result text."""
    api_key = env.get('TAVILY_API_KEY')
    if not api_key:
        return '[Tavily unavailable — TAVILY_API_KEY not set]'

    payload = {
        'api_key': api_key,
        'query': query,
        'max_results': count,
        'search_depth': 'basic',
    }
    req = urllib.request.Request(
        'https://api.tavily.com/search',
        data=json.dumps(payload).encode(),
        headers={'Content-Type': 'application/json'},
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
        results = data.get('results', [])
        parts = []
        for r in results:
            title = r.get('title', '')
            content = r.get('content', '')[:600]
            url = r.get('url', '')
            parts.append(f'**{title}** ({url})\n{content}')
        return '\n\n'.join(parts) if parts else '[No results found]'
    except urllib.error.HTTPError as e:
        return f'[Search error {e.code}: {e.read().decode()[:200]}]'
    except Exception as e:
        return f'[Search failed: {e}]'


def fetch_job_context(url: str = '', company: str = '') -> dict:
    """
    Fetch job description and company overview.

    Args:
        url: Job posting URL (LinkedIn or other)
        company: Company name

    Returns:
        {
          'role': str,           # extracted role title (best guess)
          'job_text': str,       # raw job description from search
          'company_text': str,   # company overview from search
        }
    """
    job_text = ''
    company_text = ''
    role = ''

    # Job description
    if url and 'linkedin' in url.lower():
        job_text = _tavily_search(f'site:linkedin.com {url}', count=2)
        if not job_text or '[' == job_text[0]:
            job_text = _tavily_search(f'LinkedIn job posting {company} {url}', count=2)
    elif url:
        job_text = _tavily_search(url, count=2)
    elif company:
        job_text = _tavily_search(f'{company} job openings product manager 2025', count=2)

    # Company overview
    if company:
        company_text = _tavily_search(f'{company} company product fintech overview 2025', count=2)

    # Try to extract role title from job text
    role_m = re.search(
        r'(?:Position|Role|Job Title|Title|Hiring|We.re looking for)[:\s]+([^\n.]+)',
        job_text,
        re.IGNORECASE,
    )
    if role_m:
        role = role_m.group(1).strip()[:80]

    return {
        'role': role,
        'job_text': job_text,
        'company_text': company_text,
    }
