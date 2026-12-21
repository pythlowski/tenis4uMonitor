"""Write the OpenAPI schema for the frontend's generated types.

    python src/api/export_openapi.py web/src/app/api/openapi.json
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # src/ when run as a script

from api.app import build_app  # noqa: E402


def main() -> None:
    schema = json.dumps(build_app().openapi(), indent=2, ensure_ascii=False) + "\n"
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(schema, encoding="utf-8")
    else:
        sys.stdout.write(schema)


if __name__ == "__main__":
    main()
