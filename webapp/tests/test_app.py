import pytest

import projects


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(projects, "PROJECTS_DIR", tmp_path / "projects")
    import app as web

    web.app.config["TESTING"] = True
    return web.app.test_client()


def test_upload_label_and_export(client):
    r = client.post("/api/projects", data={"use_sample": "1", "layer": "CABLE_TRAY"})
    assert r.status_code == 200
    pid = r.get_json()["id"]

    r = client.post(f"/api/projects/{pid}/machines", data={"use_sample": "1"})
    assert r.status_code == 200
    state = r.get_json()
    assert state["machines"][0] == "P101"
    spot = next(sp for b in state["schematic"]["branches"] if b["labelable"] for sp in b["spots"])

    r = client.put(f"/api/projects/{pid}", json={"labels": {spot["key"]: ["P101"]}})
    assert r.status_code == 200
    assert r.get_json()["labels"] == {spot["key"]: ["P101"]}

    r = client.get(f"/api/projects/{pid}/export")
    assert r.status_code == 200
    machine = next(m for m in r.get_json()["machines"] if m["name"] == "P101")
    assert [e["id"] for e in machine["ends"]] == [spot["id"]]


def test_errors_are_readable(client):
    r = client.post("/api/projects", data={"layer": "CABLE_TRAY"})
    assert r.status_code == 400 and "dxf" in r.get_json()["error"].lower()

    r = client.post("/api/projects", data={"use_sample": "1", "layer": "NO_SUCH_LAYER"})
    assert r.status_code == 400 and "No tray lines" in r.get_json()["error"]
