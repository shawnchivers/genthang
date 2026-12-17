#!/usr/bin/env python3
"""L3-S7 screw-fastened biomechanical enclosure; dimensions in millimetres."""
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import tempfile
import zipfile

from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib

HERE = Path(__file__).resolve().parent
BOARD, ROOT = HERE.parent, HERE.parent.parent
NAME = 'L3-S7-biomech'
EPS = 0.00001


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f'Cannot load CAD helper: {path}')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


shared = load_module('s7_case_geometry', ROOT / 'dual-db9-compact-mechanical/build.py')
cradle = load_module('s7_case_electronics', BOARD / 'assembly-tools/build_cradle.py')
original = load_module('original_biomech_geometry', ROOT / 'dual-db9-biomech-case/build_case.py')
cq = shared.cq
box, cyl, compound = shared.box, shared.cyl, shared.compound
rounded_box, rounded_wire, prism = shared.rounded_box, shared.rounded_wire, shared.prism

OUT = (-8.0, 76.0, -2.6, 65.0)
WALL, FLOOR, ROOF = 2.4, 2.4, 2.0
HEIGHT, CEILING, BEVEL = 34.0, 32.0, 4.0
BASE_TOP, COVER_BOTTOM = 10.0, 10.3
PCB_BOTTOM, PCB_TOP = 6.4, 8.0
POST_D, BOARD_PILOT_D, BOARD_PILOT_BOTTOM = 5.0, 2.1, 1.2
BOARD_SCREW_L, BOARD_HEAD_D, BOARD_HEAD_H = 6.0, 4.8, 1.8
CASE_HOLES = ((-4.3, 6.0), (72.3, 6.0), (-4.3, 56.0), (72.3, 56.0))
CASE_POST_D, CASE_CLEAR_D, CASE_PILOT_D = 7.0, 3.4, 2.5
CASE_SCREW_L, CASE_HEAD_D, CASE_HEAD_H = 16.0, 6.0, 2.4
CASE_HEAD_RECESS_D, CASE_HEAD_SEAT, CASE_PILOT_TOP = 6.4, 2.6, 20.6
NANO_X = (6.98, 61.02)
NANO_CY = 60 - sum(y for _, y in cradle.SOCKETS.values()) / 2
NANO_BOTTOM, NANO_TOP = PCB_TOP + 11.04, PCB_TOP + 12.64
USB_Z, HDMI_Z = NANO_TOP + 1.65, NANO_TOP + 3.15
DB9_Z = PCB_TOP + 6.275
DB9_POST_PITCH, DB9_POST_POSITION_TOL = 24.99, 0.15
DB9_POST_MAX_AF, DB9_POST_MAX_PROJECTION = 4.85, 4.9
DB9_POST_CLEARANCE, DB9_POST_OPENING = 0.15, 6.3
PORT_BACK, PLUG_FACE, MAW_FRONT = -1.35, -1.4, -4.0
BOOT_W, BOOT_H = 32.0, 16.0
VENT_Y = tuple(6.5 + 6.2 * i for i in range(9))
INTAKE_Y = (14.0, 20.0, 26.0, 32.0, 38.0, 44.0, 48.0)
COUPON_BOUNDS = (-8.0, 0.0, 0.0, 12.0)
REVISION = 'S7-BIO-7-DB9-SHIELD-CLEARANCE'
FOOT_CENTRES = ((-2.6, 6.0), (70.6, 6.0), (-2.6, 56.0), (70.6, 56.0))
FOOT_D, FOOT_H = 10.0, 2.0
DB9_SHELL_W, DB9_SHELL_H = 16.92, 8.36
DB9_SHELL_BOTTOM_W = DB9_SHELL_W - 2 * DB9_SHELL_H * math.tan(math.radians(10))
SHIELD_WIDTH_EXTRA, SHIELD_HEIGHT_EXTRA = 2.08, 1.04
# Front PCB holes are 15.5 mm behind the DB9 edge; solder tails start at y = 7.53.
EDGE_RIB = (1.0, 67.0, OUT[2] + WALL - 0.1, 6.5)


def edge_rib():
    x0, x1, y0, y1 = EDGE_RIB
    return box(x0, x1, y0, y1, FLOOR - 0.1, PCB_BOTTOM)
SHIELD_LIFT_SAMPLES = (0, 0.25, 0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5)
FRONT_SPLIT, FRONT_STEP_Y = DB9_Z, 0.0
SEAM_GAP = COVER_BOTTOM - BASE_TOP
LIP_TOP, LIP_CHAMFER, LIP_CLEARANCE = 12.3, 0.3, 0.3
LIP_RAILS = (
    ((-6.0, -4.8, 12.0, 49.0), (-6.0, -5.6, 12.0, 49.0)),
    ((72.8, 74.0, 12.0, 49.0), (73.6, 74.0, 12.0, 49.0)),
    ((0.0, 24.0, 61.8, 63.0), (0.0, 24.0, 62.6, 63.0)),
    ((44.0, 68.0, 61.8, 63.0), (44.0, 68.0, 62.6, 63.0)),
)


def rail_wire(bounds, z):
    x0, x1, y0, y1 = bounds
    return polygon([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)])


def locating_lips():
    rails = []
    for bounds, root in LIP_RAILS:
        x0, x1, y0, y1 = bounds
        tip = (x0 + LIP_CHAMFER, x1 - LIP_CHAMFER,
               y0 + LIP_CHAMFER, y1 - LIP_CHAMFER)
        rails.append(cq.Solid.makeLoft([
            rail_wire(root, BASE_TOP - 1.0), rail_wire(bounds, BASE_TOP),
            rail_wire(bounds, LIP_TOP - LIP_CHAMFER),
            rail_wire(tip, LIP_TOP)], True))
    return rails


def locating_recesses():
    return [box(x0 - LIP_CLEARANCE, x1 + LIP_CLEARANCE,
                y0 - LIP_CLEARANCE, y1 + LIP_CLEARANCE,
                COVER_BOTTOM - 0.1, LIP_TOP + LIP_CLEARANCE)
            for (x0, x1, y0, y1), _ in LIP_RAILS]


def rear_branding():
    plane = cq.Plane(origin=(34, OUT[3] - 0.1, 0),
                     xDir=(-1, 0, 0), normal=(0, 1, 0))
    return compound(
        cq.Workplane(plane).center(0, z).text(
            label, size, 0.5, font='DejaVu Sans', kind='bold',
            halign='center', valign='center', combine=False).val()
        for label, size, z in (('Gen Thang', 5.0, 25.5), ('Charlotte, NC', 3.0, 20.0)))


