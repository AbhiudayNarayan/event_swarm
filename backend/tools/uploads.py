"""Read uploaded files in memory. The name a browser sends is never used as a path."""

import csv
import io
import zipfile
from typing import Any

from fastapi import HTTPException, UploadFile

MAX_BYTES = 5 * 1024 * 1024
MAX_UNPACKED_BYTES = 50 * 1024 * 1024


async def read_limited(file: UploadFile) -> bytes:
    content = await file.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise HTTPException(413, "The file is larger than 5 MB.")
    return content


def decode_text(content: bytes) -> str:
    if b"\x00" in content:
        raise HTTPException(415, "This is not a text file. Save it as CSV in UTF-8 and try again.")
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise HTTPException(415, "The file is not UTF-8 text. Save it as CSV UTF-8 and try again.") from error


async def read_people_table(file: UploadFile) -> list[dict[str, str]]:
    """Return the rows of a .csv or .xlsx file, with lower-case column names."""
    name = (file.filename or "").lower()
    content = await read_limited(file)
    if name.endswith(".csv"):
        rows = list(csv.reader(io.StringIO(decode_text(content), newline="")))
    elif name.endswith(".xlsx"):
        rows = _xlsx_rows(content)
    else:
        raise HTTPException(415, "Upload a .csv or .xlsx file.")
    return table_to_dicts(rows)


def table_to_dicts(rows: list[list[Any]]) -> list[dict[str, str]]:
    if not rows:
        return []
    header = [str(cell or "").strip().lower() for cell in rows[0]]
    people = []
    for row in rows[1:]:
        cells = ["" if cell is None else str(cell).strip() for cell in row]
        if any(cells):
            people.append(dict(zip(header, cells, strict=False)))
    return people


def _xlsx_rows(content: bytes) -> list[list[Any]]:
    import openpyxl

    problem = HTTPException(415, "This is not a valid Excel file.")
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            if "xl/workbook.xml" not in archive.namelist():
                raise problem
            if sum(item.file_size for item in archive.infolist()) > MAX_UNPACKED_BYTES:
                raise HTTPException(413, "The Excel file is too large once unpacked.")
        sheet = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True).active
        return [list(row) for row in sheet.iter_rows(values_only=True)]
    except HTTPException:
        raise
    except Exception as error:
        raise problem from error
