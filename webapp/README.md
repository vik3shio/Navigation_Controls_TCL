# Pi web app: cable tray labels

This is the code for the web app that runs on the Raspberry Pi. Run the commands below from this `webapp/` folder. The reference layout and other example inputs are in [`../test_data/`](../test_data/), including the files used by the "Use sample" buttons.

Cable tray labelling web app. Load a DXF drawing of the tray, see a simple schematic
with turn markers, load the machine list from Excel, then label the ends of the branches
with machines. Changes save automatically and can be exported as a JSON file.
It runs on a laptop first, then on the Raspberry Pi.

The sample drawing and machine list are made up. The sample drawing is drawn from the
hand sketch (14 junctions, 4 corners, 17 dead ends).

## Run it on your laptop (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe make_sample_dxf.py
.\.venv\Scripts\python.exe make_sample_machines.py
.\.venv\Scripts\python.exe app.py
```

Then open http://127.0.0.1:5000 in a browser.

## Run the tests

```powershell
.\.venv\Scripts\python.exe -m pip install pytest
.\.venv\Scripts\python.exe -m pytest
```

## How to use it

1. **Drawing.** Choose a DXF file, or use the sample. Only lines on the tray layer are read
   (the layer box, default `CABLE_TRAY`).
2. **Machines.** Choose an Excel file (.xlsx), or use the sample. The names come from the
   column headed "Machine". Without that header, the first column is used. Blank and
   repeated names are skipped.
3. **Label.** Pick a machine in the list, then click the dots at the ends of the track.
   Click a dot again to remove that machine. A dot can hold several machines (a dark
   number shows how many).
   - **Dead end** (circle): the end of a leg.
   - **Branch end** (square): where a leg leaves the main track.
   - Track sections between two junctions cannot be labelled.
   - The START end cannot hold machines, so it has no dot.
4. **Details.** Click a dot, or a section of track, to see the ends of that branch in the
   right-hand panel. Remove machines there with the x, or add them from the list.
5. **Start point.** START is the green marker. To move it, select a dead end and press
   "Make this the start point". Any machines on that end are removed, and the page says how many.
   Left and right turns are measured walking away from START.
6. **Export labels** downloads a JSON file with every branch, its ends and the machines on
   each end. The format is a draft until the robot's input format is known.

Press Escape to stop picking a machine.

## Where things are

- `tray_schematic.py`: reads the DXF and builds the schematic: joints, corners, junctions,
  branches, turn letters and the label ends.
- `machine_list.py`: reads the Excel machine list.
- `projects.py`: saved projects and the export file.
- `app.py`: the web server and its API.
- `templates/index.html`, `static/app.js`, `static/style.css`: the page.
- `make_sample_dxf.py`, `make_sample_machines.py`: make the sample files in `../test_data/` (`dxf/` and `excel/`).
- `data/projects/`: saved projects (one folder per drawing; not in Git).

## Notes

- Branch ids (B1, B2, ...) and end ids (B1.1, B1.2, ...) are stored in the export for the
  robot. They are not shown on the page. They stay the same when the start point moves.
- Labels are kept per end. Reopening the same drawing reopens its labels. If a layer change or
  a start point move removes an end, its machines are removed and the page says how many.
- DXF only. DWG, PDF and .xls are not read yet.
- Trays drawn as double lines are read as two tracks. Use a single-line drawing for now.
- On the Pi, set `TRAY_HOST=0.0.0.0` so other devices on the network can connect. The default
  is `127.0.0.1` (this computer only).
