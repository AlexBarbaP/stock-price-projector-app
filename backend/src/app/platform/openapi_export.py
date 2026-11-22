"""Write the app's OpenAPI 3.1 schema to a file, deterministically.

Usage: python -m app.platform.openapi_export <path>
"""

import json
import sys
from pathlib import Path

from app.platform.app_factory import create_app
from app.platform.settings import Settings

# The schema never touches the database; the engine is lazy and never connects here.
_OFFLINE_SETTINGS = Settings(
    database_url="postgresql+asyncpg://export:export@127.0.0.1:1/export",
    db_password="offline",  # noqa: S106  (offline placeholder, never used to connect)
)


def render_openapi() -> str:
    schema = create_app(_OFFLINE_SETTINGS).openapi()
    return json.dumps(schema, indent=2, sort_keys=True) + "\n"


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: python -m app.platform.openapi_export <path>", file=sys.stderr)
        return 2
    Path(argv[1]).write_text(render_openapi())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
