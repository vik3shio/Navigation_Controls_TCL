"""Read cable tray lines from a DXF and build a simple schematic.

How it works
  1. read_tray_lines()       pulls straight pieces from the tray layer.
  2. _build_graph()          joins pieces that meet, and splits a line wherever another
                             line touches it, so every meeting point becomes a joint.
  3. schematic_from_lines()  counts how many pieces meet at each joint (dead end, corner,
                             T-junction, cross), works out the turn at each corner and
                             branch as seen when walking away from the start point, and
                             groups the track into branches.

A branch runs between two joints where the track ends or splits. Corners do not split
a branch. A branch with a dead end at one side is a "leg". Labels can only go on the
ends of a leg: the dead end, and the junction where the leg leaves the track.
The start point cannot hold machines. Nothing can be labelled along a branch.

The joint types and branches do not depend on the start point, so label keys and branch
ids stay the same when the start moves. Only the turn letters change.
"""
from __future__ import annotations

import math
from collections import deque

import ezdxf

JOIN_TOL = 1.0       # points closer than this (in drawing units) are the same joint
STRAIGHT_DEG = 10.0  # bends smaller than this count as straight


# ----------------------------------------------------------------- reading DXF

def read_tray_lines(dxf_path, layer_filter="CABLE_TRAY"):
    """Return the tray pieces as ((x1, y1), (x2, y2)) tuples.

    The filter matches part of the layer name, ignoring case.
    An empty filter reads every layer.
    """
    doc = ezdxf.readfile(str(dxf_path))
    wanted = (layer_filter or "").strip().upper()
    pieces = []
    for entity in doc.modelspace():
        if wanted and wanted not in entity.dxf.layer.upper():
            continue
        kind = entity.dxftype()
        if kind == "LINE":
            start, end = entity.dxf.start, entity.dxf.end
            pieces.append(((float(start.x), float(start.y)), (float(end.x), float(end.y))))
        elif kind == "LWPOLYLINE":
            pts = [(float(p[0]), float(p[1])) for p in entity.get_points()]
            pieces.extend(_consecutive(pts, entity.closed))
        elif kind == "POLYLINE":
            pts = [(float(p.x), float(p.y)) for p in entity.points()]
            pieces.extend(_consecutive(pts, entity.is_closed))
    return pieces


def _consecutive(pts, closed):
    pairs = list(zip(pts, pts[1:]))
    if closed and len(pts) > 2:
        pairs.append((pts[-1], pts[0]))
    return pairs


# ------------------------------------------------------------- geometry helpers

def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def _dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _unit(v):
    length = math.hypot(v[0], v[1])
    return (v[0] / length, v[1] / length) if length else (0.0, 0.0)


def _edge(a, b):
    return (a, b) if a < b else (b, a)


def _dist_to_segment(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        return _dist(p, a)
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length_sq))
    return math.hypot(a[0] + t * dx - p[0], a[1] + t * dy - p[1])


def _crossing(s1, s2, tol):
    """Where two pieces cross each other in the middle of both, or None."""
    (x1, y1), (x2, y2) = s1
    (x3, y3), (x4, y4) = s2
    denom = (x2 - x1) * (y4 - y3) - (y2 - y1) * (x4 - x3)
    if abs(denom) < 1e-12:
        return None  # parallel
    t = ((x3 - x1) * (y4 - y3) - (y3 - y1) * (x4 - x3)) / denom
    u = ((x3 - x1) * (y2 - y1) - (y3 - y1) * (x2 - x1)) / denom
    if not (0 <= t <= 1 and 0 <= u <= 1):
        return None
    p = (x1 + t * (x2 - x1), y1 + t * (y2 - y1))
    if any(_dist(p, q) <= tol for q in (s1[0], s1[1], s2[0], s2[1])):
        return None  # touching at an end is a joint, not a crossing
    return p


def _fmt(value):
    return f"{round(value, 1) + 0.0:.1f}"  # + 0.0 turns -0.0 into 0.0


def _point_key(p):
    return f"{_fmt(p[0])},{_fmt(p[1])}"


def _branch_key(p, q):
    """A key made from the two ends of a branch. It does not change when the start moves."""
    return "|".join(sorted([_point_key(p), _point_key(q)]))


# ------------------------------------------------------------------ the graph

