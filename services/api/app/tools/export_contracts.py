"""Export the committed contracts (B03).

Run inside the container::

    python -m app.tools.export_contracts openapi
    python -m app.tools.export_contracts reason-codes

Output is canonical (sorted keys, two-space indent, trailing newline), so the
same source always produces byte-identical files and `npm run check` can fail on
any drift.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from app.api.errors import contract_document
from app.config import Settings
from app.main import create_app

CONTRACTS = ("openapi", "reason-codes")

USAGE = "Usage: python -m app.tools.export_contracts {openapi|reason-codes} [--out PATH]"


def canonical(document: Any) -> str:
    """One canonical rendering, used for both export and comparison."""
    return json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def render(name: str) -> str:
    if name == "openapi":
        return canonical(create_app(Settings.for_contract_export()).openapi())
    if name == "reason-codes":
        return canonical(contract_document())
    raise SystemExit(USAGE)


def main(argv: list[str]) -> int:
    args = list(argv)
    out_path: str | None = None
    if "--out" in args:
        index = args.index("--out")
        if index + 1 >= len(args):
            sys.stderr.write(f"{USAGE}\n")
            return 2
        out_path = args[index + 1]
        del args[index : index + 2]

    if len(args) != 1 or args[0] not in CONTRACTS:
        sys.stderr.write(f"{USAGE}\n")
        return 2

    text = render(args[0])
    if out_path:
        # Written here rather than piped, so the file is UTF-8 with no shell
        # re-encoding and the bytes are exactly what the comparison expects.
        Path(out_path).write_text(text, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":  # pragma: no cover - entry point
    raise SystemExit(main(sys.argv[1:]))
