"""Draws the plugin's floor-plan legend: the usual architectural symbols, each with what it is and how Deepy writes it."""
import math
import random
import sys

import cairocffi as cairo

COLS, CW, CH, TOP = 4, 420, 330, 110
c = None


def start(rows, title):
    """A new white sheet with its title; the drawing functions draw on it."""
    global c
    surface = cairo.ImageSurface(cairo.FORMAT_RGB24, COLS * CW, TOP + rows * CH)
    c = cairo.Context(surface)
    c.set_source_rgb(1, 1, 1)
    c.paint()
    c.set_source_rgb(0, 0, 0)
    c.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(30)
    c.move_to(24, 46)
    c.show_text(title)
    c.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(20)
    c.move_to(24, 84)
    c.show_text("Each box: the symbol, what it is, and how to write it in the JSON.")
    return surface


WALL = 16  # a wall's thickness in the drawing


def text(x, y, lines, size=19, bold_first=True):
    for index, line in enumerate(lines):
        c.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL,
                           cairo.FONT_WEIGHT_BOLD if index == 0 and bold_first else cairo.FONT_WEIGHT_NORMAL)
        c.set_font_size(size)
        c.move_to(x, y + index * (size + 6))
        c.show_text(line)


def wall(x0, y0, x1, y1, thick=WALL, hatch=False):
    """A wall from (x0, y0) to (x1, y1), horizontal or vertical, filled black (or hatched)."""
    if y0 == y1:
        rect = (min(x0, x1), y0 - thick / 2, abs(x1 - x0), thick)
    else:
        rect = (x0 - thick / 2, min(y0, y1), thick, abs(y1 - y0))
    c.rectangle(*rect)
    if hatch:
        c.set_line_width(2)
        c.stroke_preserve()
        c.save()
        c.clip()
        for k in range(-400, 400, 9):
            c.move_to(rect[0] + k, rect[1] + rect[3])
            c.line_to(rect[0] + k + 60, rect[1] - 60 + rect[3])
        c.set_line_width(1.5)
        c.stroke()
        c.restore()
        c.new_path()
    else:
        c.fill()


def line(points, width=2.0, dash=None):
    c.set_line_width(width)
    c.set_dash(dash or [])
    c.move_to(*points[0])
    for p in points[1:]:
        c.line_to(*p)
    c.stroke()
    c.set_dash([])


def arc(cx, cy, r, a0, a1, width=1.6):
    c.set_line_width(width)
    c.new_sub_path()
    c.arc(cx, cy, r, math.radians(a0), math.radians(a1))
    c.stroke()


def arrow(x0, y0, x1, y1, width=2.2):
    line([(x0, y0), (x1, y1)], width)
    a = math.atan2(y1 - y0, x1 - x0)
    c.move_to(x1, y1)
    c.line_to(x1 - 16 * math.cos(a - 0.4), y1 - 16 * math.sin(a - 0.4))
    c.line_to(x1 - 16 * math.cos(a + 0.4), y1 - 16 * math.sin(a + 0.4))
    c.close_path()
    c.fill()


cells = []


def cell(fn):
    cells.append(fn)
    return fn


@cell
def walls(x, y):
    wall(x + 40, y + 70, x + 380, y + 70, 22)
    wall(x + 40, y + 140, x + 380, y + 140, 22, hatch=True)
    wall(x + 40, y + 200, x + 380, y + 200, 9)
    text(x + 20, y + 245, ["WALLS", "thick/hatched: main (load-bearing)", "thin: partition. Both are walls."])


@cell
def door(x, y):
    wall(x + 30, y + 160, x + 140, y + 160)
    wall(x + 250, y + 160, x + 390, y + 160)
    line([(x + 140, y + 160), (x + 140, y + 50)], 3)
    arc(x + 140, y + 160, 110, -90, 0)
    text(x + 20, y + 245, ["DOOR", "gap + leaf + quarter arc", 'kind "door" (arc: side it opens to)'])


@cell
def double_door(x, y):
    wall(x + 20, y + 160, x + 110, y + 160)
    wall(x + 310, y + 160, x + 400, y + 160)
    line([(x + 110, y + 160), (x + 110, y + 60)], 3)
    line([(x + 310, y + 160), (x + 310, y + 60)], 3)
    arc(x + 110, y + 160, 100, -90, 0)
    arc(x + 310, y + 160, 100, 180, 270)
    text(x + 20, y + 245, ["DOUBLE DOOR", "two leaves, two arcs", 'kind "door", "style": "double"'])


@cell
def sliding(x, y):
    wall(x + 30, y + 160, x + 130, y + 160)
    wall(x + 290, y + 160, x + 390, y + 160)
    line([(x + 130, y + 155), (x + 225, y + 155)], 4)
    line([(x + 195, y + 167), (x + 290, y + 167)], 4)
    arrow(x + 160, y + 120, x + 250, y + 120, 1.6)
    text(x + 20, y + 245, ["SLIDING DOOR", "two thin overlapping panels", 'kind "door", "style": "sliding"'])