def db9_shield(cx, y0, y1, width_extra=0.0, height_extra=0.0, radius=1.0):
    wire = original.dshape(DB9_SHELL_W + width_extra,
                           DB9_SHELL_BOTTOM_W + width_extra,
                           DB9_SHELL_H + height_extra, radius)
    return prism(original.place(wire, (cx, y0, DB9_Z), (0, -1, 0)),
                 (0, y1 - y0, 0))


def polygon(points):
    return cq.Wire.makePolygon([cq.Vector(*point) for point in points], close=True)


def side_prism(x0, x1, yz):
    return prism(polygon([(x0, y, z) for y, z in yz]), (x1 - x0, 0, 0))


def front_prism(cx, cz, y0, y1, profile):
    return prism(polygon([(cx + x, y0, cz + z) for x, z in profile]), (0, y1 - y0, 0))


def octagon(width, height, bevel):
    w, h, c = width / 2, height / 2, bevel
    return [(-w + c, -h), (w - c, -h), (w, -h + c), (w, h - c),
            (w - c, h), (-w + c, h), (-w, h - c), (-w, -h + c)]


def upright(shape):
    return shape.rotate((0, 0, 0), (1, 0, 0), 180).translate(
        (0, 60, cradle.PCB_Z + PCB_TOP))


def db9_mounting_posts(clearance=0.0):
    # Ckmtw-DMR-0002: bound hex corners in any orientation, size and pitch tolerance.
    radius = DB9_POST_MAX_AF / math.sqrt(3) + DB9_POST_POSITION_TOL + clearance
    return {
        f'{ref}_mounting_post_{label}': cq.Solid.makeCylinder(
            radius, DB9_POST_MAX_PROJECTION,
            cq.Vector(cx + side * DB9_POST_PITCH / 2, 0, DB9_Z), cq.Vector(0, -1, 0))
        for ref, (cx, _) in cradle.DB9.items()
        for side, label in ((-1, 'left'), (1, 'right'))}


def electronics():
    parts = {ref: upright(shape) for ref, shape in cradle.nominal_parts().items()}
    for ref, (cx, _) in cradle.DB9.items():
        body = parts[ref].intersect(box(-20, 90, 0, 20, 0, HEIGHT))
        parts[ref] = body.fuse(db9_shield(cx, -6.0, 0))
    parts.update(db9_mounting_posts())
    parts['solder_tails'] = upright(cradle.nominal_leads())
    parts['male_headers'] = compound(
        box(x - 1.47, x + 49.73, 60 - y - 1.25, 60 - y + 1.25,
            PCB_TOP + 8.5, NANO_BOTTOM) for x, y in cradle.SOCKETS.values())
    parts['nano'] = box(*NANO_X, NANO_CY - 11.275, NANO_CY + 11.275,
                        NANO_BOTTOM, NANO_TOP)
    parts['nano_top_keepout'] = box(15, 53, NANO_CY - 8, NANO_CY + 8,
                                    NANO_TOP, NANO_TOP + 2.0)
    parts['nano_bottom_keepout'] = box(13, 55, NANO_CY - 8, NANO_CY + 8,
                                       NANO_BOTTOM - 2, NANO_BOTTOM)
    parts['USB-C'] = box(NANO_X[0] - 0.8, NANO_X[0] + 6.6,
                         NANO_CY - 4.5, NANO_CY + 4.5, NANO_TOP, NANO_TOP + 3.3)
    parts['HDMI'] = box(NANO_X[1] - 10.9, NANO_X[1] + 0.6,
                        NANO_CY - 7.5, NANO_CY + 7.5, NANO_TOP, NANO_TOP + 6.3)
    return parts


def plugs():
    result = {
        ref: box(x - BOOT_W / 2, x + BOOT_W / 2, -40, PLUG_FACE,
                 DB9_Z - BOOT_H / 2, DB9_Z + BOOT_H / 2)
        for ref, (x, _) in cradle.DB9.items()}
    result['USB-C'] = box(-35, NANO_X[0] - 0.8, NANO_CY - 6.5, NANO_CY + 6.5,
                          USB_Z - 3.75, USB_Z + 3.75)
    result['HDMI'] = box(NANO_X[1] + 0.6, 110, NANO_CY - 10.5, NANO_CY + 10.5,
                         HDMI_Z - 5.75, HDMI_Z + 5.75)
    jx, jy = cradle.POSITIONS['J3']
    result['audio'] = cq.Solid.makeCylinder(
        5, 35, cq.Vector(jx, 60 - jy + 6.6 + 0.05, PCB_TOP + 2.5), cq.Vector(0, 1, 0))
    return result


def mouth_ring(cx):
    # The 1.4 mm front projection tapers on both halves' printing undersides.
    wires = [polygon([(cx + x, y, DB9_Z + z) for x, z in octagon(w, h, c)])
             for y, w, h, c in ((OUT[2], 38.4, 28.0, 6.0),
                                (MAW_FRONT, 35.6, 25.2, 4.6))]
    return cq.Solid.makeLoft(wires, True)


def port_cuts():
    cuts = []
    for cx, _ in cradle.DB9.values():
        # Clear the shield's full bounding envelope, not an assumed taper.
        cuts.append(box(cx - (DB9_SHELL_W + SHIELD_WIDTH_EXTRA) / 2,
                        cx + (DB9_SHELL_W + SHIELD_WIDTH_EXTRA) / 2,
                        -10, 0.1,
                        DB9_Z - (DB9_SHELL_H + SHIELD_HEIGHT_EXTRA) / 2,
                        DB9_Z + (DB9_SHELL_H + SHIELD_HEIGHT_EXTRA) / 2))
        cuts.append(front_prism(cx, DB9_Z, -10, PORT_BACK, octagon(32.8, 21.8, 2.0)))
        for side in (-1, 1):
            cuts.append(cq.Solid.makeCylinder(
                DB9_POST_OPENING / 2, 10.1,
                cq.Vector(cx + side * DB9_POST_PITCH / 2, -10, DB9_Z),
                cq.Vector(0, 1, 0)))
    # A downward point closes the hole at 45 degrees in the inverted cover.
    for xa, xb, width, height, zc in (
            (OUT[0] - 1, NANO_X[0] - 0.7, 15, 10, USB_Z),
            (NANO_X[1] + 0.5, OUT[1] + 1, 22, 13, HDMI_Z)):
        yz = [(NANO_CY - width / 2, zc - height / 2),
              (NANO_CY, zc - height / 2 - width / 2),
              (NANO_CY + width / 2, zc - height / 2),
              (NANO_CY + width / 2, zc + height / 2),
              (NANO_CY - width / 2, zc + height / 2)]
        cuts.append(side_prism(xa, xb, yz))
    jx, jy = cradle.POSITIONS['J3']
    profile = octagon(10.8, 10.8, 1.4)
    cuts.append(front_prism(jx, PCB_TOP + 2.5, 60 - jy + 3.2, OUT[3] + 1, profile))
    return cuts


