from pathlib import Path

import ezdxf
import pytest

import make_sample_dxf
from tray_schematic import read_tray_lines, schematic_from_lines


def tee_track():
    """A trunk from (0,0) to (30,0) with legs going north at x=10 and x=20."""
    return [((0, 0), (10, 0)), ((10, 0), (20, 0)), ((20, 0), (30, 0)),
            ((10, 0), (10, 10)), ((20, 0), (20, 10))]


def branch_ending_at(schematic, x, y):
    return next(b for b in schematic["branches"]
                if any(s["x"] == x and s["y"] == y for s in b["spots"]))


def test_straight_run_is_one_labelable_branch():
    s = schematic_from_lines([((0, 0), (5, 0)), ((5, 0), (10, 0))])
    assert s["counts"]["branches"] == 1
    branch = s["branches"][0]
    assert branch["labelable"] is True
    # The left-hand end is the start point, so only the far dead end can hold a machine.
    assert [(sp["type"], sp["x"], sp["y"]) for sp in branch["spots"]] == [("dead_end", 10, 0)]
    assert branch["dead_end_index"] == 0  # the start end is still reported as a dead end
    assert len(branch["points"]) == 3  # the straight joint stays in the branch


def test_corner_does_not_split_a_branch():
    s = schematic_from_lines([((0, 0), (10, 0)), ((10, 0), (10, 10))])
    assert s["counts"]["branches"] == 1
    assert s["counts"]["corners"] == 1
    corner = next(n for n in s["nodes"] if n["type"] == "corner")
    assert corner["turn"] == "L"  # east then north is a left turn


def test_tee_splits_track_and_only_legs_can_be_labelled():
    s = schematic_from_lines(tee_track())
    assert s["counts"]["branches"] == 5
    assert s["counts"]["labelable_branches"] == 4
    assert s["counts"]["label_spots"] == 7  # the start end at (0, 0) is not one of them
    (middle,) = [b for b in s["branches"] if not b["labelable"]]
    assert middle["spots"] == []
    assert sorted(map(tuple, middle["points"])) == [(10.0, 0.0), (20.0, 0.0)]


def test_spots_are_only_at_dead_ends_and_branch_points():
    s = schematic_from_lines(tee_track())
    leg = branch_ending_at(s, 10, 10)
    types = {(sp["x"], sp["y"]): sp["type"] for sp in leg["spots"]}
    assert types == {(10.0, 10.0): "dead_end", (10.0, 0.0): "branch_point"}


def test_turn_out_is_seen_from_the_start():
    s = schematic_from_lines(tee_track())  # start is the left-most end (0, 0)
    leg = branch_ending_at(s, 10, 10)
    assert leg["turn_out"] == "L"  # heading east at the junction, the leg goes north
    assert leg["points"][leg["from_index"]] == [10.0, 0.0]


def test_turns_flip_when_the_start_moves_to_the_far_end():
    s = schematic_from_lines(tee_track(), entry=(30, 0))  # walking west now
    assert branch_ending_at(s, 10, 10)["turn_out"] == "R"
    assert branch_ending_at(s, 20, 10)["turn_out"] == "R"


def test_branch_ids_and_junction_ends_do_not_change_when_the_start_moves():
    first = schematic_from_lines(tee_track())
    moved = schematic_from_lines(tee_track(), entry=(30, 0))
    assert [b["id"] for b in first["branches"]] == [b["id"] for b in moved["branches"]]

    def junction_ends(s):
        return {(sp["key"], sp["id"]) for b in s["branches"]
                for sp in b["spots"] if sp["type"] == "branch_point"}

    assert junction_ends(first) == junction_ends(moved)


def test_start_point_moves_between_dead_ends_and_is_never_a_label_end():
    first = schematic_from_lines(tee_track())
    moved = schematic_from_lines(tee_track(), entry=(30, 0))
    first_ends = {(sp["x"], sp["y"]) for b in first["branches"] for sp in b["spots"]}
    moved_ends = {(sp["x"], sp["y"]) for b in moved["branches"] for sp in b["spots"]}
    assert (0, 0) not in first_ends and (30, 0) in first_ends
    assert (30, 0) not in moved_ends and (0, 0) in moved_ends


def test_unconnected_piece_is_counted_and_ignored():
    pieces = tee_track() + [((100, 100), (110, 100))]
    s = schematic_from_lines(pieces)
    assert s["unconnected_pieces"] == 1
    assert s["counts"]["branches"] == 5


def test_empty_input_is_refused():
    with pytest.raises(ValueError):
        schematic_from_lines([])


def test_layer_filter_on_a_dxf_file(tmp_path):
    path = tmp_path / "two_layers.dxf"
    doc = ezdxf.new("R2013")
    doc.layers.add("CABLE_TRAY")
    doc.layers.add("WALLS")
    doc.modelspace().add_line((0, 0), (10, 0), dxfattribs={"layer": "CABLE_TRAY"})
    doc.modelspace().add_line((0, 5), (10, 5), dxfattribs={"layer": "WALLS"})
    doc.saveas(str(path))
    assert len(read_tray_lines(path, "CABLE_TRAY")) == 1
    assert len(read_tray_lines(path, "")) == 2


def test_sample_drawing_matches_the_hand_sketch(tmp_path, monkeypatch):
    out = tmp_path / "sample.dxf"
    monkeypatch.setattr(make_sample_dxf, "OUT", out)
    make_sample_dxf.main()
    s = schematic_from_lines(read_tray_lines(out))
    # 14 junctions (13 tees and 1 cross), 4 corners and 17 dead ends, as in the sketch.
    assert s["counts"] == {
        "branches": 30, "labelable_branches": 17, "label_spots": 33,
        "dead_ends": 17, "corners": 4, "tees": 13, "crosses": 1,
    }
    assert s["unconnected_pieces"] == 0
