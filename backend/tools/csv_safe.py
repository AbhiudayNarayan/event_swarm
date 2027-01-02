"""CSV that survives commas, quotes and line breaks, and that a spreadsheet will not run as formulas.

frontend/src/csv.js writes the same format.
"""

import csv
import io
import re
from typing import Any

# A cell that starts like a formula gets a single quote in front, and reading removes exactly one again.
_FORMULA = re.compile(r"^'*[=+\-@\t\r]")
_GUARDED = re.compile(r"^'+[=+\-@\t\r]")


def guard(cell: Any) -> Any:
    return f"'{cell}" if isinstance(cell, str) and _FORMULA.match(cell) else cell


def unguard(cell: str) -> str:
    return cell[1:] if _GUARDED.match(cell) else cell


def write_csv(rows: list[list[Any]]) -> str:
    buffer = io.StringIO(newline="")
    csv.writer(buffer).writerows([guard("" if cell is None else cell) for cell in row] for row in rows)
    return buffer.getvalue()


def read_csv(text: str) -> list[list[str]]:
    return [[unguard(cell) for cell in row] for row in csv.reader(io.StringIO(text, newline=""))]