@cell
def pocket(x, y):
    wall(x + 30, y + 160, x + 230, y + 160)
    wall(x + 330, y + 160, x + 390, y + 160)
    c.set_source_rgb(1, 1, 1)
    c.rectangle(x + 130, y + 155, 100, 10)
    c.fill()
    c.set_source_rgb(0, 0, 0)
    line([(x + 130, y + 160), (x + 300, y + 160)], 2.5, [8, 6])
    text(x + 20, y + 245, ["POCKET DOOR", "leaf dashed into the wall", 'kind "door", "style": "sliding"'])


@cell
def folding(x, y):
    wall(x + 30, y + 160, x + 120, y + 160)
    wall(x + 300, y + 160, x + 390, y + 160)
    line([(x + 120, y + 160), (x + 150, y + 120), (x + 180, y + 160), (x + 210, y + 120), (x + 240, y + 160),
          (x + 270, y + 120), (x + 300, y + 160)], 2.5)
    text(x + 20, y + 245, ["FOLDING / BIFOLD DOOR", "zigzag across the gap", 'kind "door", "style": "folding"'])


@cell
def passage(x, y):
    wall(x + 30, y + 160, x + 150, y + 160)
    wall(x + 270, y + 160, x + 390, y + 160)
    line([(x + 150, y + 150), (x + 150, y + 170)], 1.5)
    line([(x + 270, y + 150), (x + 270, y + 170)], 1.5)
    text(x + 20, y + 245, ["OPENING, NO DOOR", "a gap with nothing drawn in it", 'kind "passage"'])


@cell
def window(x, y):
    wall(x + 30, y + 160, x + 140, y + 160)
    wall(x + 280, y + 160, x + 390, y + 160)
    c.rectangle(x + 140, y + 152, 140, 16)
    c.set_line_width(1.5)
    c.stroke()
    line([(x + 140, y + 160), (x + 280, y + 160)], 1.5)
    text(x + 20, y + 245, ["WINDOW", "thin double/triple lines in the wall", 'kind "window" (not a gap!)'])


@cell
def french(x, y):
    wall(x + 30, y + 160, x + 140, y + 160)
    wall(x + 280, y + 160, x + 390, y + 160)
    c.rectangle(x + 140, y + 152, 140, 16)
    c.set_line_width(1.5)
    c.stroke()
    line([(x + 140, y + 152), (x + 140, y + 50)], 2)
    arc(x + 140, y + 152, 102, -90, 0, 1.2)
    text(x + 20, y + 245, ["GLASS DOOR TO OUTSIDE", "window lines + a leaf arc", 'kind "door" (to a terrace)'])


@cell
def stairs_up(x, y):
    x0, x1, y0, y1 = x + 60, x + 360, y + 40, y + 170
    c.rectangle(x0, y0, x1 - x0, y1 - y0)
    c.set_line_width(2)
    c.stroke()
    for k in range(1, 12):
        line([(x0 + k * 25, y0), (x0 + k * 25, y1)], 1.4)
    line([(x0 + 175, y1), (x0 + 215, y0)], 2.2)  # the cut line
    arrow(x0 + 15, (y0 + y1) / 2, x1 - 20, (y0 + y1) / 2)
    text(x0 + 5, (y0 + y1) / 2 - 14, ["UP"], 18)
    text(x + 20, y + 225, ["STAIRS GOING UP", "treads; arrow from its foot to the top", '"shape": "stairs", "faces": arrow side', '"steps": treads counted'], 17)


@cell
def stairs_down(x, y):
    x0, x1, y0, y1 = x + 60, x + 360, y + 40, y + 170
    c.rectangle(x0, y0, x1 - x0, y1 - y0)
    c.set_line_width(2)
    c.stroke()
    for k in range(1, 12):
        line([(x0 + k * 25, y0), (x0 + k * 25, y1)], 1.4, [6, 4] if k > 6 else None)
    arrow(x1 - 15, (y0 + y1) / 2, x0 + 20, (y0 + y1) / 2)
    text(x1 - 60, (y0 + y1) / 2 - 14, ["DN"], 18)
    text(x + 20, y + 225, ["STAIRS GOING DOWN", "DN / DOWN / BAJA: the flight", "below, seen from above", '"shape": "stairs_down"'], 17)


@cell
def overhead(x, y):
    wall(x + 30, y + 60, x + 390, y + 60)
    line([(x + 30, y + 120), (x + 390, y + 120)], 2, [12, 8])
    line([(x + 60, y + 150), (x + 60, y + 200), (x + 360, y + 200), (x + 360, y + 150)], 2, [12, 8])
    text(x + 20, y + 245, ["DASHED LINES", "above head: upper cabinets, a beam,", "the floor above. NOT a wall."])