def _split_pieces(pieces, tol):
    """Cut each piece wherever another piece touches or crosses it."""
    ends = [p for piece in pieces for p in piece]
    cuts = [[] for _ in pieces]
    for i, (a, b) in enumerate(pieces):
        for p in ends:
            if _dist(p, a) > tol and _dist(p, b) > tol and _dist_to_segment(p, a, b) <= tol:
                cuts[i].append(p)
    for i in range(len(pieces)):
        for j in range(i + 1, len(pieces)):
            p = _crossing(pieces[i], pieces[j], tol)
            if p is not None:
                cuts[i].append(p)
                cuts[j].append(p)
    result = []
    for (a, b), extra in zip(pieces, cuts):
        along = sorted([a, *extra, b], key=lambda p: _dist(a, p))
        result.extend((p, q) for p, q in zip(along, along[1:]) if _dist(p, q) > tol)
    return result


class _Joints:
    """Gives each distinct point one number. Points within tol count as the same point."""

    def __init__(self, tol):
        self.tol = tol
        self.points = []
        self._cells = {}

    def number_for(self, p):
        cx, cy = math.floor(p[0] / self.tol), math.floor(p[1] / self.tol)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for i in self._cells.get((cx + dx, cy + dy), ()):
                    if _dist(p, self.points[i]) <= self.tol:
                        return i
        self.points.append(p)
        self._cells.setdefault((cx, cy), []).append(len(self.points) - 1)
        return len(self.points) - 1


def _build_graph(pieces, tol):
    joints = _Joints(tol)
    edges = set()
    for a, b in _split_pieces(pieces, tol):
        i, j = joints.number_for(a), joints.number_for(b)
        if i != j:
            edges.add(_edge(i, j))
    points = joints.points
    adj = {i: set() for i in range(len(points))}
    for i, j in edges:
        adj[i].add(j)
        adj[j].add(i)
    return points, adj


def _components(adj):
    seen, groups = set(), []
    for start in adj:
        if start in seen:
            continue
        seen.add(start)
        group, queue = [], deque([start])
        while queue:
            n = queue.popleft()
            group.append(n)
            for m in adj[n]:
                if m not in seen:
                    seen.add(m)
                    queue.append(m)
        groups.append(group)
    return groups


# ---------------------------------------------------------- the schematic

def _turn_letter(d_in, d_out, straight_deg):
    """Turn from direction d_in to d_out, seen from above (y up). Left = counter-clockwise."""
    cross = d_in[0] * d_out[1] - d_in[1] * d_out[0]
    dot = d_in[0] * d_out[0] + d_in[1] * d_out[1]
    angle = math.degrees(math.atan2(cross, dot))
    if abs(angle) < straight_deg:
        return "S"
    return "L" if angle > 0 else "R"


def _choose_start(points, adj, nodes, entry):
    if entry is not None:
        return min(nodes, key=lambda n: _dist(points[n], entry))
    ends = [n for n in nodes if len(adj[n]) == 1] or nodes
    return min(ends, key=lambda n: points[n])


