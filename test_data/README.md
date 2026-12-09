# Test data

Example inputs for testing the Pi web app and the route code.

| Folder | Contents |
|---|---|
| `dxf/` | Example layout DXF files. `TCL_Example_Layout_E-101.dxf` is the reference layout. `sample_tray.dxf` is the made-up layout used by the "Use sample" button (made by `webapp/make_sample_dxf.py`). |
| `excel/` | Example Excel files. `sample_machines.xlsx` is the made-up machine list used by the "Use sample" button (made by `webapp/make_sample_machines.py`). |
| `routes/` | Example route CSVs. `route.csv` uses `distance_m,action` columns. The current Pi code does not read it. The Pi code takes route strings such as `2R` instead. |

Keep generated test files here, not in `docs/`.