@cell
def bath(x, y):
    # toilet
    c.rectangle(x + 30, y + 40, 70, 24)
    c.set_line_width(2)
    c.stroke()
    c.save()
    c.translate(x + 65, y + 105)
    c.scale(28, 40)
    c.arc(0, 0, 1, 0, 2 * math.pi)
    c.restore()
    c.stroke()
    # basin
    c.rectangle(x + 130, y + 40, 90, 70)
    c.stroke()
    c.save()
    c.translate(x + 175, y + 80)
    c.scale(32, 22)
    c.arc(0, 0, 1, 0, 2 * math.pi)
    c.restore()
    c.stroke()
    # bathtub
    c.rectangle(x + 250, y + 40, 140, 70)
    c.stroke()
    c.rectangle(x + 260, y + 48, 120, 54)
    c.stroke()
    # shower
    c.rectangle(x + 250, y + 125, 80, 80)
    c.stroke()
    line([(x + 250, y + 125), (x + 330, y + 205)], 1.2)
    line([(x + 330, y + 125), (x + 250, y + 205)], 1.2)
    text(x + 20, y + 245, ["BATHROOM", "toilet, washbasin (sink), bathtub,", "shower (square with an X)"], 17)


@cell
def kitchen(x, y):
    c.rectangle(x + 30, y + 40, 360, 70)
    c.set_line_width(2)
    c.stroke()
    for k in range(2):
        c.rectangle(x + 50 + k * 60, y + 52, 50, 46)
        c.stroke()
    for (dx, dy) in ((0, 0), (40, 0), (0, 34), (40, 34)):
        c.arc(x + 230 + dx, y + 58 + dy, 13, 0, 2 * math.pi)
        c.stroke()
    c.rectangle(x + 30, y + 130, 80, 75)
    c.stroke()
    text(x + 45, y + 175, ["REF"], 18)
    c.rectangle(x + 130, y + 130, 75, 75)
    c.stroke()
    text(x + 147, y + 175, ["DW"], 18)
    text(x + 20, y + 245, ["KITCHEN", "sink (bowls), hob (4 rings): counter;", "REF/FRZ fridge; DW dishwasher"], 17)


@cell
def furniture(x, y):
    c.rectangle(x + 40, y + 40, 120, 150)
    c.set_line_width(2)
    c.stroke()
    c.rectangle(x + 55, y + 48, 40, 26)
    c.stroke()
    c.rectangle(x + 105, y + 48, 40, 26)
    c.stroke()
    line([(x + 40, y + 90), (x + 160, y + 90)], 1.5)
    c.rectangle(x + 210, y + 60, 170, 70)
    c.stroke()
    c.rectangle(x + 210, y + 60, 170, 20)
    c.stroke()
    c.rectangle(x + 210, y + 150, 170, 40)
    c.stroke()
    line([(x + 210, y + 150), (x + 380, y + 190)], 1.2)
    text(x + 20, y + 245, ["BED, SOFA, WARDROBE", "bed: pillows at its head (back);", "sofa: back cushions; wardrobe: a diagonal"], 17)


@cell
def north(x, y):
    line([(x + 120, y + 40), (x + 120, y + 190)], 1.5)
    arrow(x + 120, y + 190, x + 120, y + 45)
    text(x + 110, y + 35, ["N"], 22)
    c.set_line_width(2)
    line([(x + 200, y + 110), (x + 380, y + 110)], 1.5)
    line([(x + 200, y + 100), (x + 200, y + 120)], 1.5)
    line([(x + 380, y + 100), (x + 380, y + 120)], 1.5)
    text(x + 250, y + 98, ["3.66"], 18, False)
    text(x + 20, y + 245, ["NORTH ARROW, DIMENSION LINE", "ignore the arrow; a dimension line", "gives a size (12'-0\" = 3.66 m)"], 17)


@cell
def wall_fills(x, y):
    for row, kind in enumerate(("diag", "bricks", "double", "cross", "dots")):
        y0 = y + 30 + row * 38
        c.rectangle(x + 40, y0, 340, 22)
        c.set_line_width(2)
        c.stroke_preserve()
        c.save()
        c.clip()
        c.set_line_width(1.2)
        if kind == "diag":
            for k in range(-30, 360, 14):
                line([(x + 40 + k, y0 + 22), (x + 62 + k, y0)], 1.2)
        elif kind == "bricks":
            for k in range(0, 340, 22):
                line([(x + 40 + k, y0), (x + 40 + k, y0 + 22)], 1.2)
        elif kind == "double":
            line([(x + 40, y0 + 4), (x + 380, y0 + 4)], 1.2)
            line([(x + 40, y0 + 18), (x + 380, y0 + 18)], 1.2)
        elif kind == "cross":
            for k in range(0, 340, 22):
                line([(x + 40 + k, y0), (x + 62 + k, y0 + 22)], 1.2)
                line([(x + 40 + k, y0 + 22), (x + 62 + k, y0)], 1.2)
        else:
            for k in range(0, 340, 9):
                c.arc(x + 44 + k, y0 + 6 + (k * 7) % 11, 1.4, 0, 2 * math.pi)
                c.fill()
        c.restore()
        c.new_path()
    text(x + 20, y + 245, ["WALL FILLS", "any pattern between two lines", "(stud, brick, insulation…): a wall"], 17)


