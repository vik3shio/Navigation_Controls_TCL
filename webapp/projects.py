"""Saved projects.

Each drawing gets a folder under data/projects/ that holds a copy of the drawing,
its settings (layer and start point), the machine list and the labels.
The folder name is a fingerprint of the drawing file, so uploading the same
drawing again reopens its saved project.

Labels are kept per label spot. A label spot is a dead end. Each spot's key does not
change when the start point moves, so labels survive that. Labels saved on a spot that
no longer exists (for example a junction, from an older version) are removed on load,
and the page says how many.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path

from tray_schematic import read_tray_lines, schematic_from_lines

BASE_DIR = Path(__file__).resolve().parent
PROJECTS_DIR = BASE_DIR / "data" / "projects"
SAMPLE_DXF = BASE_DIR.parent / "test_data" / "dxf" / "sample_tray.dxf"
SAMPLE_XLSX = BASE_DIR.parent / "test_data" / "excel" / "sample_machines.xlsx"

_ID_PATTERN = re.compile(r"[0-9a-f]{12}")


class ProjectNotFound(LookupError):
    """No saved project has this id."""


# ------------------------------------------------------------ public functions

def open_drawing(dxf_bytes, filename, layer):
    """Create a project for this drawing, or reopen the saved one."""
    pid = hashlib.sha1(dxf_bytes).hexdigest()[:12]
    folder = PROJECTS_DIR / pid
    is_new = not (folder / "project.json").is_file()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "drawing.dxf").write_bytes(dxf_bytes)

    if is_new:
        data = {"id": pid, "name": filename, "layer": layer, "entry": None,
                "machines": [], "machine_file": None, "labels": {}}
    else:
        data = _read(folder)
        data["name"], data["layer"] = filename, layer
    try:
        schematic = _build(folder, data)
    except ValueError:
        if is_new:
            shutil.rmtree(folder, ignore_errors=True)
        raise
    notice = _layer_notice(_prune(data, _spot_keys(schematic)))
    _write(folder, data)
    return _state(data, schematic, notice)


def load_state(pid):
    folder = _folder(pid)
    data = _read(folder)
    schematic = _build(folder, data)
    removed = _prune(data, _spot_keys(schematic))
    if removed:
        _write(folder, data)
    return _state(data, schematic, _spot_notice(removed))


def update(pid, changes):
    """Change the layer, the start point or the labels. Checks everything before saving."""
    folder = _folder(pid)
    data = _read(folder)
    old_layer = data["layer"]
    if changes.get("layer"):
        data["layer"] = str(changes["layer"]).strip()
    if "entry" in changes:
        data["entry"] = _point(changes["entry"])
    schematic = _build(folder, data)
    keys = _spot_keys(schematic)
    notice = None
    if "labels" in changes:
        data["labels"] = _check_labels(changes["labels"], keys, data["machines"])
    else:
        removed = _prune(data, keys)
        if removed and data["layer"] != old_layer:
            notice = _layer_notice(removed)
        elif removed:
            notice = f"{removed} machine(s) removed, because that end is now the start point."
    _write(folder, data)
    return _state(data, schematic, notice)


def set_machines(pid, names, filename):
    """Replace the machine list. Labels that use names no longer in the list are removed."""
    folder = _folder(pid)
    data = _read(folder)
    schematic = _build(folder, data)
    removed = 0
    labels = {}
    for key, assigned in data["labels"].items():
        kept = [name for name in assigned if name in names]
        removed += len(assigned) - len(kept)
        if kept:
            labels[key] = kept
    data["machines"], data["machine_file"], data["labels"] = names, filename, labels
    _write(folder, data)
    notice = None
    if removed:
        notice = f"{removed} machine(s) removed, because those machine names are no longer in the list."
    return _state(data, schematic, notice)


def export(pid):
    """The labels as a file for the robot. This format is a draft until the robot's input is known."""
    folder = _folder(pid)
    data = _read(folder)
    schematic = _build(folder, data)
    labels = data["labels"]
    entry = schematic["entry"]

    branches, machine_ends = [], {name: [] for name in data["machines"]}
    start_branch = next((b["id"] for b in schematic["branches"]
                         if [entry["x"], entry["y"]] in (b["points"][0], b["points"][-1])), None)
    for branch in schematic["branches"]:
        ends = []
        for spot in branch["spots"]:
            names = labels.get(spot["key"], [])
            ends.append({"id": spot["id"], "type": spot["type"],
                         "x": spot["x"], "y": spot["y"], "machines": names})
            for name in names:
                machine_ends.setdefault(name, []).append({"id": spot["id"], "branch_id": branch["id"]})
        branches.append({"id": branch["id"], "labelable": branch["labelable"],
                         "length": branch["length"], "points": branch["points"], "ends": ends})

    return {
        "format": "tcl-track-labels",
        "version": 2,
        "note": "Draft format. It will change to match the robot's input.",
        "drawing": {"name": data["name"], "layer": data["layer"]},
        "units": "drawing units (mm in the sample)",
        "start": {"x": entry["x"], "y": entry["y"], "branch_id": start_branch},
        "branches": branches,
        "machines": [{"name": name, "ends": machine_ends.get(name, [])} for name in data["machines"]],
    }


