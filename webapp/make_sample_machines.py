"""Make a made-up machine list (Excel) for testing. No real plant data.

Run from the webapp folder:   python make_sample_machines.py
It writes test_data/excel/sample_machines.xlsx. The names match the tags in the sketch.
"""
from pathlib import Path

from openpyxl import Workbook

OUT = Path(__file__).resolve().parents[1] / "test_data" / "excel" / "sample_machines.xlsx"

MACHINES = ["P101", "P102", "P103", "P104", "W101", "W102", "RC101", "RC102"]


def main():
    wb = Workbook()
    ws = wb.active
    ws.title = "Machines"
    ws.append(["Made-up machine list for testing"])  # title row, to check header search
    ws.append(["Machine"])
    for name in MACHINES:
        ws.append([name])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(OUT))
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
