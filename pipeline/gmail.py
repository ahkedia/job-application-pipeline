"""Gmail draft creation.

Uses himalaya CLI (https://pimalaya.org/himalaya/) to create Gmail drafts.
Himalaya is configured separately — see docs/setup-himalaya.md.

Falls back to writing .eml files to an output directory if himalaya is not available.

No pip deps required.
"""

import os
import subprocess
import tempfile
from datetime import datetime

FROM_ADDRESS = os.environ.get('JAP_FROM_EMAIL', 'ahkedia@gmail.com')
FROM_NAME = os.environ.get('JAP_FROM_NAME', 'Akash Kedia')
FALLBACK_DIR = os.environ.get('JAP_DRAFT_FALLBACK_DIR', '/tmp/jap-drafts')


def _build_email(to_addr: str, subject: str, body: str) -> str:
    """Build a minimal RFC 5322 email string."""
    return (
        f'From: {FROM_NAME} <{FROM_ADDRESS}>\n'
        f'To: {to_addr}\n'
        f'Subject: {subject}\n'
        f'MIME-Version: 1.0\n'
        f'Content-Type: text/plain; charset=utf-8\n'
        f'\n'
        f'{body}\n'
    )


def _save_via_himalaya(email_bytes: bytes) -> bool:
    """Try to save draft using himalaya. Returns True on success."""
    # Try himalaya v1 syntax
    for cmd in [
        ['himalaya', 'message', 'save', '--folder', 'Drafts'],
        ['himalaya', 'message', 'save', '-f', 'Drafts'],
        ['himalaya', 'save', '--folder', 'Drafts'],
    ]:
        try:
            result = subprocess.run(
                cmd,
                input=email_bytes,
                capture_output=True,
                timeout=30,
            )
            if result.returncode == 0:
                return True
        except FileNotFoundError:
            break  # himalaya not installed
        except subprocess.TimeoutExpired:
            continue

    return False


def _save_to_fallback(to_addr: str, subject: str, body: str) -> str:
    """Save .eml file to fallback directory. Returns file path."""
    os.makedirs(FALLBACK_DIR, exist_ok=True)
    timestamp = datetime.now().strftime('%Y%m%d-%H%M%S')
    safe_subject = ''.join(c if c.isalnum() or c in ' -_' else '_' for c in subject)[:40]
    filename = f'{timestamp}_{safe_subject}.eml'
    filepath = os.path.join(FALLBACK_DIR, filename)

    email_content = _build_email(to_addr, subject, body)
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(email_content)

    return filepath


def create_draft(to_addr: str, subject: str, body: str) -> dict:
    """
    Create a Gmail draft. Tries himalaya first, falls back to .eml file.

    Args:
        to_addr: Recipient email (can be empty — user fills before sending)
        subject: Email subject line
        body: Plain text email body

    Returns:
        {
          'success': bool,
          'method': 'himalaya' | 'fallback_file',
          'path': str | None,   # .eml path if fallback was used
          'error': str | None,
        }
    """
    email_content = _build_email(to_addr, subject, body)
    email_bytes = email_content.encode('utf-8')

    # Try himalaya
    if _save_via_himalaya(email_bytes):
        return {'success': True, 'method': 'himalaya', 'path': None, 'error': None}

    # Fallback: write .eml file
    try:
        path = _save_to_fallback(to_addr, subject, body)
        return {
            'success': True,
            'method': 'fallback_file',
            'path': path,
            'error': None,
        }
    except Exception as e:
        return {
            'success': False,
            'method': 'none',
            'path': None,
            'error': str(e),
        }
