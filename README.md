# ME481 - TCL Navigation Controls

Arduino firmware, Raspberry Pi control software, and a Pi web app (in progress) for the TCL turn-counter navigation project.

## Folder guide

| Folder | Contents |
|---|---|
| `firmware/arduino_r0/` | Arduino sketch. The folder name must match the `.ino` file name. |
| `pi/pi_r0/` | Pi control code. `main.py` runs a route; `sensors.py`, `arduino_link.py`, `guidance.py`, `turn_counter.py`, `config.py` hold the rest. |
| `pi/pi_r0/sim/` | Desktop simulator with fake `gpiozero` and `serial` modules. |
| `webapp/` | Web app that runs on the Pi (being written in a separate session). |
| `test_data/` | Example inputs for testing: DXF layouts, Excel files, route CSVs. See [test_data/README.md](test_data/README.md). |
| `docs/drawings/` | Layout drawings (PDF). |
| `docs/project/` | Project slides. |
| `docs/reference/` | Datasheets, e.g. RPLidar A2M8. |
| `personal/` | Personal course records. Git-ignored, never committed. |

## Running

Simulator (no hardware needed), from the repo root:

```powershell
python pi\pi_r0\sim\sim.py
```

An optional route argument can be passed after the script name, such as `2R`. The default is `2R`.

On the Pi, from `pi/pi_r0/`:

```bash
python3 main.py 2R
```

## Conventions

- Web app code goes in `webapp/`.
- Test inputs go in `test_data/`, not `docs/`.
- Nothing in `personal/` is committed.
