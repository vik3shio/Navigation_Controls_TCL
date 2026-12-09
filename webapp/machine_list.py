"""Read machine names from an Excel (.xlsx) file.

The names come from the column headed "Machine" (also accepted: "Machines",
"Machine name", "Name"). If no such header is found in the first 10 rows,
the first column is used. Blank cells and repeated names are skipped.
"""
from openpyxl import load_workbook

HEADER_WORDS = {"machine", "machines", "machine name", "machine names", "name", "names"}
SEARCH_ROWS = 10


def read_machine_names(path):
    try:
        workbook = load_workbook(str(path), read_only=True, data_only=True)
    except Exception as exc:
        raise ValueError(f"Could not open that Excel file: {exc}") from exc
    try:
        rows = [list(row) for row in workbook.active.iter_rows(values_only=True)]
    finally:
        workbook.close()

    column, first_row = _find_header(rows)
    names, seen = [], set()
    for row in rows[first_row:]:
        if column < len(row) and row[column] is not None:
            name = _clean(row[column])
            key = name.lower()
            if name and key not in HEADER_WORDS and key not in seen:
                seen.add(key)
                names.append(name)
    if not names:
        raise ValueError('No machine names found. Put them in a column headed "Machine".')
    return names


def _find_header(rows):
    """Return (column index, first data row index). Exact header words win over partial matches."""
    head = rows[:SEARCH_ROWS]
    for exact in (True, False):
        for r, row in enumerate(head):
            for c, cell in enumerate(row):
                if isinstance(cell, str):
                    text = cell.strip().lower()
                    if (text in HEADER_WORDS) if exact else ("machine" in text):
                        return c, r + 1
    return 0, 0


def _clean(value):
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return " ".join(str(value).split())