@cell
def tags(x, y):
    c.set_line_width(2)
    c.arc(x + 70, y + 80, 30, 0, 2 * math.pi)
    c.stroke()
    text(x + 50, y + 87, ["101"], 18, False)
    for k in range(6):
        a = math.radians(60 * k + 30)
        (c.move_to if k == 0 else c.line_to)(x + 162 + 30 * math.cos(a), y + 80 + 30 * math.sin(a))
    c.close_path()
    c.stroke()
    text(x + 148, y + 87, ["W2"], 18, False)
    c.rectangle(x + 250, y + 62, 80, 36)
    c.stroke()
    text(x + 268, y + 87, ["204"], 18, False)
    c.move_to(x + 70, y + 130)
    c.line_to(x + 110, y + 130)
    c.line_to(x + 90, y + 165)
    c.close_path()
    c.stroke()
    line([(x + 90, y + 165), (x + 90, y + 200)], 2)
    text(x + 84, y + 150, ["3"], 16, False)
    text(x + 20, y + 245, ["TAGS: labels, not things", "circle: door number; hexagon: window", "type; box: room number; triangle: wall"], 17)


@cell
def view_marks(x, y):
    c.set_line_width(2)
    cx, cy = x + 100, y + 110
    c.move_to(cx, cy - 55); c.line_to(cx + 55, cy); c.line_to(cx, cy + 55); c.line_to(cx - 55, cy); c.close_path()
    c.stroke()
    c.arc(cx, cy, 32, 0, 2 * math.pi)
    c.stroke()
    text(cx - 22, cy + 7, ["A-2"], 17, False)
    line([(x + 220, y + 60), (x + 220, y + 190)], 2, [14, 5, 3, 5])
    for yy in (y + 60, y + 190):
        c.move_to(x + 220, yy); c.line_to(x + 260, yy - 0); c.line_to(x + 220, yy - 18 if yy < y + 100 else yy + 18); c.close_path(); c.fill()
    text(x + 268, y + 66, ["1"], 18, False)
    c.move_to(x + 330, y + 120); c.line_to(x + 360, y + 90); c.line_to(x + 390, y + 120)
    c.curve_to(x + 370, y + 108, x + 350, y + 108, x + 330, y + 120)
    c.fill()
    text(x + 20, y + 245, ["VIEW AND SECTION MARKS", "diamond/circle, cut lines with arrows,", "pointers: drawing marks, NOT things"], 17)


@cell
def column(x, y):
    wall(x + 30, y + 110, x + 390, y + 110)
    c.rectangle(x + 120, y + 92, 36, 36)
    c.fill()
    c.arc(x + 300, y + 175, 18, 0, 2 * math.pi)
    c.fill()
    line([(x + 138, y + 30), (x + 138, y + 210)], 1, [16, 4, 3, 4])
    text(x + 20, y + 245, ["COLUMN / PILLAR", "small filled square or circle, often", 'on grid lines: "shape": "column"'], 17)


def boxed(x0, y0, w, h, label=None, size=22):
    c.set_line_width(2)
    c.rectangle(x0, y0, w, h)
    c.stroke()
    if label:
        c.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        c.set_font_size(size)
        ext = c.text_extents(label)
        c.move_to(x0 + w / 2 - ext[2] / 2 - ext[0], y0 + h / 2 + ext[3] / 2)
        c.show_text(label)


@cell
def letters(x, y):
    for k, label in enumerate(("W", "D", "C", "DW")):
        boxed(x + 30 + k * 92, y + 35, 78, 70, label)
    boxed(x + 30, y + 125, 170, 50, "CNTP")
    boxed(x + 215, y + 125, 80, 70, "REF")
    boxed(x + 310, y + 125, 80, 50, "MW", 20)
    text(x + 20, y + 228, ["LETTERS IN A BOX", "W washer, D dryer, C cabinet, DW", "dishwasher: cabinet; CNTP counter;", "REF fridge; MW microwave (on counter)"], 16)


