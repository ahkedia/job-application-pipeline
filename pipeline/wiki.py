"""Personal Wiki fetcher — pulls career and domain knowledge pages from Notion.

Queries the Personal Wiki database via Notion API (data_sources endpoint).
For each page, fetches block children to get the full text content.

Uses only stdlib (urllib.request) — no pip deps required.
"""

import json
import urllib.error
import urllib.request

from . import env

NOTION_VERSION = '2025-09-03'

# Override these via env vars if your wiki DB IDs differ
_DEFAULT_DS_ID = '33d78008-9100-8197-9f0f-000b205edfe8'  # data_source_id for querying


def _notion_req(method: str, path: str, body: dict | None = None) -> dict:
    key = env.require('NOTION_API_KEY')
    url = f'https://api.notion.com/v1{path}'
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            'Authorization': f'Bearer {key}',
            'Notion-Version': NOTION_VERSION,
            'Content-Type': 'application/json',
        },
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        msg = e.read().decode()
        raise ValueError(f'Notion API {e.code}: {msg}') from e


def _fetch_page_blocks(page_id: str) -> str:
    """Fetch and concatenate text from all blocks in a Notion page."""
    try:
        r = _notion_req('GET', f'/blocks/{page_id}/children?page_size=50')
        blocks = r.get('results', [])
    except Exception:
        return ''

    BLOCK_TYPES = (
        'paragraph', 'heading_1', 'heading_2', 'heading_3',
        'bulleted_list_item', 'numbered_list_item', 'quote', 'callout',
    )
    parts = []
    for block in blocks:
        btype = block.get('type', '')
        if btype not in BLOCK_TYPES:
            continue
        rt = block.get(btype, {}).get('rich_text', [])
        text = ''.join(t.get('plain_text', '') for t in rt).strip()
        if not text:
            continue
        if btype.startswith('heading'):
            parts.append(f'\n**{text}**')
        elif btype == 'bulleted_list_item':
            parts.append(f'• {text}')
        else:
            parts.append(text)

    return '\n'.join(parts[:60])  # cap at 60 lines per page


def fetch_wiki_pages(
    data_source_id: str | None = None,
    skip_types: tuple[str, ...] = ('Inbox',),
    max_pages: int = 15,
) -> str:
    """
    Fetch all Personal Wiki pages (career + domain knowledge) and return as text.

    Args:
        data_source_id: Notion data_source_id for the wiki DB. Reads
                        NOTION_WIKI_DS_ID env var if not provided.
        skip_types: Page types to exclude (e.g. 'Inbox' drafts).
        max_pages: Maximum pages to fetch (default 15).

    Returns:
        Concatenated markdown-ish text from all wiki pages,
        or an error string if the wiki is unavailable.
    """
    ds_id = data_source_id or env.get('NOTION_WIKI_DS_ID') or _DEFAULT_DS_ID

    try:
        r = _notion_req('POST', f'/data_sources/{ds_id}/query', {'page_size': max_pages})
        pages = r.get('results', [])
    except Exception as e:
        return f'[Wiki unavailable: {e}]'

    sections = []
    for page in pages:
        props = page.get('properties', {})

        # Extract title
        title_rt = props.get('Title', {}).get('title', [])
        title = ''.join(t.get('plain_text', '') for t in title_rt).strip()

        page_type = props.get('Type', {}).get('select', {}).get('name', '')
        domain = props.get('Domain', {}).get('select', {}).get('name', '')

        if page_type in skip_types:
            continue

        page_id = page.get('id', '')
        content = _fetch_page_blocks(page_id)
        if not content:
            continue

        label = f'### {title}'
        if domain:
            label += f' [{domain}]'
        if page_type:
            label += f' ({page_type})'
        sections.append(f'{label}\n{content}')

    return '\n\n'.join(sections) if sections else '[No wiki pages found]'