def top_vents():
    result = []
    for y in VENT_Y:
        left = [(6.6, y - 1.6), (7.0, y - 2), (25.0, y - 2),
                (29.4, y), (25.0, y + 2), (7.0, y + 2), (6.6, y + 1.6)]
        for side in (-1, 1):
            points = left if side == -1 else [(68 - x, v) for x, v in reversed(left)]
            result.append(prism(polygon([(x, v, CEILING - 1) for x, v in points]),
                                (0, 0, ROOF + 2)))
    return result


def v_groove(points, width=0.9, depth=0.45):
    # A V-section recess stays self-supporting when the roof is printed face down.
    segments = []
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        wire = polygon([(x0 - nx, y0 - ny, HEIGHT + 0.01),
                        (x0 + nx, y0 + ny, HEIGHT + 0.01),
                        (x0, y0, HEIGHT - depth)])
        segments.append(prism(wire, (dx, dy, 0)))
    return segments


def detail_cuts():
    cuts = []
    for y in VENT_Y:
        # Recessed chevrons leave the spine and ribs coplanar with the print bed.
        cuts.extend(v_groove([(30.5, y - 1.5), (34, y + 1.1), (37.5, y - 1.5)]))
    for side in (-1, 1):
        x = lambda value: value if side == -1 else 68 - value
        cuts.extend(v_groove([(x(3.0), 7), (x(3.0), 49), (x(5.1), 53.0)]))
        cuts.extend(v_groove([(x(1.5), 10), (x(1.5), 46), (x(4), 51)], 0.7, 0.35))
    for cx, _ in cradle.DB9.values():
        for dz in (-11.6, 11.6):
            for dx in (-9, -4.5, 0, 4.5, 9):
                cuts.append(front_prism(cx + dx, DB9_Z + dz, MAW_FRONT - 0.1,
                                        MAW_FRONT + 0.45,
                                        [(0, -0.65), (0.65, 0), (0, 0.65), (-0.65, 0)]))
    return cuts


def fasteners():
    screws = {}
    for ref, (x, by) in cradle.HOLES.items():
        y = 60 - by
        screws[f'PCB_{ref}'] = cyl(x, y, PCB_TOP - BOARD_SCREW_L, PCB_TOP, 2.5).fuse(
            cyl(x, y, PCB_TOP, PCB_TOP + BOARD_HEAD_H, BOARD_HEAD_D))
    for i, (x, y) in enumerate(CASE_HOLES):
        screws[f'case_{i}'] = cyl(
            x, y, CASE_HEAD_SEAT, CASE_HEAD_SEAT + CASE_SCREW_L, 3.0).fuse(
                cyl(x, y, CASE_HEAD_SEAT - CASE_HEAD_H, CASE_HEAD_SEAT, CASE_HEAD_D))
    return screws


def outer_envelope():
    x0, x1, y0, y1 = OUT
    top = (x0 + BEVEL, x1 - BEVEL, y0 + BEVEL, y1 - BEVEL)
    return cq.Solid.makeLoft([
        rounded_wire(OUT, 0, 5),
        rounded_wire(OUT, HEIGHT - BEVEL, 5),
        rounded_wire(top, HEIGHT, 1)], True)


def outer_shell():
    x0, x1, y0, y1 = OUT
    inner = (x0 + WALL, x1 - WALL, y0 + WALL, y1 - WALL)
    shoulder = HEIGHT - BEVEL - WALL * (math.sqrt(2) - 1)
    inset = CEILING - shoulder
    cavity = cq.Solid.makeLoft([
        rounded_wire(inner, FLOOR, 2.6),
        rounded_wire(inner, shoulder, 3.6),
        rounded_wire((inner[0] + inset, inner[1] - inset,
                      inner[2] + inset, inner[3] - inset), CEILING, 3.6 - inset)], True)
    return outer_envelope().cut(cavity).fuse(*[mouth_ring(cx) for cx, _ in cradle.DB9.values()])


def side_vents(lower):
    result = []
    for xa, xb in ((OUT[0] - 1, OUT[0] + WALL + 0.1),
                   (OUT[1] - WALL - 0.1, OUT[1] + 1)):
        for y in INTAKE_Y if lower else (13.0, 17.0, 45.5, 49.5):
            z, half_w, half_h = (4.8, 1.6, 2.0) if lower else (22.0, 1.6, 4.8)
            result.append(side_prism(xa, xb, [
                (y - half_w, z), (y, z - half_h), (y + half_w, z), (y, z + half_h)]))
    return result


def build_case():
    native = cradle.native_board()
    edges = [point for edge in native.GetDrawings() if edge.GetLayer() == cradle.p.Edge_Cuts
             for point in (edge.GetStart(), edge.GetEnd())]
    bounds = [min(cradle.p.ToMM(point.x) for point in edges),
              max(cradle.p.ToMM(point.x) for point in edges),
              min(cradle.p.ToMM(point.y) for point in edges),
              max(cradle.p.ToMM(point.y) for point in edges)]
    if bounds != [0, 68, 0, 60]:
        raise ValueError(f'The case requires the 68 x 60 mm S7 outline, not {bounds}')
    full = outer_shell().cut(*port_cuts(), *top_vents(), *detail_cuts()).clean()
    base = full.intersect(box(-20, 90, -15, 80, 0, BASE_TOP))
    base = base.fuse(full.intersect(
        box(-20, 90, -15, FRONT_STEP_Y, BASE_TOP - 0.1, FRONT_SPLIT))).clean()
    cover = full.intersect(box(-20, 90, -15, 80, COVER_BOTTOM, HEIGHT + 1)).cut(
        box(-20, 90, -15, FRONT_STEP_Y + SEAM_GAP,
            COVER_BOTTOM - 0.1, FRONT_SPLIT + SEAM_GAP)).clean()
    supports, cuts, upper_posts = [], side_vents(True), []
    for x, by in cradle.HOLES.values():
        y = 60 - by
        supports.append(cyl(x, y, FLOOR - 0.1, PCB_BOTTOM, POST_D))
        cuts.append(cyl(x, y, BOARD_PILOT_BOTTOM, PCB_BOTTOM + 1, BOARD_PILOT_D))
    upper_cuts = []
    for x, y in CASE_HOLES:
        supports.append(cyl(x, y, FLOOR - 0.1, COVER_BOTTOM, CASE_POST_D))
        cuts.extend((cyl(x, y, -1, COVER_BOTTOM + 0.1, CASE_CLEAR_D),
                     cyl(x, y, -1, CASE_HEAD_SEAT, CASE_HEAD_RECESS_D)))
        upper_posts.append(cyl(x, y, COVER_BOTTOM, CEILING + 0.1, CASE_POST_D).intersect(
            outer_envelope()))
        upper_cuts.append(cyl(x, y, COVER_BOTTOM - 0.1, CASE_PILOT_TOP, CASE_PILOT_D))
    base = base.fuse(*supports, *locating_lips(), edge_rib()).cut(*cuts).clean()
    cover = cover.fuse(*upper_posts, rear_branding()).cut(
        *upper_cuts, *top_vents(), *side_vents(False), *locating_recesses()).clean()
    return base, cover