@cell
def stoves(x, y):
    boxed(x + 30, y + 40, 150, 110)
    for (dx, dy) in ((45, 35), (105, 35), (45, 80), (105, 80)):
        c.arc(x + 30 + dx, y + 40 + dy, 16, 0, 2 * math.pi)
        c.stroke()
        c.arc(x + 30 + dx, y + 40 + dy, 6, 0, 2 * math.pi)
        c.stroke()
    for k in range(4):
        c.arc(x + 60 + k * 30, y + 165, 6, 0, 2 * math.pi)
        c.stroke()
    boxed(x + 220, y + 60, 170, 70)
    line([(x + 220, y + 60), (x + 250, y + 30), (x + 360, y + 30), (x + 390, y + 60)], 1.5, [6, 4])
    c.rectangle(x + 285, y + 40, 40, 20)
    c.set_line_width(1.5)
    c.stroke()
    text(x + 20, y + 228, ["STOVE / RANGE / HOOD", "rings (burners) in a box: a cooker or", "hob, shape counter; the hood over it,", "drawn dashed: not an item"], 16)


@cell
def tall_units(x, y):
    boxed(x + 40, y + 40, 130, 130)
    line([(x + 40, y + 40), (x + 170, y + 170)], 1.4, [6, 4])
    line([(x + 170, y + 40), (x + 40, y + 170)], 1.4, [6, 4])
    boxed(x + 220, y + 40, 150, 130)
    c.set_line_width(1.5)
    for k in range(3):
        line([(x + 220, y + 40 + (k + 1) * 32), (x + 370, y + 40 + (k + 1) * 32)], 1.2)
    text(x + 20, y + 228, ["WALL OVEN, PANTRY, TALL UNIT", "box with a dashed X: wall oven;", "shelves: pantry. A tall unit:", '"shape": "wardrobe"'], 16)


@cell
def island(x, y):
    c.set_line_width(2)
    r, x0, y0, w, h = 18, x + 30, y + 45, 190, 80
    c.new_sub_path()
    c.arc(x0 + w - r, y0 + r, r, -math.pi / 2, 0)
    c.arc(x0 + w - r, y0 + h - r, r, 0, math.pi / 2)
    c.arc(x0 + r, y0 + h - r, r, math.pi / 2, math.pi)
    c.arc(x0 + r, y0 + r, r, math.pi, 1.5 * math.pi)
    c.close_path()
    c.stroke()
    c.move_to(x + 260, y + 40); c.line_to(x + 300, y + 40); c.line_to(x + 300, y + 140); c.line_to(x + 380, y + 140)
    c.line_to(x + 380, y + 180); c.line_to(x + 260, y + 180); c.close_path()
    c.stroke()
    boxed(x + 60, y + 145, 80, 50)
    c.set_line_width(1.5)
    for k in range(3):
        a = math.radians(60 * k)
        line([(x + 100 - 14 * math.cos(a), y + 170 - 14 * math.sin(a)), (x + 100 + 14 * math.cos(a), y + 170 + 14 * math.sin(a))], 1.5)
    text(x + 20, y + 228, ["ISLAND, L-SHAPED UNITS, FRIDGE", "rounded box alone: island (counter);", "an L of units: two counters;", "snowflake in a box: fridge"], 16)


cells2 = []


def cell2(fn):
    cells2.append(fn)
    return fn


def blob(cx, cy, r, bumps=9, wobble=0.18, fill=None):
    """A tree's or a bush's crown: a circle with a scalloped edge."""
    c.new_path()
    steps = bumps * 12
    for k in range(steps + 1):
        a = 2 * math.pi * k / steps
        rr = r * (1 - wobble / 2 + wobble / 2 * math.cos(a * bumps))
        (c.move_to if k == 0 else c.line_to)(cx + rr * math.cos(a), cy + rr * math.sin(a))
    c.close_path()
    if fill:
        c.set_source_rgb(*fill)
        c.fill_preserve()
        c.set_source_rgb(0, 0, 0)
    c.set_line_width(1.8)
    c.stroke()


@cell2
def tree(x, y):
    blob(x + 120, y + 110, 80, 10)
    line([(x + 110, y + 110), (x + 130, y + 110)], 2)
    line([(x + 120, y + 100), (x + 120, y + 120)], 2)
    c.set_line_width(1.5)
    c.arc(x + 300, y + 110, 70, 0, 2 * math.pi)
    c.stroke()
    for k in range(8):
        a = math.pi * k / 4
        line([(x + 300, y + 110), (x + 300 + 70 * math.cos(a), y + 110 + 70 * math.sin(a))], 1)
    text(x + 20, y + 228, ["TREE", "big crown (scalloped or spoked circle)", 'with a dot or cross at its trunk:', '"shape": "tree", box = the crown'], 16)


