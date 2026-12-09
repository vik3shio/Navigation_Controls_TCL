// Cable tray labels: the page. The server reads the DXF and the Excel file and keeps the
// labels. This file draws the schematic, lets the operator pick machines, and sends the
// changes back.
(() => {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";
  const TRACK_COLOUR = "#334155";
  const PALETTE = ["#e11d48", "#0284c7", "#16a34a", "#d97706", "#7c3aed",
                   "#0d9488", "#ea580c", "#db2777", "#4f46e5", "#65a30d"];

  const $ = (id) => document.getElementById(id);
  const els = {
    setup: $("setup"),
    notice: $("notice"),
    projectName: $("project-name"),
    saveState: $("save-state"),
    exportLink: $("export"),
    layer: $("layer"),
    drawingFile: $("drawing-file"),
    sampleDrawing: $("sample-drawing"),
    drawingStatus: $("drawing-status"),
    machineFile: $("machine-file"),
    sampleMachines: $("sample-machines"),
    machineStatus: $("machine-status"),
    stats: $("stats"),
    machineCount: $("machine-count"),
    machineList: $("machine-list"),
    machineEmpty: $("machine-empty"),
    activeBanner: $("active-banner"),
    activeText: $("active-text"),
    stopActive: $("stop-active"),
    svg: $("schematic"),
    drawingEmpty: $("drawing-empty"),
    detailsTitle: $("details-title"),
    detailsEmpty: $("details-empty"),
    detailsBody: $("details-body"),
  };

  let project = null;   // the saved project as the server last sent it, plus local label changes
  let active = null;    // machine picked in the list; clicks on dots add or remove it
  let selected = null;  // { branch: id, spot: key or null } shown in the details panel
  let noticeTimer = null;
  let saveQueue = Promise.resolve();

  // ------------------------------------------------------------ small helpers

  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    for (const [name, value] of Object.entries(attrs || {})) {
      if (value === null || value === undefined || value === false) continue;
      if (name === "text") node.textContent = value;
      else if (name === "class") node.className = value;
      else if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
      else node.setAttribute(name, value === true ? "" : String(value));
    }
    for (const child of [].concat(children || [])) {
      if (child !== null && child !== undefined && child !== false) node.append(child);
    }
    return node;
  }

  function svgEl(tag, attrs, parent) {
    const node = document.createElementNS(SVG_NS, tag);
    for (const [name, value] of Object.entries(attrs || {})) node.setAttribute(name, String(value));
    if (parent) parent.append(node);
    return node;
  }

  const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

  function colourOf(name) {
    const index = project ? project.machines.indexOf(name) : -1;
    return PALETTE[Math.max(index, 0) % PALETTE.length];
  }

  function labelsOf(key) {
    return (project && project.labels[key]) || [];
  }

  function branchById(id) {
    return project ? project.schematic.branches.find((b) => b.id === id) : undefined;
  }

  function allSpots() {
    if (!project) return [];
    return project.schematic.branches.flatMap((branch) => branch.spots.map((spot) => ({ spot, branch })));
  }

  function endsUsing(name) {
    return allSpots().filter(({ spot }) => labelsOf(spot.key).includes(name)).length;
  }

  function branchColour(branch) {
    for (const spot of branch.spots) {
      const names = labelsOf(spot.key);
      if (names.length) return colourOf(names[0]);
    }
    return null;
  }

  // Walk along a track from one of its ends (index 0 or the last point) and return the
  // point found `distance` away, plus the direction of travel there.
  function along(points, fromIndex, distance) {
    const step = fromIndex === 0 ? 1 : -1;
    let [x, y] = points[fromIndex];
    let index = fromIndex;
    let left = distance;
    let dx = 1;
    let dy = 0;
    while (index + step >= 0 && index + step < points.length) {
      const [nx, ny] = points[index + step];
      const length = Math.hypot(nx - x, ny - y) || 1;
      dx = (nx - x) / length;
      dy = (ny - y) / length;
      if (length >= left) return { x: x + dx * left, y: y + dy * left, dx, dy };
      left -= length;
      x = nx;
      y = ny;
      index += step;
    }
    return { x, y, dx, dy };
  }

  // The drawing's y goes up; the screen's y goes down.
  const screen = (x, y) => [x, -y];

  function pointsAttr(branch) {
    return branch.points.map(([x, y]) => `${x},${-y}`).join(" ");
  }

  // ------------------------------------------------------------ messages and saving

  function notify(message, kind = "info") {
    clearTimeout(noticeTimer);
    els.notice.textContent = message;
    els.notice.className = `notice ${kind}`;
    els.notice.hidden = !message;
    if (message && kind !== "error") {
      noticeTimer = setTimeout(() => { els.notice.hidden = true; }, 6000);
    }
  }

  function setSaveState(text) {
    els.saveState.textContent = text;
    els.saveState.hidden = !text;
  }

  async function api(path, options) {
    const response = await fetch(path, options);
    let body = null;
    try {
      body = await response.json();
    } catch (error) {
      body = null;
    }
    if (!response.ok) {
      throw new Error((body && body.error) || `Something went wrong (${response.status}).`);
    }
    return body;
  }

  const sendJson = (method, data) => ({
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });

  // Changes go to the server one after another, so quick clicks cannot arrive out of order.
  // makePayload runs when the change is sent, so it always uses the latest labels.
  function sendChange(makePayload, doneMessage) {
    setSaveState("Saving…");
    const id = project.id;
    saveQueue = saveQueue
      .then(async () => {
        if (!project || project.id !== id) return;
        const payload = makePayload();
        const state = await api(`/api/projects/${encodeURIComponent(id)}`, sendJson("PUT", payload));
        if (!project || project.id !== id) return;
        project.schematic = state.schematic;
        if ("layer" in payload) {
          project.layer = state.layer;
          project.labels = state.labels;
          els.layer.value = state.layer;
        }
        setSaveState("Saved");
        if (state.notice) notify(state.notice, "info");
        else if (doneMessage) notify(doneMessage, "success");
        renderAll();
      })
      .catch(async (error) => {
        notify(error.message, "error");
        setSaveState("");
        await reloadProject();
      });
  }

  async function reloadProject() {
    if (!project) return;
    try {
      showProject(await api(`/api/projects/${encodeURIComponent(project.id)}`));
    } catch (error) {
      notify(error.message, "error");
      clearProject();
    }
  }

  // ------------------------------------------------------------ loading

  function showProject(data) {
    project = data;
    if (selected && !branchById(selected.branch)) selected = null;
    if (active && !project.machines.includes(active)) active = null;
    // Fold the setup away once both files are in, so the track is on screen.
    els.setup.open = !project.machine_file;
    history.replaceState(null, "", `?project=${encodeURIComponent(project.id)}`);
    els.layer.value = project.layer;
    renderAll();
  }

  function clearProject() {
    project = null;
    active = null;
    selected = null;
    setSaveState("");
    history.replaceState(null, "", location.pathname);
    renderAll();
  }

  function drawingForm(extra) {
    const form = new FormData();
    form.append("layer", els.layer.value.trim() || "CABLE_TRAY");
    for (const [name, value] of Object.entries(extra)) form.append(name, value);
    return form;
  }

  async function loadDrawing(form) {
    try {
      const state = await api("/api/projects", { method: "POST", body: form });
      showProject(state);
      const ignored = state.schematic.unconnected_pieces;
      if (ignored) {
        notify(`Drawing loaded. ${plural(ignored, "piece")} not joined to the main track ${ignored === 1 ? "was" : "were"} ignored.`, "info");
      } else {
        notify("Drawing loaded.", "success");
      }
    } catch (error) {
      notify(error.message, "error");
    }
  }

  async function loadMachines(form) {
    if (!project) {
      notify("Load a drawing first, then the machine list.", "error");
      return;
    }
    try {
      const state = await api(`/api/projects/${encodeURIComponent(project.id)}/machines`, { method: "POST", body: form });
      showProject(state);
      if (state.notice) notify(state.notice, "info");
      else notify(`${plural(state.machines.length, "machine")} loaded.`, "success");
    } catch (error) {
      notify(error.message, "error");
    }
  }

  // ------------------------------------------------------------ labelling

  function toggleMachine(key, name) {
    const names = labelsOf(key);
    const next = names.includes(name) ? names.filter((n) => n !== name) : [...names, name];
    if (next.length) project.labels[key] = next;
    else delete project.labels[key];
    renderAll();
    sendChange(() => ({ labels: project.labels }));
  }

  function useAsStart(spot) {
    // The server also removes labels from the new start end; do the same here straight away.
    const removed = labelsOf(spot.key).length;
    delete project.labels[spot.key];
    renderAll();
    sendChange(() => ({ entry: [spot.x, spot.y] }),
      removed ? `Start point moved. ${plural(removed, "machine")} removed from that end.` : "Start point moved.");
  }

  function toggleActive(name) {
    active = active === name ? null : name;
    renderAll();
  }

  function stopActive() {
    if (!active) return;
    active = null;
    renderAll();
  }

  function onDotClick(branch, spot) {
    if (active) {
      toggleMachine(spot.key, active);
      return;
    }
    selected = { branch: branch.id, spot: spot.key };
    renderDrawing();
    renderDetails();
  }

  function onTrackClick(branch) {
    if (active) {
      notify(`Click a dot at the end of a branch to add or remove ${active}. The track itself cannot be labelled.`, "info");
    }
    selected = { branch: branch.id, spot: null };
    renderDrawing();
    renderDetails();
  }

  // ------------------------------------------------------------ rendering

  function renderAll() {
    const loaded = Boolean(project);
    els.projectName.textContent = loaded ? project.name : "No drawing loaded";
    els.exportLink.hidden = !loaded;
    if (loaded) els.exportLink.href = `/api/projects/${encodeURIComponent(project.id)}/export`;
    els.drawingStatus.textContent = loaded ? project.name : "Not loaded yet";
    els.machineStatus.textContent = loaded && project.machine_file
      ? `${project.machine_file}: ${plural(project.machines.length, "machine")}`
      : "Not loaded yet";
    renderStats();
    renderMachines();
    renderDrawing();
    renderDetails();
  }

  function renderStats() {
    els.stats.hidden = !project;
    els.stats.replaceChildren();
    if (!project) return;
    const c = project.schematic.counts;
    const items = [
      [c.label_spots, "ends to label"],
      [c.labelable_branches, "branches with ends"],
      [c.dead_ends, "dead ends"],
      [c.tees + c.crosses, "junctions"],
      [c.corners, "corners"],
    ];
    els.stats.append(...items.map(([number, label]) =>
      el("div", { class: "stat" }, [el("strong", { text: String(number) }), el("span", { text: label })])));
  }

  function renderMachines() {
    const names = project ? project.machines : [];
    els.machineCount.textContent = String(names.length);
    els.machineEmpty.hidden = names.length > 0;
    els.machineEmpty.textContent = project
      ? "Load the machine list (Excel) to see names here."
      : "Load a drawing first.";
    els.machineList.replaceChildren(...names.map((name) => {
      const ends = endsUsing(name);
      const isActive = active === name;
      return el("li", {}, el("button", {
        type: "button",
        class: `machine${isActive ? " active" : ""}`,
        "aria-pressed": String(isActive),
        onclick: () => toggleActive(name),
      }, [
        el("span", { class: "swatch", style: `background:${colourOf(name)}` }),
        el("span", { class: "machine-name", text: name }),
        el("span", { class: "machine-meta", text: ends ? plural(ends, "end") : "not placed" }),
      ]));
    }));
    els.activeBanner.hidden = !active;
    els.activeText.textContent = active ? `Adding or removing ${active}` : "";
  }

  function badge(parent, cx, cy, r, text, kind, u) {
    svgEl("circle", { cx, cy, r, class: `badge ${kind}`, "stroke-width": u * 0.22 }, parent);
    const label = svgEl("text", {
      x: cx,
      y: cy,
      class: `badge-text ${kind === "turn" ? "dark" : "light"}`,
      "font-size": r * 1.3,
      "text-anchor": "middle",
      "dominant-baseline": "central",
    }, parent);
    label.textContent = text;
  }

  function drawSpot(parent, branch, spot, [cx, cy], u) {
    const names = labelsOf(spot.key);
    const r = u * 1.0;
    const group = svgEl("g", {
      class: "spot",
      tabindex: "0",
      role: "button",
      "aria-label": `${spot.type === "dead_end" ? "Dead end" : "Branch end"}. Machines: ${names.join(", ") || "none"}.`,
    }, parent);
    const title = svgEl("title", {}, group);
    title.textContent = `${spot.type === "dead_end" ? "Dead end" : "Branch end"}: ${names.join(", ") || "no machines yet"}`;
    svgEl("circle", { cx, cy, r: u * 2.2, class: "spot-hit" }, group);
    if (selected && selected.spot === spot.key) {
      svgEl("circle", { cx, cy, r: u * 1.8, class: "spot-halo", "stroke-width": u * 0.45 }, group);
    }
    const shape = { fill: names.length ? colourOf(names[0]) : "#ffffff", "stroke-width": u * 0.3 };
    if (spot.type === "dead_end") {
      svgEl("circle", { cx, cy, r, class: "spot-dot", ...shape }, group);
    } else {
      svgEl("rect", { x: cx - r, y: cy - r, width: 2 * r, height: 2 * r, rx: r * 0.3, class: "spot-dot", ...shape }, group);
    }
    if (names.length > 1) {
      const bx = cx + r * 0.95;
      const by = cy - r * 0.95;
      svgEl("circle", { cx: bx, cy: by, r: r * 0.65, class: "count-bubble" }, group);
      const count = svgEl("text", {
        x: bx,
        y: by,
        class: "count-text",
        "font-size": r * 0.9,
        "text-anchor": "middle",
        "dominant-baseline": "central",
      }, group);
      count.textContent = String(names.length);
    }
    const press = () => onDotClick(branch, spot);
    group.addEventListener("click", press);
    group.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        press();
      }
    });
  }

  function renderDrawing() {
    const svg = els.svg;
    svg.replaceChildren();
    svg.toggleAttribute("hidden", !project); // SVG elements have no .hidden property
    els.drawingEmpty.hidden = Boolean(project);
    if (!project) return;

    const sch = project.schematic;
    const b = sch.bounds;
    const span = Math.max(b.maxx - b.minx, b.maxy - b.miny);
    const pad = span * 0.05;
    const width = b.maxx - b.minx + 2 * pad;
    const height = b.maxy - b.miny + 2 * pad;
    const u = Math.max(width, height) / 110; // one size unit: markers scale with the drawing
    svg.setAttribute("viewBox", `${b.minx - pad} ${-b.maxy - pad} ${width} ${height}`);

    const halo = svgEl("g", {}, svg);
    const tracks = svgEl("g", {}, svg);
    const marks = svgEl("g", { "pointer-events": "none" }, svg);
    const hits = svgEl("g", {}, svg);
    const dots = svgEl("g", {}, svg);

    const chosen = selected ? branchById(selected.branch) : null;
    if (chosen) {
      svgEl("polyline", { points: pointsAttr(chosen), class: "halo", "stroke-width": u * 2.6 }, halo);
    }

    for (const branch of sch.branches) {
      const colour = branchColour(branch);
      svgEl("polyline", {
        points: pointsAttr(branch),
        class: "track",
        stroke: colour || TRACK_COLOUR,
        "stroke-width": colour ? u * 1.3 : u * 0.75,
      }, tracks);
    }

    // Turn letters: a left turn sits on the left of the branch, a right turn on its right.
    for (const branch of sch.branches) {
      if (branch.turn_out === "L" || branch.turn_out === "R") {
        const p = along(branch.points, branch.from_index, u * 2.6);
        const side = (branch.turn_out === "L" ? 1 : -1) * u * 2.5;
        const [x, y] = screen(p.x - p.dy * side, p.y + p.dx * side);
        badge(marks, x, y, u * 1.1, branch.turn_out, "turn", u);
      }
    }
    for (const node of sch.nodes) {
      const [x, y] = screen(node.x, node.y);
      if (node.type === "corner" && node.turn) badge(marks, x, y, u * 1.2, node.turn, "corner", u);
      if (node.type === "tee") badge(marks, x, y, u * 1.15, "T", "junction", u);
      if (node.type === "cross") badge(marks, x, y, u * 1.15, "+", "junction", u);
    }

    for (const branch of sch.branches) {
      const hit = svgEl("polyline", { points: pointsAttr(branch), class: "hit", "stroke-width": u * 3.2 }, hits);
      hit.addEventListener("click", () => onTrackClick(branch));
    }

    for (const branch of sch.branches) {
      if (!branch.labelable) continue;
      for (const spot of branch.spots) {
        let position;
        if (spot.type === "dead_end") {
          position = screen(spot.x, spot.y);
        } else {
          const p = along(branch.points, spot.point_index, Math.min(u * 2.6, branch.length * 0.4));
          position = screen(p.x, p.y);
        }
        drawSpot(dots, branch, spot, position, u);
      }
    }

    const [ex, ey] = screen(sch.entry.x, sch.entry.y);
    svgEl("circle", { cx: ex, cy: ey, r: u * 1.75, class: "entry-ring", "stroke-width": u * 0.35, "pointer-events": "none" }, dots);
    const startText = svgEl("text", {
      x: ex,
      y: ey - u * 3,
      class: "start-label",
      "font-size": u * 1.5,
      "text-anchor": "middle",
      "pointer-events": "none",
    }, dots);
    startText.textContent = "START";
  }

  function endCard(spot) {
    const names = labelsOf(spot.key);
    const isSelected = selected && selected.spot === spot.key;
    const card = el("div", { class: `end-card${isSelected ? " selected" : ""}` });
    card.append(el("div", { class: "end-head" }, [
      el("span", { class: `end-icon ${spot.type === "dead_end" ? "round" : "square"}` }),
      el("strong", { text: spot.type === "dead_end" ? "Dead end" : "Where the branch leaves the track" }),
    ]));

    const chips = el("div", { class: "chips" }, names.map((name) => el("span", { class: "chip" }, [
      el("span", { class: "swatch", style: `background:${colourOf(name)}` }),
      el("span", { text: name }),
      el("button", {
        type: "button",
        class: "chip-x",
        "aria-label": `Remove ${name}`,
        text: "×",
        onclick: () => toggleMachine(spot.key, name),
      }),
    ])));
    if (!names.length) chips.append(el("span", { class: "muted", text: "No machines yet" }));
    card.append(chips);

    const choices = project.machines.filter((name) => !names.includes(name));
    if (choices.length) {
      const select = el("select", { "aria-label": "Machine to add" }, [
        el("option", { value: "", text: "Add a machine…" }),
        ...choices.map((name) => el("option", { value: name, text: name })),
      ]);
      const add = el("button", {
        type: "button",
        class: "btn primary small",
        text: "Add",
        onclick: () => { if (select.value) toggleMachine(spot.key, select.value); },
      });
      card.append(el("div", { class: "add-row" }, [select, add]));
    }

    if (spot.type === "dead_end") {
      card.append(el("button", {
        type: "button",
        class: "link",
        text: "Make this the start point",
        onclick: () => useAsStart(spot),
      }));
    }
    return card;
  }

  function renderDetails() {
    const branch = selected ? branchById(selected.branch) : null;
    els.detailsBody.replaceChildren();
    els.detailsBody.hidden = !branch;
    els.detailsEmpty.hidden = Boolean(branch);
    els.detailsTitle.textContent = branch && !branch.labelable ? "Track section" : "Branch ends";

    if (!project) {
      els.detailsEmpty.textContent = "Load a drawing to start.";
      return;
    }
    if (!branch) {
      els.detailsEmpty.textContent = active
        ? `Click a dot on the track to add or remove ${active}.`
        : "Click a dot at the end of a branch to label it. Click a section of track to see its ends.";
      return;
    }
    if (!branch.labelable) {
      els.detailsBody.append(el("p", {
        class: "hint",
        text: "This section cannot hold labels. Labels go on the dots at the ends of a branch.",
      }));
      return;
    }
    els.detailsBody.append(el("p", { class: "hint", text: "Each end can hold several machines." }));
    for (const spot of branch.spots) els.detailsBody.append(endCard(spot));
    // A dead end with no dot here is the start point, which cannot hold machines.
    if (branch.dead_end_index !== null && !branch.spots.some((s) => s.point_index === branch.dead_end_index)) {
      els.detailsBody.append(el("div", { class: "end-card" }, [
        el("div", { class: "end-head" }, [
          el("span", { class: "end-icon round" }),
          el("strong", { text: "Start point" }),
        ]),
        el("p", { class: "muted", text: "The start point cannot hold machines." }),
      ]));
    }
  }

  // ------------------------------------------------------------ wiring

  els.drawingFile.addEventListener("change", () => {
    const file = els.drawingFile.files[0];
    els.drawingFile.value = "";
    if (!file) return;
    const form = drawingForm({});
    form.append("file", file);
    loadDrawing(form);
  });

  els.sampleDrawing.addEventListener("click", () => loadDrawing(drawingForm({ use_sample: "1" })));

  els.machineFile.addEventListener("change", () => {
    const file = els.machineFile.files[0];
    els.machineFile.value = "";
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    loadMachines(form);
  });

  els.sampleMachines.addEventListener("click", () => {
    const form = new FormData();
    form.append("use_sample", "1");
    loadMachines(form);
  });

  els.layer.addEventListener("change", () => {
    if (!project) return;
    const layer = els.layer.value.trim() || "CABLE_TRAY";
    sendChange(() => ({ layer }));
  });

  els.stopActive.addEventListener("click", stopActive);

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") stopActive();
  });

  async function start() {
    const id = new URLSearchParams(location.search).get("project");
    renderAll();
    if (!id) return;
    try {
      showProject(await api(`/api/projects/${encodeURIComponent(id)}`));
    } catch (error) {
      notify(error.message, "error");
      clearProject();
    }
  }

  start();
})();