def for_print(cover):
    return cover.rotate((0, 0, 0), (1, 0, 0), 180).translate(
        (0, OUT[2] + OUT[3], HEIGHT))


def coupons(base, cover):
    region = box(*COUPON_BOUNDS, -1, HEIGHT + 1)
    return base.intersect(region).clean(), cover.intersect(region).clean()


def batch_plate(base, printed_cover):
    shapes = (base, printed_cover)
    bounds = []
    for shape in shapes:
        limit = Bnd_Box()
        # Cached display triangulation inflates the default CAD bounding box.
        BRepBndLib.AddOptimal_s(shape.wrapped, limit, False, False)
        bounds.append(cq.BoundBox(limit))
    width = max(bound.xlen for bound in bounds)
    depth = max(bound.ylen for bound in bounds)
    gap, bed = 3.0, 256.0
    # Two columns of three plus a rotated column of two fit the wider screw case.
    x0, y0 = (bed - 2 * width - depth - 2 * gap) / 2, (bed - 3 * depth - 2 * gap) / 2
    if min(x0, y0) < 5 - EPS:
        raise ValueError('Four-case plate no longer fits with 5 mm bed-edge clearance')
    placed = []
    for col in range(3):
        for row in range(2 if col == 2 else 3):
            index = (row + col) % 2
            shape = shapes[index]
            if col == 2:
                shape = shape.rotate((0, 0, 0), (0, 0, 1), 90)
            limit = Bnd_Box()
            BRepBndLib.AddOptimal_s(shape.wrapped, limit, False, False)
            bound = cq.BoundBox(limit)
            placed.append(shape.translate((x0 + col * (width + gap) - bound.xmin,
                                           y0 + row * ((width if col == 2 else depth) + gap)
                                           - bound.ymin, -bound.zmin)))
    return compound(placed)


def overlap(a, b):
    return round(a.intersect(b).Volume(), 7)


def input_hashes():
    paths = (Path(__file__), BOARD / 'connectivity.json',
             BOARD / 'dual-db9-lineout-s7-pcb.kicad_pcb',
             BOARD / 'positions.csv', BOARD / 'assembly-tools/build_cradle.py',
             ROOT / 'dual-db9-biomech-case/build_case.py',
             ROOT / 'dual-db9-lineout-jig/build_jig.py',
             ROOT / 'dual-db9-compact-mechanical/build.py')
    return {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in paths}


