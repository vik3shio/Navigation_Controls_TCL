import json

import pytest

import projects

MACHINES = ["Press 1", "Press 2", "Packing"]


@pytest.fixture(autouse=True)
def separate_store(tmp_path, monkeypatch):
    """Keep test projects out of the real data folder."""
    monkeypatch.setattr(projects, "PROJECTS_DIR", tmp_path / "projects")


def open_sample(layer="CABLE_TRAY"):
    return projects.open_drawing(projects.SAMPLE_DXF.read_bytes(), "sample_tray.dxf", layer)


def labelable_spots(state):
    return [sp for b in state["schematic"]["branches"] if b["labelable"] for sp in b["spots"]]


def first_spot(state):
    return labelable_spots(state)[0]


def test_same_drawing_reopens_the_same_project_and_keeps_labels():
    state = open_sample()
    pid = state["id"]
    assert len(pid) == 12
    projects.set_machines(pid, MACHINES, "machines.xlsx")
    key = first_spot(state)["key"]
    projects.update(pid, {"labels": {key: ["Press 1"]}})
    again = open_sample()
    assert again["id"] == pid
    assert again["labels"] == {key: ["Press 1"]}


def test_labels_must_point_at_real_ends_and_machines():
    state = open_sample()
    pid = state["id"]
    projects.set_machines(pid, MACHINES, "machines.xlsx")
    with pytest.raises(ValueError):
        projects.update(pid, {"labels": {"0,0|1,1>0,0": ["Press 1"]}})
    with pytest.raises(ValueError):
        projects.update(pid, {"labels": {first_spot(state)["key"]: ["Not a machine"]}})


def test_a_track_section_cannot_be_labelled():
    state = open_sample()
    pid = state["id"]
    projects.set_machines(pid, MACHINES, "machines.xlsx")
    section = next(b for b in state["schematic"]["branches"] if not b["labelable"])
    fake = section["key"] + ">" + "0.0,0.0"
    with pytest.raises(ValueError):
        projects.update(pid, {"labels": {fake: ["Press 1"]}})


def test_labels_on_a_junction_are_removed_on_load_with_a_notice():
    state = open_sample()
    pid = state["id"]
    projects.set_machines(pid, MACHINES, "machines.xlsx")
    # A label saved by an older version on a junction end, which can no longer hold machines.
    data_file = projects.PROJECTS_DIR / pid / "project.json"
    data = json.loads(data_file.read_text(encoding="utf-8"))
    data["labels"]["0,0|1,1>0,0"] = ["Press 1"]
    data_file.write_text(json.dumps(data), encoding="utf-8")
    again = projects.load_state(pid)
    assert again["labels"] == {}
    assert "can no longer hold machines" in again["notice"]


def test_moving_the_start_keeps_labels():
    state = open_sample()
    pid = state["id"]
    projects.set_machines(pid, MACHINES, "machines.xlsx")
    key = first_spot(state)["key"]
    projects.update(pid, {"labels": {key: ["Press 1", "Packing"]}})
    far = labelable_spots(state)[-1]
    moved = projects.update(pid, {"entry": [far["x"], far["y"]]})
    assert moved["labels"] == {key: ["Press 1", "Packing"]}
    assert moved["notice"] is None
    assert moved["schematic"]["entry"] == {"x": far["x"], "y": far["y"]}


def test_removing_a_machine_removes_its_labels():
    state = open_sample()
    pid = state["id"]
    projects.set_machines(pid, MACHINES, "machines.xlsx")
    key = first_spot(state)["key"]
    projects.update(pid, {"labels": {key: ["Press 1", "Packing"]}})
    result = projects.set_machines(pid, ["Press 1"], "machines.xlsx")
    assert result["labels"] == {key: ["Press 1"]}
    assert "removed" in result["notice"]


def test_the_start_point_cannot_be_labelled():
    state = open_sample()
    projects.set_machines(state["id"], MACHINES, "machines.xlsx")
    start = state["schematic"]["entry"]
    assert not any(sp["x"] == start["x"] and sp["y"] == start["y"] for sp in labelable_spots(state))


def test_moving_the_start_onto_a_labelled_end_removes_its_labels():
    state = open_sample()
    pid = state["id"]
    projects.set_machines(pid, MACHINES, "machines.xlsx")
    far = labelable_spots(state)[-1]
    projects.update(pid, {"labels": {far["key"]: ["Press 1"]}})
    moved = projects.update(pid, {"entry": [far["x"], far["y"]]})
    assert far["key"] not in moved["labels"]
    assert moved["notice"] == "1 machine(s) removed, because that end is now the start point."
    assert moved["schematic"]["entry"] == {"x": far["x"], "y": far["y"]}


def test_export_lists_ends_branches_and_machines():
    state = open_sample()
    pid = state["id"]
    projects.set_machines(pid, MACHINES, "machines.xlsx")
    spot = first_spot(state)
    projects.update(pid, {"labels": {spot["key"]: ["Press 1"]}})
    out = projects.export(pid)
    assert out["version"] == 2
    assert out["start"]["branch_id"] is not None  # the start sits on a branch
    assert len(out["branches"]) == state["schematic"]["counts"]["branches"]
    press = next(m for m in out["machines"] if m["name"] == "Press 1")
    assert press["ends"] == [{"id": spot["id"], "branch_id": next(
        b["id"] for b in out["branches"] for e in b["ends"] if e["id"] == spot["id"])}]
    labelled = next(e for b in out["branches"] for e in b["ends"] if e["id"] == spot["id"])
    assert labelled["machines"] == ["Press 1"]


def test_unknown_or_unsafe_project_ids_are_refused():
    with pytest.raises(projects.ProjectNotFound):
        projects.load_state("0" * 12)
    with pytest.raises(projects.ProjectNotFound):
        projects.load_state("../../secrets")
