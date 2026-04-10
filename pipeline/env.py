"""Environment variable loader. Reads from OS env first, then falls back to .env file."""

import os

_ENV_FILE = os.environ.get('JAP_ENV_FILE', os.path.join(os.path.dirname(__file__), '..', '.env'))


def _load_dotenv() -> dict:
    env = {}
    path = os.path.normpath(_ENV_FILE)
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    k, v = line.split('=', 1)
                    env[k.strip()] = v.strip()
    except OSError:
        pass
    return env


_dotenv_cache: dict | None = None


def get(key: str, default: str = '') -> str:
    """Get env var — OS env takes priority, then .env file, then default."""
    val = os.environ.get(key)
    if val is not None:
        return val

    global _dotenv_cache
    if _dotenv_cache is None:
        _dotenv_cache = _load_dotenv()

    return _dotenv_cache.get(key, default)


def require(key: str) -> str:
    val = get(key)
    if not val:
        raise EnvironmentError(
            f"Required environment variable '{key}' is not set. "
            f"Add it to your .env file or export it."
        )
    return val