def fit_report(base, cover):
    parts, cables, screws = electronics(), plugs(), fasteners()
    shells = compound((base, cover))
    roof_probe = box(-20, 90, -15, 80, HEIGHT - 0.01, HEIGHT)
    vent_area = sum(shape.intersect(roof_probe).Volume() / 0.01 for shape in top_vents())
    flat_roof_area = (OUT[1] - OUT[0] - 2 * BEVEL) * (OUT[3] - OUT[2] - 2 * BEVEL)
    pcb_assembly = compound(parts.values())
    base_coupon, cover_coupon = coupons(base, cover)
    return {
        'status': 'CAD_CHECKED_UNBUILT_PROTOTYPE',
        'physical_fit_tested': False, 'thermal_tested': False, 'screw_fit_tested': False,
        'revision': REVISION,
        'locating_lip': {
            'segments': len(LIP_RAILS), 'height_above_base_seam_mm': LIP_TOP - BASE_TOP,
            'engagement_above_cover_seam_mm': LIP_TOP - COVER_BOTTOM,
            'width_mm': 1.2, 'clearance_per_side_mm': LIP_CLEARANCE,
            'tip_chamfer_mm': LIP_CHAMFER,
            'minimum_remaining_receiver_wall_mm': 1.7,
            'lip_material_mm3': [overlap(base, rail) for rail in locating_lips()],
            'receiver_obstruction_mm3': [
                overlap(cover, recess) for recess in locating_recesses()],
            'lateral_shift_collisions_mm3': {
                f'{dx},{dy}': overlap(base, cover.translate((dx, dy, 0)))
                for dx, dy in ((0.5, 0), (-0.5, 0), (0, 0.5), (0, -0.5))}},
        'branding': {'main': 'Gen Thang', 'secondary': 'Charlotte, NC',
                     'raised_mm': 0.4},
        'feet': {'centres_mm': FOOT_CENTRES, 'diameter_mm': FOOT_D,
                 'thickness_mm': FOOT_H, 'attachment': 'adhesive; remove for screw access'},
        'DB9_shield_seats': {
            'reference': 'Straight-sided shield clearance opening and flange stop',
            'front_split_height_mm': FRONT_SPLIT,
            'front_seam_gap_mm': SEAM_GAP,
            'backing_wall_thickness_mm': OUT[2] + WALL - PORT_BACK,
            'flange_to_wall_clearance_mm': -(OUT[2] + WALL),
            'aperture_width_extra_mm': SHIELD_WIDTH_EXTRA,
            'aperture_height_extra_mm': SHIELD_HEIGHT_EXTRA,
            'aperture_profile': '19 x 9.4 mm rectangular shield clearance',
            'shell_taper_degrees': 10, 'shell_taper_source': 'original biomech nominal profile',
            'maximum_shield_cover_lift_collisions_mm3': {
                f'{ref}/{dz}': overlap(cover.translate((0, 0, dz)),
                                      db9_shield(cx, -6, 0, 0.3, 0.1))
                for ref, (cx, _) in cradle.DB9.items() for dz in SHIELD_LIFT_SAMPLES},
            'maximum_shield_board_drop_collisions_mm3': {
                f'{ref}/{dz}': overlap(base, db9_shield(cx, -6, 0, 0.3, 0.1).translate((0, 0, dz)))
                for ref, (cx, _) in cradle.DB9.items() for dz in SHIELD_LIFT_SAMPLES},
            'flange_pull_forward_contacts_mm3': {
                ref: overlap(shells, shape.translate((0, -0.3, 0)))
                for ref, shape in parts.items() if ref in cradle.DB9},
            'shield_vertical_play_each_side_mm': SHIELD_HEIGHT_EXTRA / 2,
            'post_radial_play_worst_case_mm': round(
                DB9_POST_OPENING / 2 - DB9_POST_MAX_AF / math.sqrt(3)
                - DB9_POST_POSITION_TOL, 3),
            'connector_shift_contacts_mm3': {
                f'{ref}/{name}': overlap(shells, parts[ref].fuse(*[
                    v for k, v in db9_mounting_posts().items() if k.startswith(ref)]
                ).translate(move))
                for ref in cradle.DB9
                for name, move in (('up', (0, 0, 0.5)), ('down', (0, 0, -0.5)),
                                   ('left', (-0.5, 0, 0)), ('right', (0.5, 0, 0)))},
            'edge_rib': {
                'y_range_mm': [EDGE_RIB[2], EDGE_RIB[3]],
                'front_PCB_hole_y_mm': 60 - cradle.HOLES['H3'][1],
                'PCB_underside_contact_mm3': overlap(base, box(
                    EDGE_RIB[0], EDGE_RIB[1], 0, EDGE_RIB[3], PCB_BOTTOM - 0.1, PCB_BOTTOM)),
                'solder_tail_collision_mm3': overlap(base, parts['solder_tails'])},
            'note': 'No roof caps/rear stops; shield openings split at connector centres. '
                    'Straight-sided aperture clears flared shields without assuming their taper.'},
        'board': 'L3-S7, 68 x 60 x 1.6 mm; not full-size L3, O1, S6 or L4',
        'input_sha256': input_hashes(),
        'body_dimensions_mm': [OUT[1] - OUT[0], OUT[3] - MAW_FRONT, HEIGHT],
        'overall_dimensions_mm': [OUT[1] - OUT[0], OUT[3] + 0.4 - MAW_FRONT, HEIGHT],
        'nominal_nano_stack_above_carrier_mm': NANO_BOTTOM - PCB_TOP,
        'roof_above_HDMI_mm': round(CEILING - NANO_TOP - 6.3, 3),
        'floor_below_3_2mm_solder_tails_mm': PCB_BOTTOM - FLOOR - 3.2,
        'seam_mm': COVER_BOTTOM - BASE_TOP,
        'base_cover_collision_mm3': overlap(base, cover),
        'component_collisions_mm3': {ref: overlap(shells, shape) for ref, shape in parts.items()},
        'plug_collisions_mm3': {ref: overlap(shells, shape) for ref, shape in cables.items()},
        'plug_limits_mm': {'DB9': [BOOT_W, BOOT_H], 'USB-C': [13, 7.5],
                           'HDMI': [21, 11.5], 'audio_diameter': 10},
        'neighboring_DB9_boot_gap_mm': cradle.DB9['J2'][0] - cradle.DB9['J1'][0] - BOOT_W,
        'DB9_exposed_nose_beyond_port_back_mm': 6.0 + PORT_BACK,
        'DB9_mounting_posts': {
            'drawing': 'Ckmtw-DMR-0002 revision A, DMR009PM000XH00, PDF page 2',
            'source': 'https://datasheet.lcsc.com/datasheet/pdf/d8803391a4fd46c185a603013a3ebdfc.pdf',
            'pitch_mm': DB9_POST_PITCH,
            'position_tolerance_each_side_mm': DB9_POST_POSITION_TOL,
            'maximum_across_flats_mm': DB9_POST_MAX_AF,
            'maximum_forward_projection_mm': DB9_POST_MAX_PROJECTION,
            'additional_radial_clearance_mm': DB9_POST_CLEARANCE,
            'opening_width_mm': DB9_POST_OPENING,
            'clearance_envelope_collisions_mm3': {
                ref: overlap(shells, post) for ref, post in
                db9_mounting_posts(DB9_POST_CLEARANCE).items()},
            'note': 'Cylinders bound hex corners at any rotation, including size/pitch tolerance; '
                    'round openings split at connector centres for vertical servicing',
        },
        'PCB_support_contacts': {
            ref: overlap(base, cyl(x, 60 - y, PCB_BOTTOM - 0.1, PCB_BOTTOM, POST_D)) > EPS
            for ref, (x, y) in cradle.HOLES.items()},
        'closure_stop_contacts': {
            str(i): overlap(base.intersect(cyl(x, y, 0, HEIGHT, CASE_POST_D)),
                            cover.translate((0, 0, -0.1))) > EPS
            for i, (x, y) in enumerate(CASE_HOLES)},
        'populated_board_drop_collisions_mm3': {
            str(dz): overlap(base, pcb_assembly.translate((0, 0, dz)))
            for dz in (0, 0.3, 1, 4, 12, 24)},
        'cover_lift_electronics_collisions_mm3': {
            str(dz): overlap(cover.translate((0, 0, dz)), pcb_assembly)
            for dz in (0.3, 1, 4, 12, 24)},
        'cover_base_lift_collisions_mm3': {
            str(dz): overlap(cover.translate((0, 0, dz)), base)
            for dz in (0, 0.3, 1, 4, 12, 24)},
        'airflow': {
            'roof_openings': len(top_vents()), 'roof_open_area_mm2': round(vent_area, 3),
            'flat_roof_bounding_area_mm2': round(flat_roof_area, 3),
            'roof_open_percent': round(100 * vent_area / flat_roof_area, 2),
            'minimum_roof_vent_web_mm': 6.2 - 4,
            'lower_side_openings': 2 * len(INTAKE_Y), 'upper_side_openings': 8,
            'roof_obstruction_mm3': sum(overlap(cover, vent) for vent in top_vents()),
            'lower_side_obstruction_mm3': sum(overlap(base, vent) for vent in side_vents(True)),
            'upper_side_obstruction_mm3': sum(overlap(cover, vent) for vent in side_vents(False)),
            'side_port_roof_land_collisions_mm3': {
                ref: overlap(cover, probe) for ref, probe in {
                    'USB-C': box(-2.0, 1.0, NANO_CY - 5, NANO_CY + 5, 33.9, 34),
                    'HDMI': box(67.0, 70.0, NANO_CY - 5, NANO_CY + 5, 33.9, 34),
                }.items()},
        },
        'screws': {
            'PCB_count': 4, 'PCB_size': 'M2.5 x 6', 'PCB_pilot_diameter_mm': BOARD_PILOT_D,
            'PCB_thread_engagement_mm': PCB_BOTTOM - (PCB_TOP - BOARD_SCREW_L),
            'PCB_tip_clearance_mm': PCB_TOP - BOARD_SCREW_L - BOARD_PILOT_BOTTOM,
            'case_count': 4, 'case_size': 'M3 x 16', 'case_pilot_diameter_mm': CASE_PILOT_D,
            'case_thread_engagement_mm': CASE_HEAD_SEAT + CASE_SCREW_L - COVER_BOTTOM,
            'case_tip_clearance_mm': CASE_PILOT_TOP - CASE_HEAD_SEAT - CASE_SCREW_L,
            'nuts_or_inserts': False, 'access': 'M3 from underside; M2.5 from PCB top',
            'electronics_collisions_mm3': {
                ref: overlap(shape, pcb_assembly) for ref, shape in screws.items()},
            'PCB_head_cover_collisions_mm3': {
                ref: overlap(shape, cover) for ref, shape in screws.items() if ref.startswith('PCB_')},
            'PCB_driver_access_collisions_mm3': {
                ref: overlap(pcb_assembly, cyl(
                    x, 60 - by, PCB_TOP + BOARD_HEAD_H, HEIGHT + 20, BOARD_HEAD_D))
                for ref, (x, by) in cradle.HOLES.items()},
            'case_screw_base_collisions_mm3': {
                ref: overlap(shape, base) for ref, shape in screws.items() if ref.startswith('case_')},
            'driver_access_collisions_mm3': {
                str(i): overlap(shells, cyl(x, y, -20, CASE_HEAD_SEAT, CASE_HEAD_RECESS_D - 0.1))
                for i, (x, y) in enumerate(CASE_HOLES)},
            'note': 'Threads form in printed blind pilots; no modeled helical threads. '
                    'Pilot fit and tightening torque require a test print.',
        },
        'valid_solids': {name: shape.isValid() and len(shape.Solids()) == 1 for name, shape in (
            ('base', base), ('cover', cover), ('screw-test-base', base_coupon),
            ('screw-test-cover', cover_coupon))},
    }


