"""Read the canonical project version from the root VERSION file.

VERSION is the single authoritative source of the project version. This
module reads it at runtime so the version can be used for administrative
diagnostics and internal application information without duplicating the
value anywhere else.

Do not hardcode the version in this module or in Django settings.
"""

from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def get_version() -> str:
    """Return the project version recorded in the root VERSION file.

    The VERSION file is copied into the Docker image context at build time,
    so this function works in both development and production deployments.
    """
    version_file = _PROJECT_ROOT / "VERSION"
    return version_file.read_text(encoding="utf-8").strip()