@cell2
def shrubs(x, y):
    for k, r in enumerate((26, 20, 30)):
        blob(x + 60 + k * 65, y + 70, r, 7, 0.3)
    for k in range(8):
        blob(x + 50 + k * 42, y + 165, 22, 6, 0.3)
    text(x + 20, y + 228, ["SHRUBS AND HEDGE", 'small crowns: "shape": "shrub";', 'a row of them along a line:', '"shape": "hedge"'], 16)


@cell2
def pots(x, y):
    c.set_line_width(2)
    c.arc(x + 70, y + 90, 26, 0, 2 * math.pi)
    c.stroke()
    blob(x + 70, y + 90, 18, 6, 0.4)
    c.rectangle(x + 150, y + 60, 230, 60)
    c.stroke()
    for k in range(5):
        blob(x + 175 + k * 45, y + 90, 16, 6, 0.4)
    text(x + 20, y + 228, ["POTS AND PLANTERS", 'a pot or a planter with plants:', '"shape": "plant"'], 16)


@cell2
def grounds(x, y):
    w, h = 85, 120
    x0 = x + 25
    # grass
    c.rectangle(x0, y + 40, w, h); c.set_line_width(1.5); c.stroke()
    rnd = random.Random(3)
    for k in range(45):
        gx, gy = x0 + 8 + rnd.random() * (w - 16), y + 52 + rnd.random() * (h - 20)
        line([(gx, gy), (gx + 3, gy - 7)], 1)
    # tiles
    x1 = x0 + w + 8
    c.rectangle(x1, y + 40, w, h); c.stroke()
    for k in range(1, 4):
        line([(x1 + k * w / 4, y + 40), (x1 + k * w / 4, y + 40 + h)], 1)
    for k in range(1, 6):
        line([(x1, y + 40 + k * h / 6), (x1 + w, y + 40 + k * h / 6)], 1)
    # deck
    x2 = x1 + w + 8
    c.rectangle(x2, y + 40, w, h); c.stroke()
    for k in range(1, 9):
        line([(x2 + k * w / 9, y + 40), (x2 + k * w / 9, y + 40 + h)], 1)
    # gravel
    x3 = x2 + w + 8
    c.rectangle(x3, y + 40, w, h); c.stroke()
    for k in range(110):
        c.arc(x3 + 5 + rnd.random() * (w - 10), y + 45 + rnd.random() * (h - 10), 1.6, 0, 2 * math.pi)
        c.fill()
    for k, label in enumerate(("grass", "paving", "deck", "gravel")):
        text(x0 + k * (w + 8) + 6, y + 182, [label], 15, False)
    text(x + 20, y + 228, ["OUTDOOR GROUND", 'a patio, terrace or garden is a room', 'with "outdoor": true and "ground":', 'grass, paving, deck or gravel'], 16)


@cell2
def pool(x, y):
    c.set_line_width(2.5)
    c.rectangle(x + 40, y + 40, 340, 140)
    c.stroke()
    c.set_line_width(1.5)
    c.rectangle(x + 52, y + 52, 316, 116)
    c.stroke()
    for k in range(3):
        line([(x + 60 + k * 14, y + 60), (x + 60 + k * 14, y + 110)], 1.2)
    for k in range(4):
        yy = y + 90 + k * 16
        c.move_to(x + 160, yy)
        for j in range(8):
            c.rel_curve_to(8, -6, 16, -6, 24, 0)
        c.set_line_width(1)
        c.stroke()
    text(x + 20, y + 228, ["POOL / POND", "a double outline (coping), steps,", 'often wavy lines: "shape": "pool",', "box = the water"], 16)


@cell2
def fences(x, y):
    line([(x + 30, y + 60), (x + 390, y + 60)], 2)
    for k in range(10):
        xx = x + 45 + k * 36
        line([(xx - 6, y + 54), (xx + 6, y + 66)], 1.5)
        line([(xx + 6, y + 54), (xx - 6, y + 66)], 1.5)
    line([(x + 30, y + 115), (x + 390, y + 115)], 1.5)
    line([(x + 30, y + 123), (x + 390, y + 123)], 1.5)
    for k in range(18):
        line([(x + 40 + k * 20, y + 115), (x + 40 + k * 20, y + 123)], 1)
    line([(x + 30, y + 175), (x + 170, y + 175)], 2)
    line([(x + 250, y + 175), (x + 390, y + 175)], 2)
    arc(x + 170, y + 175, 80, -90, 0, 1.2)
    line([(x + 170, y + 175), (x + 170, y + 95)], 2)
    text(x + 20, y + 228, ["FENCE, RAILING, GATE", 'line with crosses or posts: "fence";', 'thin double line at a terrace edge:', 'its low wall; a gate: kind "door"'], 16)