def mesh_report(path, lettering_copies=0):
    import numpy as np
    import trimesh

    mesh = trimesh.load_mesh(path, process=True)
    if not isinstance(mesh, trimesh.Trimesh):
        raise TypeError(f'Expected an STL triangle mesh: {path}')
    down = ((mesh.face_normals[:, 2] < -math.sin(math.radians(50)))
            & (mesh.triangles[:, :, 2].min(axis=1) > 0.05))
    bridges = down & (mesh.face_normals[:, 2] < -0.999)
    points = mesh.triangles[bridges].reshape(-1, 3)
    exposed_text = rear_branding().intersect(box(-20, 90, OUT[3], OUT[3] + 1, 0, HEIGHT))
    vertices, faces = for_print(exposed_text).tessellate(0.015, 0.08)
    text_mesh = trimesh.Trimesh(
        vertices=[v.toTuple() for v in vertices], faces=faces, process=True)
    text_down = ((text_mesh.face_normals[:, 2] < -math.sin(math.radians(50)))
                 & (text_mesh.face_normals[:, 2] > -0.999))
    return {
        'watertight': bool(mesh.is_watertight),
        'consistent_winding': bool(mesh.is_winding_consistent),
        'connected_bodies': int(mesh.body_count),
        'bounds_mm': mesh.bounds.round(3).tolist(),
        'size_mm': mesh.extents.round(3).tolist(),
        'volume_cm3': round(float(mesh.volume) / 1000, 3),
        'steep_sloped_downward_area_mm2': round(float(mesh.area_faces[down & ~bridges].sum()), 5),
        'expected_lettering_overhang_area_mm2': round(
            float(text_mesh.area_faces[text_down].sum()) * lettering_copies, 5),
        'horizontal_bridge_area_mm2': round(float(mesh.area_faces[bridges].sum()), 5),
        'bridge_z_mm': np.unique(points[:, 2].round(3)).tolist() if len(points) else [],
        'overhang_limit_degrees_from_vertical': 50,
    }


def batch_plate_report(path):
    import numpy as np
    import trimesh

    mesh = trimesh.load_mesh(path, process=True)
    sources = {name: trimesh.load_mesh(HERE / f'{NAME}-{name}.stl', process=True)
               for name in ('base', 'cover')}
    parts, counts = [], {'base': 0, 'cover': 0}
    for component in mesh.split(only_watertight=False):
        kinds = [name for name, source in sources.items()
                 if (np.allclose(component.extents, source.extents, atol=0.001, rtol=0)
                     or np.allclose(component.extents, source.extents[[1, 0, 2]], atol=0.001, rtol=0))
                 and abs(component.volume - source.volume) < 0.1]
        if len(kinds) != 1:
            raise ValueError('Batch component does not match an exported base or cover')
        counts[kinds[0]] += 1
        parts.append({'kind': kinds[0], 'bounds_mm': component.bounds.round(4).tolist()})
    distances = []
    for i, a in enumerate(parts):
        for b in parts[i + 1:]:
            dx, dy = [max(a['bounds_mm'][0][axis] - b['bounds_mm'][1][axis],
                          b['bounds_mm'][0][axis] - a['bounds_mm'][1][axis], 0)
                      for axis in (0, 1)]
            distances.append(math.hypot(dx, dy))
    return {
        'bed_size_mm': [256, 256, 256],
        'counts': counts,
        'minimum_xy_gap_mm': round(min(distances), 4) if distances else 0,
        'minimum_xy_edge_margin_mm': round(min(
            *mesh.bounds[0][:2], *(256 - mesh.bounds[1][:2])), 4),
        'parts': parts,
        'mesh': mesh_report(path, lettering_copies=4),
    }


