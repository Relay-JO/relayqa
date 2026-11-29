"""Print the server's own description of its REST answers (OpenAPI), as the file the UI's types are generated from.

The description is the one FastAPI builds from the pydantic shapes in each module's `shapes.py`. `npm run types` in
`web/` runs this tool and turns its output into `web/openapi.json` and then `web/src/lib/apiSchema.ts`. It needs the
API's virtual environment, since it imports the app:

Usage:
    cd web && npm run types
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api"))

from app.main import create_app  # noqa: E402  (the path above must be set before the app can be imported)


def main() -> None:
    """Write the description to stdout: sorted keys, two-space indent, one trailing newline, LF line endings."""
    text = json.dumps(create_app(serve_web=False).openapi(), indent=2, sort_keys=True, ensure_ascii=False)
    sys.stdout.buffer.write((text + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