@cell2
def voids(x, y):
    c.set_line_width(2)
    c.rectangle(x + 30, y + 35, 170, 150)
    c.stroke()
    line([(x + 30, y + 35), (x + 200, y + 185)], 1.4, [8, 5])
    line([(x + 200, y + 35), (x + 30, y + 185)], 1.4, [8, 5])
    text(x + 52, y + 105, ["OPEN TO"], 15, False)
    text(x + 64, y + 125, ["BELOW"], 15, False)
    c.rectangle(x + 240, y + 55, 140, 90)
    c.set_line_width(1.5)
    c.stroke()
    c.rectangle(x + 252, y + 67, 116, 66)
    c.stroke()
    line([(x + 252, y + 67), (x + 368, y + 133)], 1)
    text(x + 255, y + 170, ["SKYLIGHT"], 15, False)
    text(x + 20, y + 228, ["VOID, LIGHT WELL, SKYLIGHT", 'open to below / double height /', 'light well above ground: a room with', '"void": true; a skylight: not an item'], 16)


@cell2
def lift(x, y):
    c.set_line_width(2.2)
    c.rectangle(x + 40, y + 40, 130, 130)
    c.stroke()
    line([(x + 40, y + 40), (x + 170, y + 170)], 1.5)
    line([(x + 170, y + 40), (x + 40, y + 170)], 1.5)
    text(x + 80, y + 195, ["LIFT"], 15, False)
    c.rectangle(x + 230, y + 60, 60, 60)
    c.stroke()
    line([(x + 230, y + 60), (x + 290, y + 120)], 1.2)
    line([(x + 290, y + 60), (x + 230, y + 120)], 1.2)
    text(x + 228, y + 145, ["SHAFT"], 15, False)
    c.rectangle(x + 320, y + 60, 50, 50)
    c.fill()
    text(x + 20, y + 228, ["LIFT AND SHAFTS (FLATS)", 'box with an X + LIFT/ASC: a room', '"Lift"; small crossed box (duct, chimney', 'flue): "shape": "column"'], 16)


@cell2
def car(x, y):
    c.set_line_width(2)
    x0, y0, w, h = x + 60, y + 40, 110, 160
    r = 22
    c.new_sub_path()
    c.arc(x0 + w - r, y0 + r, r, -math.pi / 2, 0)
    c.arc(x0 + w - r, y0 + h - r, r, 0, math.pi / 2)
    c.arc(x0 + r, y0 + h - r, r, math.pi / 2, math.pi)
    c.arc(x0 + r, y0 + r, r, math.pi, 1.5 * math.pi)
    c.close_path()
    c.stroke()
    c.rectangle(x0 + 15, y0 + 40, w - 30, 30)
    c.stroke()
    c.rectangle(x0 + 15, y0 + 110, w - 30, 22)
    c.stroke()
    line([(x + 230, y + 60), (x + 390, y + 60)], 1.5, [10, 6])
    line([(x + 230, y + 190), (x + 390, y + 190)], 1.5, [10, 6])
    text(x + 255, y + 130, ["DRIVE"], 18, False)
    text(x + 20, y + 228, ["CAR, GARAGE, DRIVEWAY", 'a car seen from above: "shape": "car"', '(front = its bonnet); a driveway: an', 'outdoor room, ground "paving"'], 16)


@cell2
def pergola(x, y):
    c.set_line_width(1.5)
    c.rectangle(x + 40, y + 40, 340, 150)
    c.stroke()
    for k in range(9):
        line([(x + 40 + k * 42, y + 32), (x + 40 + k * 42, y + 198)], 1.2, [10, 5])
    for (px, py) in ((x + 40, y + 40), (x + 380, y + 40), (x + 40, y + 190), (x + 380, y + 190)):
        c.rectangle(px - 7, py - 7, 14, 14)
        c.fill()
    text(x + 20, y + 228, ["PERGOLA, PORCH ROOF, AWNING", 'dashed beams overhead: not items;', 'the posts (filled squares): "column";', "the floor below: an outdoor room"], 16)


@cell2
def ramps(x, y):
    c.set_line_width(2)
    c.rectangle(x + 40, y + 50, 160, 110)
    c.stroke()
    arrow(x + 60, y + 105, x + 185, y + 105)
    text(x + 70, y + 90, ["RAMP 1:12"], 14, False)
    c.rectangle(x + 240, y + 50, 140, 110)
    c.stroke()
    for k in range(1, 5):
        line([(x + 240 + k * 28, y + 50), (x + 240 + k * 28, y + 160)], 1.4)
    arrow(x + 250, y + 180, x + 370, y + 180, 1.5)
    text(x + 20, y + 228, ["RAMP, OUTDOOR STEPS", 'a ramp: part of the ground (no item);', 'a few steps outside: "stairs" with', 'its "steps"'], 16)