def require_valid(report):
    for name in ('component_collisions_mm3', 'plug_collisions_mm3',
                 'populated_board_drop_collisions_mm3', 'cover_lift_electronics_collisions_mm3',
                 'cover_base_lift_collisions_mm3'):
        if any(value > EPS for value in report[name].values()):
            raise ValueError(f'{name}: {report[name]}')
    post_keys = set(db9_mounting_posts())
    post_clearances = report['DB9_mounting_posts']['clearance_envelope_collisions_mm3']
    if (not post_keys.issubset(report['component_collisions_mm3'])
            or set(post_clearances) != post_keys
            or any(value > EPS for value in post_clearances.values())):
        raise ValueError('All four DB9 mounting posts need modeled, unobstructed clearance')
    if report['base_cover_collision_mm3'] > EPS or not all(report['valid_solids'].values()):
        raise ValueError('Case halves overlap or a part is not a single valid solid')
    contacts = report['DB9_shield_seats']['flange_pull_forward_contacts_mm3']
    if set(contacts) != set(cradle.DB9) or not all(v > 1 for v in contacts.values()):
        raise ValueError('DB9 shield-seat walls must stop both flanges moving forward')
    shifts = report['DB9_shield_seats']['connector_shift_contacts_mm3']
    rib = report['DB9_shield_seats']['edge_rib']
    if (len(shifts) != 8 or not all(v > EPS for v in shifts.values())
            or rib['PCB_underside_contact_mm3'] < 1 or rib['solder_tail_collision_mm3'] > EPS):
        raise ValueError(f'DB9 lateral/vertical support or PCB edge rib failed: {shifts}, {rib}')
    for field in ('maximum_shield_cover_lift_collisions_mm3',
                  'maximum_shield_board_drop_collisions_mm3'):
        values = report['DB9_shield_seats'][field]
        if len(values) != 2 * len(SHIELD_LIFT_SAMPLES) or any(v > EPS for v in values.values()):
            raise ValueError(f'Maximum-size DB9 shield binds during assembly: {field}: {values}')
    lip = report['locating_lip']
    if (len(lip['lip_material_mm3']) != 4
            or not all(v > 1 for v in lip['lip_material_mm3'])
            or len(lip['receiver_obstruction_mm3']) != 4
            or any(v > EPS for v in lip['receiver_obstruction_mm3'])
            or len(lip['lateral_shift_collisions_mm3']) != 4
            or not all(v > EPS for v in lip['lateral_shift_collisions_mm3'].values())):
        raise ValueError('Locating lip missing, blocked or unable to register both axes')
    for name in ('PCB_support_contacts', 'closure_stop_contacts'):
        if len(report[name]) != 4 or not all(report[name].values()):
            raise ValueError(f'Missing support/closure contacts: {name}')
    screws = report['screws']
    if (screws['PCB_count'] != 4 or screws['case_count'] != 4 or screws['nuts_or_inserts']
            or screws['PCB_thread_engagement_mm'] < 4
            or screws['case_thread_engagement_mm'] < 6
            or min(screws['PCB_tip_clearance_mm'], screws['case_tip_clearance_mm']) < 0.5):
        raise ValueError('Screw count, engagement or blind-hole tip clearance failed')
    for name in ('electronics_collisions_mm3', 'PCB_head_cover_collisions_mm3',
                 'PCB_driver_access_collisions_mm3',
                 'case_screw_base_collisions_mm3', 'driver_access_collisions_mm3'):
        expected = 8 if name == 'electronics_collisions_mm3' else 4
        if len(screws[name]) != expected or any(v > EPS for v in screws[name].values()):
            raise ValueError(f'Screw collision or blocked access: {name}: {screws[name]}')
    air = report['airflow']
    if (air['roof_open_area_mm2'] < 1200 or air['roof_open_percent'] < 30
            or air['minimum_roof_vent_web_mm'] < 2
            or any(air[name] > EPS for name in
                   ('roof_obstruction_mm3', 'lower_side_obstruction_mm3',
                    'upper_side_obstruction_mm3'))):
        raise ValueError(f'Blocked or insufficient ventilation: {air}')
    if not all(v > 1 for v in air['side_port_roof_land_collisions_mm3'].values()):
        raise ValueError('Side cable openings must not cut through the roof perimeter')
    for name, mesh in report.get('print_meshes', {}).items():
        if not (mesh['watertight'] and mesh['consistent_winding']
                and mesh['connected_bodies'] == 1
                and abs(mesh['bounds_mm'][0][2]) < 0.01
                and mesh['steep_sloped_downward_area_mm2']
                <= mesh['expected_lettering_overhang_area_mm2'] + 0.1):
            raise ValueError(f'Invalid mesh or steep print overhang: {name}: {mesh}')
    if 'batch_plate_256mm' in report:
        plate = report['batch_plate_256mm']
        mesh = plate['mesh']
        if not (plate['counts'] == {'base': 4, 'cover': 4}
                and len(plate['parts']) == 8
                and plate['minimum_xy_gap_mm'] >= 3 - 0.001
                and plate['minimum_xy_edge_margin_mm'] >= 5 - 0.001
                and mesh['watertight'] and mesh['consistent_winding']
                and mesh['connected_bodies'] == 8
                and abs(mesh['bounds_mm'][0][2]) < 0.01
                and mesh['bounds_mm'][1][2] <= 256
                and mesh['steep_sloped_downward_area_mm2']
                <= mesh['expected_lettering_overhang_area_mm2'] + 0.1):
            raise ValueError(f'Invalid four-case 256 mm batch plate: {plate}')


