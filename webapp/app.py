"""Cable tray labelling web app (prototype).

Run it:      python app.py
Then open:   http://127.0.0.1:5000
"""
import os
import tempfile
from pathlib import Path

from flask import Flask, jsonify, render_template, request

import projects
from machine_list import read_machine_names

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # refuse uploads over 50 MB


@app.errorhandler(projects.ProjectNotFound)
def project_missing(_error):
    return jsonify(error="That project was not found. Load the drawing again."), 404


@app.errorhandler(ValueError)
def bad_request(error):
    return jsonify(error=str(error)), 400


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/projects")
def create_project():
    layer = request.form.get("layer", "CABLE_TRAY").strip() or "CABLE_TRAY"
    if request.form.get("use_sample") == "1":
        data = projects.SAMPLE_DXF.read_bytes()
        return jsonify(projects.open_drawing(data, "sample_tray.dxf", layer))
    upload = request.files.get("file")
    if upload is None or not upload.filename.lower().endswith(".dxf"):
        raise ValueError("Please choose a .dxf file.")
    return jsonify(projects.open_drawing(upload.read(), Path(upload.filename).name, layer))


@app.get("/api/projects/<pid>")
def get_project(pid):
    return jsonify(projects.load_state(pid))


@app.put("/api/projects/<pid>")
def change_project(pid):
    return jsonify(projects.update(pid, request.get_json(silent=True) or {}))


@app.post("/api/projects/<pid>/machines")
def upload_machines(pid):
    if request.form.get("use_sample") == "1":
        names = read_machine_names(projects.SAMPLE_XLSX)
        return jsonify(projects.set_machines(pid, names, "sample_machines.xlsx"))
    upload = request.files.get("file")
    if upload is None or not upload.filename.lower().endswith(".xlsx"):
        raise ValueError("Please choose an Excel file (.xlsx).")
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "machines.xlsx"
        upload.save(str(path))
        names = read_machine_names(path)
    return jsonify(projects.set_machines(pid, names, Path(upload.filename).name))


@app.get("/api/projects/<pid>/export")
def export_project(pid):
    response = jsonify(projects.export(pid))
    response.headers["Content-Disposition"] = f'attachment; filename="track-labels-{pid}.json"'
    return response


if __name__ == "__main__":
    # 127.0.0.1 = this computer only. On the Pi, set TRAY_HOST=0.0.0.0 so other devices can connect.
    host = os.environ.get("TRAY_HOST", "127.0.0.1")
    app.run(host=host, port=5000, debug=os.environ.get("TRAY_DEBUG") == "1")