@cell2
def boundary(x, y):
    line([(x + 30, y + 60), (x + 390, y + 60)], 2, [26, 6, 4, 6])
    text(x + 340, y + 50, ["PL"], 15, False)
    line([(x + 30, y + 130), (x + 390, y + 130)], 7)
    line([(x + 30, y + 185), (x + 390, y + 185)], 1.4, [3, 4])
    text(x + 20, y + 228, ["PLOT LINES", "dash-dot (PL): the plot's limit, not", 'a wall; a thick line round the plot:', '"fence"; dotted: an old/hidden line'], 16)


@cell2
def levels(x, y):
    c.set_line_width(1.6)
    for k, (label, yy) in enumerate((("+0.45", y + 60), ("±0.00", y + 120), ("-0.60", y + 180))):
        c.move_to(x + 40, yy); c.line_to(x + 60, yy); c.line_to(x + 50, yy - 14); c.close_path(); c.stroke()
        line([(x + 50, yy), (x + 110, yy)], 1.4)
        text(x + 70, yy - 6, [label], 17, False)
    c.rectangle(x + 190, y + 50, 190, 140); c.stroke()
    for k in range(3):
        line([(x + 300 + k * 18, y + 50), (x + 300 + k * 18, y + 190)], 1.2)
    arrow(x + 290, y + 120, x + 360, y + 120, 1.3)
    text(x + 200, y + 80, ["N.P.T. +0,30"], 15, False)
    text(x + 20, y + 228, ["LEVELS", 'a mark with +0.45 / -0.60 / N.P.T.:', 'the room\'s "floor_level" (metres above', 'the storey); steps into it say so too'], 16)


@cell2
def dimensions(x, y):
    line([(x + 40, y + 70), (x + 380, y + 70)], 1.4)
    for xx in (x + 40, x + 210, x + 380):
        line([(xx - 7, y + 77), (xx + 7, y + 63)], 2)
        line([(xx, y + 60), (xx, y + 82)], 1)
    text(x + 100, y + 62, ["3.40"], 16, False)
    text(x + 275, y + 62, ["425"], 16, False)
    c.rectangle(x + 60, y + 105, 300, 90); c.set_line_width(1.5); c.stroke()
    text(x + 140, y + 140, ["DORMITORIO 2"], 16, False)
    text(x + 155, y + 165, ["S: 11,85 m²"], 16, False)
    text(x + 20, y + 228, ["DIMENSIONS AND AREAS (COTAS)", 'a dimension line: "dimensions" with', 'its metres (425 cm = 4.25); a room\'s', 'area in m2: "area"'], 16)


@cell2
def attic(x, y):
    c.set_line_width(2.2)
    c.rectangle(x + 40, y + 40, 340, 150); c.stroke()
    line([(x + 40, y + 115), (x + 380, y + 115)], 1.8, [16, 5, 3, 5])
    text(x + 300, y + 108, ["RIDGE"], 13, False)
    line([(x + 40, y + 68), (x + 380, y + 68)], 1.3, [6, 5])
    line([(x + 40, y + 162), (x + 380, y + 162)], 1.3, [6, 5])
    text(x + 60, y + 90, ["h = 1.50"], 13, False)
    text(x + 20, y + 228, ["ATTIC, SLOPED CEILING", 'a ridge line (dash-dot) and dashed', 'headroom lines: the room\'s "roof":', '"gable" ("ridge": x or z), or "shed"'], 16)


@cell2
def scalebar(x, y):
    for k in range(5):
        c.rectangle(x + 40 + k * 64, y + 90, 64, 16)
        if k % 2 == 0:
            c.fill()
        else:
            c.set_line_width(1.5); c.stroke()
    for k, label in enumerate(("0", "1", "2", "3", "4", "5 m")):
        text(x + 36 + k * 64, y + 80, [label], 15, False)
    text(x + 140, y + 150, ["E 1:100"], 18, False)
    text(x + 20, y + 228, ["SCALE BAR", 'a bar marked in metres: "scale_bar"', 'with its length; "E 1:100" alone', 'gives no size on a picture'], 16)


def render(cells, title, path):
    rows = (len(cells) + COLS - 1) // COLS
    surface = start(rows, title)
    for index, fn in enumerate(cells):
        x, y = (index % COLS) * CW, TOP + (index // COLS) * CH
        c.set_source_rgb(0.55, 0.55, 0.55)
        c.set_line_width(1)
        c.rectangle(x + 6, y + 6, CW - 12, CH - 12)
        c.stroke()
        c.set_source_rgb(0, 0, 0)
        fn(x, y)
    surface.write_to_png(path)


render(cells, "LEGEND OF FLOOR-PLAN SYMBOLS (not a home: a key to read plans)", sys.argv[1])
if len(sys.argv) > 2:
    render(cells2, "LEGEND 2: OUTSIDE, GARDENS, FLATS (a key, not a home)", sys.argv[2])