def render_preview(base, cover):
    import vtk
    from PIL import Image, ImageDraw, ImageFont

    def actor(shape, color):
        vertices, triangles = shape.tessellate(0.05)
        points, cells = vtk.vtkPoints(), vtk.vtkCellArray()
        for vertex in vertices:
            points.InsertNextPoint(*vertex.toTuple())
        for triangle in triangles:
            cells.InsertNextCell(3, triangle)
        data = vtk.vtkPolyData()
        data.SetPoints(points)
        data.SetPolys(cells)
        normals = vtk.vtkPolyDataNormals()
        normals.SetInputData(data)
        normals.SetFeatureAngle(35)
        mapper = vtk.vtkPolyDataMapper()
        mapper.SetInputConnection(normals.GetOutputPort())
        item = vtk.vtkActor()
        item.SetMapper(mapper)
        item.GetProperty().SetColor(*color)
        return item

    dark, accent, bone = (0.25, 0.28, 0.31), (0.34, 0.37, 0.40), (0.78, 0.73, 0.61)
    paint = compound((
        box(-10, 78, MAW_FRONT - 0.1, MAW_FRONT + 0.12, 0, HEIGHT),
        box(30.2, 37.8, 4, 59.2, HEIGHT - 0.08, HEIGHT + 0.1)))

    def painted(shape, color):
        return [(shape.cut(paint), color), (shape.intersect(paint), bone)]

    board = [(shape, (0.14, 0.40, 0.28) if ref in ('pcb', 'nano') else
              (0.66, 0.67, 0.70) if ref in ('J1', 'J2', 'USB-C', 'HDMI')
              or '_mounting_post_' in ref else
              (0.10, 0.11, 0.12)) for ref, shape in electronics().items()
             if ref not in ('nano_top_keepout', 'nano_bottom_keepout', 'solder_tails', 'J1', 'J2')]
    board.extend((shape, (0.68, 0.69, 0.71)) for shape in fasteners().values())
    for ref, (cx, _) in cradle.DB9.items():
        body = electronics()[ref].intersect(box(-10, 78, 0, 20, 0, HEIGHT))
        shell = db9_shield(cx, -6.0, 0)
        insert = front_prism(cx, DB9_Z, -6.01, -5.7,
                             [(-5.9, -3.1), (5.9, -3.1), (7.2, 3.1), (-7.2, 3.1)])
        board.extend(((body, (0.52, 0.54, 0.56)), (shell, (0.65, 0.67, 0.69)),
                      (insert, (0.045, 0.05, 0.06))))
        for count, dz in ((5, 1.42), (4, -1.42)):
            pins = compound(cq.Solid.makeCylinder(
                0.32, 0.35, cq.Vector(cx + (i - (count - 1) / 2) * 2.77, -6.02, DB9_Z + dz),
                cq.Vector(0, -1, 0)) for i in range(count))
            board.append((pins, (0.83, 0.65, 0.30)))
    base_coupon, cover_coupon = coupons(base, cover)
    closed = painted(base, accent) + painted(cover, dark) + board
    section = box(-8.1, 0, 21, 27, 8, 15)
    front_section = box(-10, 78, -5, -0.21, 0, HEIGHT)
    lip_highlight = compound(locating_lips())
    scenes = [
        (closed, (34, 29, 15), (-80, -130, 100), 53),
        (closed, (34, 29, 15), (140, 155, 105), 53),
        (painted(base, accent) + [(s.translate((0, 0, 38)), c)
                                for s, c in painted(cover, dark)] + board,
         (34, 29, 30), (-90, -130, 120), 64),
        ([(base, accent), (for_print(cover).translate((88, 0, 0)), dark)],
         (78, 29, 13), (-45, -140, 180), 96),
        ([(base.intersect(front_section), (0.50, 0.53, 0.56)),
          (cover.intersect(front_section), dark)],
         (34, -1, DB9_Z), (34, -160, DB9_Z), 44),
        ([(base.cut(lip_highlight).intersect(section), accent),
          (base.intersect(lip_highlight).intersect(section), (0.95, 0.57, 0.16)),
          (cover.intersect(section), dark)],
         (-4.5, 24, 11.5), (40, -35, 40), 5.2),
    ]
    window = vtk.vtkRenderWindow()
    window.SetOffScreenRendering(1)
    window.SetSize(1800, 1200)
    for i, (scene, focal, position, scale) in enumerate(scenes):
        renderer = vtk.vtkRenderer()
        col, row = i % 3, i // 3
        renderer.SetViewport(col / 3, (1 - row) / 2, (col + 1) / 3, (2 - row) / 2)
        renderer.SetBackground(0.91, 0.92, 0.93)
        for shape, color in scene:
            if shape.Volume() > EPS:
                renderer.AddActor(actor(shape, color))
        for light_position, intensity in (((-80, -140, 160), 0.9), ((140, 60, 110), 0.65)):
            light = vtk.vtkLight()
            light.SetPosition(*light_position)
            light.SetFocalPoint(*focal)
            light.SetIntensity(intensity)
            renderer.AddLight(light)
        camera = renderer.GetActiveCamera()
        camera.SetFocalPoint(*focal)
        camera.SetPosition(*position)
        camera.SetViewUp(0, 0, 1)
        camera.ParallelProjectionOn()
        camera.SetParallelScale(scale)
        renderer.ResetCameraClippingRange()
        window.AddRenderer(renderer)
    window.Render()
    capture = vtk.vtkWindowToImageFilter()
    capture.SetInput(window)
    capture.Update()
    writer = vtk.vtkPNGWriter()
    writer.SetFileName(str(HERE / 'preview.png'))
    writer.SetInputConnection(capture.GetOutputPort())
    writer.Write()
    window.Finalize()
    image = Image.open(HERE / 'preview.png').convert('RGB')
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 20)
    titles = ('L3-S7 / alien-mouth controller ports', 'Rear line-out / side HDMI and USB',
              'Exploded / M2.5 PCB and underside M3 screws', 'Actual STL print orientations',
              'D-shaped shield seats / bare front wall', 'Locating lip / enlarged seam cutaway')
    for i, title in enumerate(titles):
        draw.text((i % 3 * 600 + 15, i // 3 * 600 + 15), title, font=font, fill='#17252b')
    draw.text((15, 1167), f'Actual CAD / {REVISION} / printed pilots, no nuts or inserts / physical fit unverified',
              font=font, fill='#17252b')
    image.save(HERE / 'preview.png')
    image.crop((1200, 600, 1800, 1160)).save(HERE / 'alignment-preview.png')
    image.crop((600, 600, 1200, 1160)).save(HERE / 'db9-preview.png')


def package():
    files = ['README.md', 'build_case.py', 'test_case.py', 'fit-report.json', 'preview.png',
             'alignment-preview.png',
             'db9-preview.png',
             f'{NAME}-assembly.step', f'{NAME}-4-cases-256mm.stl']
    for part in ('base', 'cover', 'screw-test-base', 'screw-test-cover'):
        files.extend((f'{NAME}-{part}.stl', f'{NAME}-{part}.step'))
    (HERE / 'SHA256SUMS').write_text(''.join(
        hashlib.sha256((HERE / name).read_bytes()).hexdigest() + '  ' + name + '\n'
        for name in files))
    with tempfile.TemporaryDirectory(prefix='.print-pack-', dir=HERE) as temporary:
        archive_path = Path(temporary) / f'{NAME}-print-pack.zip'
        with zipfile.ZipFile(archive_path, 'w', zipfile.ZIP_DEFLATED) as archive:
            for name in [*files, 'SHA256SUMS']:
                archive.write(HERE / name, name)
        archive_path.replace(HERE / archive_path.name)


def main():
    print('Building L3-S7 shell, mouths, vents and screw bosses...', flush=True)
    base, cover = build_case()
    print('Checking native-board envelopes, plug paths, screws and access...', flush=True)
    report = fit_report(base, cover)
    (HERE / 'fit-report.json').write_text(json.dumps(report, indent=2) + '\n')
    require_valid(report)
    test_base, test_cover = coupons(base, cover)
    parts = {'base': base, 'cover': for_print(cover),
             'screw-test-base': test_base, 'screw-test-cover': for_print(test_cover)}
    for name, shape in parts.items():
        print(f'Exporting {name}...', flush=True)
        cq.exporters.export(shape, str(HERE / f'{NAME}-{name}.stl'),
                            tolerance=0.015, angularTolerance=0.08)
        cq.exporters.export(shape, str(HERE / f'{NAME}-{name}.step'))
    assembly = cq.Assembly()
    assembly.add(base, name='base', color=cq.Color(0.20, 0.22, 0.24))
    assembly.add(cover, name='cover', color=cq.Color(0.13, 0.15, 0.17))
    for ref, shape in electronics().items():
        if ref not in ('nano_top_keepout', 'nano_bottom_keepout'):
            assembly.add(shape, name=ref)
    for ref, shape in fasteners().items():
        assembly.add(shape, name=ref, color=cq.Color(0.65, 0.65, 0.67))
    assembly.save(str(HERE / f'{NAME}-assembly.step'))
    report['print_meshes'] = {
        name: mesh_report(HERE / f'{NAME}-{name}.stl', lettering_copies=int(name == 'cover'))
        for name in parts}
    print('Exporting four-case 256 mm layout...', flush=True)
    plate_path = HERE / f'{NAME}-4-cases-256mm.stl'
    cq.exporters.export(batch_plate(base, parts['cover']), str(plate_path),
                        tolerance=0.015, angularTolerance=0.08)
    report['batch_plate_256mm'] = batch_plate_report(plate_path)
    (HERE / 'fit-report.json').write_text(json.dumps(report, indent=2) + '\n')
    require_valid(report)
    print('Rendering actual CAD preview...', flush=True)
    render_preview(base, cover)
    package()
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