def schematic_from_lines(pieces, entry=None, tol=JOIN_TOL, straight_deg=STRAIGHT_DEG):
    """Build the schematic.

    entry: optional (x, y) of the start point. Turns are measured as you walk away
           from it. If None, the left-most track end is used.
    """
    if not pieces:
        raise ValueError("No tray lines found. Check the layer name.")

    points, adj = _build_graph(pieces, tol)
    groups = _components(adj)
    main = sorted(max(groups, key=len))
    start = _choose_start(points, adj, main, entry)

    # Walk outward from the start, recording each joint's parent and how it was reached.
    parent = {start: None}
    level = {start: 0}
    arrive = {}  # joint -> direction of travel into it
    order = [start]
    queue = deque([start])
    while queue:
        n = queue.popleft()
        for m in sorted(adj[n]):
            if m not in parent:
                parent[m] = n
                level[m] = level[n] + 1
                arrive[m] = _unit(_sub(points[m], points[n]))
                order.append(m)
                queue.append(m)

    def turn_when_leaving(n, m):
        """The turn to make at joint n to head for its neighbour m. None at the start."""
        if n not in arrive:
            return None
        return _turn_letter(arrive[n], _unit(_sub(points[m], points[n])), straight_deg)

    # Classify each joint by geometry only, so the result does not depend on the start.
    kind = {}
    for n in main:
        degree = len(adj[n])
        if degree == 1:
            kind[n] = "end"
        elif degree == 2:
            a, c = sorted(adj[n])
            bend = _turn_letter(_unit(_sub(points[n], points[a])),
                                _unit(_sub(points[c], points[n])), straight_deg)
            kind[n] = "pass" if bend == "S" else "corner"
        elif degree == 3:
            kind[n] = "tee"
        else:
            kind[n] = "cross"

    corner_turn = {}
    for n in order:
        if kind[n] == "corner":
            child = next((m for m in adj[n] if parent.get(m) == n), None)
            corner_turn[n] = turn_when_leaving(n, child) if child is not None else None

    def is_boundary(n):
        return len(adj[n]) != 2  # dead ends, T-junctions and crosses end a branch

    # Group the track into branches: from one boundary joint to the next.
    used, runs = set(), []
    for a in main:
        if not is_boundary(a):
            continue
        for m in sorted(adj[a]):
            if _edge(a, m) in used:
                continue
            used.add(_edge(a, m))
            path, prev, cur = [a, m], a, m
            while not is_boundary(cur):
                nxt = next(x for x in adj[cur] if x != prev)
                used.add(_edge(cur, nxt))
                path.append(nxt)
                prev, cur = cur, nxt
            runs.append(path)

    records = []
    for path in runs:
        a, b = path[0], path[-1]
        is_leg = len(adj[a]) == 1 or len(adj[b]) == 1
        key = _branch_key(points[a], points[b])

        # Which end the track leaves from (the end closer to the start), if the walk enters here.
        if parent.get(path[1]) == a:
            from_index = 0
        elif parent.get(path[-2]) == b:
            from_index = len(path) - 1
        else:
            from_index = None
        turn_out = None
        if from_index == 0:
            turn_out = turn_when_leaving(a, path[1])
        elif from_index is not None:
            turn_out = turn_when_leaving(b, path[-2])

        # A leg has ends to label: its dead end and the junction where it leaves the track.
        # The start point cannot hold machines, so it is left out.
        spots = []
        if is_leg:
            for index, n in ((0, a), (len(path) - 1, b)):
                if n == start:
                    continue
                spots.append({
                    "id": None,
                    "key": f"{key}>{_point_key(points[n])}",
                    "type": "dead_end" if len(adj[n]) == 1 else "branch_point",
                    "x": points[n][0],
                    "y": points[n][1],
                    "point_index": index,
                })
        labelable = bool(spots)
        # Which end is the dead end, whether or not it is the start point (None if no dead end).
        if len(adj[a]) == 1:
            dead_end_index = 0
        elif len(adj[b]) == 1:
            dead_end_index = len(path) - 1
        else:
            dead_end_index = None

        length = sum(_dist(points[path[i]], points[path[i + 1]]) for i in range(len(path) - 1))
        sort_key = (min(points[a], points[b]), max(points[a], points[b]))
        records.append((sort_key, {
            "key": key,
            "labelable": labelable,
            "length": round(length, 1),
            "points": [[points[n][0], points[n][1]] for n in path],
            "from_index": from_index,
            "turn_out": turn_out,
            "dead_end_index": dead_end_index,
            "spots": spots,
        }))

    # Ids are numbered by position, so they stay the same when the start point moves.
    records.sort(key=lambda item: item[0])
    branches = []
    for i, (_, record) in enumerate(records, start=1):
        record["id"] = f"B{i}"
        for spot in record["spots"]:
            # Named by which end of the branch it is, so the id survives a change of start point.
            spot["id"] = f"B{i}.{1 if spot['point_index'] == 0 else 2}"
        branches.append(record)

    nodes = []
    for n in order:
        if kind[n] == "pass":
            continue
        nodes.append({
            "x": points[n][0],
            "y": points[n][1],
            "type": kind[n],
            "entry": n == start,
            "turn": corner_turn.get(n) if kind[n] == "corner" else None,
        })

    def count(*wanted):
        return sum(1 for n in main if kind[n] in wanted)

    xs = [points[n][0] for n in main]
    ys = [points[n][1] for n in main]
    return {
        "entry": {"x": points[start][0], "y": points[start][1]},
        "nodes": nodes,
        "branches": branches,
        "counts": {
            "branches": len(branches),
            "labelable_branches": sum(1 for b in branches if b["labelable"]),
            "label_spots": sum(len(b["spots"]) for b in branches),
            "dead_ends": count("end"),
            "corners": count("corner"),
            "tees": count("tee"),
            "crosses": count("cross"),
        },
        "bounds": {"minx": min(xs), "miny": min(ys), "maxx": max(xs), "maxy": max(ys)},
        "unconnected_pieces": len(groups) - 1,
    }