# ------------------------------------------------------------------- helpers

def _folder(pid):
    if not _ID_PATTERN.fullmatch(str(pid)):
        raise ProjectNotFound(pid)
    folder = PROJECTS_DIR / pid
    if not (folder / "project.json").is_file():
        raise ProjectNotFound(pid)
    return folder


def _read(folder):
    return json.loads((folder / "project.json").read_text(encoding="utf-8"))


def _write(folder, data):
    (folder / "project.json").write_text(json.dumps(data, indent=2), encoding="utf-8")


def _build(folder, data):
    try:
        pieces = read_tray_lines(folder / "drawing.dxf", data["layer"])
    except Exception as exc:
        raise ValueError(f"Could not read that DXF file: {exc}") from exc
    entry = tuple(data["entry"]) if data.get("entry") else None
    return schematic_from_lines(pieces, entry=entry)


def _state(data, schematic, notice=None):
    return {
        "id": data["id"],
        "name": data["name"],
        "layer": data["layer"],
        "machines": data["machines"],
        "machine_file": data["machine_file"],
        "labels": data["labels"],
        "notice": notice,
        "schematic": schematic,
    }


def _spot_keys(schematic):
    return {spot["key"] for branch in schematic["branches"] for spot in branch["spots"]}


def _prune(data, keys):
    """Drop labels on track ends that are gone. Returns how many machines were removed."""
    removed = 0
    for key in [key for key in data["labels"] if key not in keys]:
        removed += len(data["labels"].pop(key))
    return removed


def _layer_notice(count):
    if not count:
        return None
    return f"{count} machine(s) removed, because those track ends are not on this layer."


def _spot_notice(count):
    if not count:
        return None
    return f"{count} machine(s) removed, because those track ends can no longer hold machines."


def _check_labels(raw, keys, machines):
    if not isinstance(raw, dict):
        raise ValueError("Labels must map each track end to a list of machines.")
    clean = {}
    for key, names in raw.items():
        if key not in keys:
            raise ValueError("A labelled track end is not on this drawing. Reload the page.")
        if not isinstance(names, list):
            raise ValueError("Each track end needs a list of machine names.")
        chosen = []
        for name in names:
            if name not in machines:
                raise ValueError(f'"{name}" is not in the machine list.')
            if name not in chosen:
                chosen.append(name)
        if chosen:
            clean[key] = chosen
    return clean


def _point(value):
    if not value:
        return None
    try:
        return [float(value[0]), float(value[1])]
    except (TypeError, ValueError, IndexError) as exc:
        raise ValueError("The start point must be two numbers.") from exc
