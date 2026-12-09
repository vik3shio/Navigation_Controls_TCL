"""Make a made-up cable tray layout (no real plant data), shaped like the hand sketch.

Run from the project folder:   python make_sample_dxf.py
It writes test_data/dxf/sample_tray.dxf. Units are mm.
"""
from pathlib import Path

import ezdxf
from ezdxf import units

OUT = Path(__file__).resolve().parents[1] / "test_data" / "dxf" / "sample_tray.dxf"
SCALE = 50      # mm per sketch pixel
SKETCH_H = 740  # sketch height in pixels; used to flip y so the layout reads the same way up

# Track runs in sketch pixels (x to the right, y down). Points shared by two runs are joints.
RUNS = [
    [(55, 50), (245, 50), (245, 110)],                                 # from START, round the corner
    [(245, 110), (245, 190)],                                          # down to W101
    [(245, 110), (348, 110), (405, 110), (488, 112), (600, 112)],      # main run east, ends at P102
    [(348, 110), (345, 178)],                                          # down to W102
    [(405, 110), (405, 30)],                                           # up to P101
    [(488, 112), (488, 237), (475, 375)],                              # trunk going down
    [(475, 375), (570, 375)],                                          # east to P104
    [(475, 375), (440, 378), (318, 378), (232, 378), (110, 375)],      # lower run going west
    [(440, 378), (440, 440)],                                          # down to an unnamed machine
    [(318, 378), (318, 315)],                                          # up to RC102
    [(232, 378), (232, 425)],                                          # down to an unnamed machine
    [(110, 375), (110, 535), (110, 575)],                              # left side going down
    [(110, 535), (168, 535)],                                          # east to an unnamed machine
    [(110, 575), (190, 578), (332, 582), (467, 588), (497, 592), (555, 597), (555, 683)],  # bottom run
    [(190, 578), (190, 683)],                                          # down to an unnamed machine
    [(332, 582), (332, 552)],                                          # up to an unnamed machine
    [(467, 588), (467, 553)],                                          # up to an unnamed machine
]

CROSS_LINE = [(410, 237), (595, 237)]    # RC101 to P103, straight across the trunk
OLD_STYLE_STUB = [(497, 592), (497, 658)]  # drawn as an old-style 2D polyline
DIMENSIONS = [[(40, 725), (600, 725)], [(40, 760), (120, 760)]]  # not tray: the reader should skip these

# Tags from the sketch, placed near their machines.
TAGS = [
    ("START", 14, 40), ("P101", 408, 22), ("W101", 214, 218), ("W102", 318, 200),
    ("P102", 612, 100), ("RC101", 360, 232), ("P103", 600, 222), ("RC102", 296, 298),
    ("P104", 585, 362),
]


def at(px, py):
    """Sketch pixel (x right, y down) -> drawing point in mm (y up)."""
    return (px * SCALE, (SKETCH_H - py) * SCALE)


def main():
    doc = ezdxf.new("R2013")
    doc.units = units.MM
    doc.layers.add("CABLE_TRAY", color=3)
    doc.layers.add("TEXT", color=7)
    doc.layers.add("DIM", color=8)
    msp = doc.modelspace()

    tray = {"layer": "CABLE_TRAY"}
    for run in RUNS:
        msp.add_lwpolyline([at(x, y) for x, y in run], dxfattribs=tray)
    msp.add_line(at(*CROSS_LINE[0]), at(*CROSS_LINE[1]), dxfattribs=tray)
    msp.add_polyline2d([at(x, y) for x, y in OLD_STYLE_STUB], dxfattribs=tray)

    for run in DIMENSIONS:
        msp.add_lwpolyline([at(x, y) for x, y in run], dxfattribs={"layer": "DIM"})

    for text, px, py in TAGS:
        tag = msp.add_text(text, dxfattribs={"layer": "TEXT", "height": 320})
        tag.set_placement(at(px, py))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(OUT))
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
