"""The repository folders the build scripts read and write."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
WEB_FOLDER = REPO_ROOT / 'web'
# The scratch folder of the bundle check, which esbuild writes a fresh build into.
FRONTEND_CHECK_FOLDER = REPO_ROOT / '.artifacts' / 'frontend'

__all__ = [
    'FRONTEND_CHECK_FOLDER',
    'REPO_ROOT',
    'WEB_FOLDER',
]
