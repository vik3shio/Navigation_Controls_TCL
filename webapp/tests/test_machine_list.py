import pytest
from openpyxl import Workbook

from machine_list import read_machine_names


def make_book(path, rows):
    wb = Workbook()
    ws = wb.active
    for row in rows:
        ws.append(row)
    wb.save(str(path))
    return path


def test_reads_column_headed_machine(tmp_path):
    path = make_book(tmp_path / "m.xlsx", [
        ["Made-up list"],
        ["Machine", "Area"],
        ["Press 1", "A"],
        [None, "A"],          # blank cell is skipped
        ["press 1", "A"],     # repeat (different case) is skipped
        ["Robot 3", "B"],
        [101, "C"],           # numbers become text
    ])
    assert read_machine_names(path) == ["Press 1", "Robot 3", "101"]


def test_uses_first_column_when_there_is_no_header(tmp_path):
    path = make_book(tmp_path / "m.xlsx", [["Press 1"], ["Press 2"]])
    assert read_machine_names(path) == ["Press 1", "Press 2"]


def test_exact_header_beats_a_title_that_mentions_machines(tmp_path):
    path = make_book(tmp_path / "m.xlsx", [
        ["Machine list for testing"],
        ["Machine"],
        ["Press 1"],
    ])
    assert read_machine_names(path) == ["Press 1"]


def test_empty_sheet_is_an_error(tmp_path):
    path = make_book(tmp_path / "m.xlsx", [["Machine"]])
    with pytest.raises(ValueError):
        read_machine_names(path)


def test_file_that_is_not_excel_is_an_error(tmp_path):
    path = tmp_path / "m.xlsx"
    path.write_text("this is not a spreadsheet", encoding="utf-8")
    with pytest.raises(ValueError):
        read_machine_names(path)
