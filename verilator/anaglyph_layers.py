#!/usr/bin/env python3
"""Draw an exploded view of the depth planes used by GT_ANAGLYPH=1 builds, next to the
red/cyan picture they produce.

The input is a reference-testbench frame (frameNNNN.ppm) and the VDP layer map dumped next
to it (frameNNNN.depth.pgm). The frame is split into the far, middle and screen planes that
the framebuffer's 3D write path uses (see hdmi_preview.py --anaglyph), and the planes are drawn
as panes in perspective. Needs Pillow.

usage: anaglyph_layers.py frame.ppm out.png [--depth frame.depth.pgm] [--mode half|color]
                          [--title TEXT]
"""
import argparse
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hdmi_preview as hp  # noqa: E402

SCALE = 2
BACKGROUND = (24, 24, 28)
PLANES = [
    (hp.FAR, "Far plane", "backdrop and low-priority plane B", "2 px per eye behind the screen"),
    (hp.MIDDLE, "Middle plane", "low-priority plane A", "1 px per eye behind the screen"),
    (hp.SCREEN, "Screen plane", "sprites and high-priority layers", "at screen depth"),
]


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    for folder in ("/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/TTF", "/Library/Fonts"):
        path = os.path.join(folder, name)
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def wrap(draw, text, f, width):
    lines, line = [], ""
    for word in text.split():
        trial = (line + " " + word).strip()
        if line and draw.textlength(trial, font=f) > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line]


def perspective_coeffs(dst, src):
    """Coefficients for Image.transform mapping output quad dst onto input quad src."""
    rows, rhs = [], []
    for (x, y), (u, v) in zip(dst, src):
        rows.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); rhs.append(u)
        rows.append([0, 0, 0, x, y, 1, -v * x, -v * y]); rhs.append(v)
    n = 8
    m = [rows[i] + [rhs[i]] for i in range(n)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(m[r][col]))
        m[col], m[pivot] = m[pivot], m[col]
        for r in range(n):
            if r != col:
                f = m[r][col] / m[col][col]
                m[r] = [a - f * b for a, b in zip(m[r], m[col])]
    return [m[i][n] / m[i][i] for i in range(n)]


def project(points, yaw, pitch, distance, focal, center):
    out = []
    for x, y, z in points:
        x1 = x * math.cos(yaw) + z * math.sin(yaw)
        z1 = -x * math.sin(yaw) + z * math.cos(yaw)
        y2 = y * math.cos(pitch) - z1 * math.sin(pitch)
        z2 = y * math.sin(pitch) + z1 * math.cos(pitch)
        s = focal / (distance + z2)
        out.append((center[0] + x1 * s, center[1] + y2 * s))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--depth", help="VDP layer map (default: the input name with .depth.pgm)")
    ap.add_argument("--mode", choices=("half", "color"), default="half")
    ap.add_argument("--title", default="")
    args = ap.parse_args()

    width, height, pixels = hp.read_ppm(args.input)
    dw, dh, depths = hp.read_pgm(args.depth or args.input.rsplit(".", 1)[0] + ".depth.pgm")
    assert (dw, dh) == (width, height), "layer map does not match the frame size"
    frame = Image.frombytes("RGB", (width, height), pixels)
    planes = [hp.plane(d) for d in depths]

    # one RGBA image per depth plane, transparent where another plane owns the pixel
    layers = {}
    for p, *_ in PLANES:
        alpha = Image.frombytes("L", (width, height), bytes(255 if q == p else 0 for q in planes))
        layer = frame.convert("RGBA")
        layer.putalpha(alpha)
        layers[p] = layer.resize((width * SCALE, height * SCALE), Image.NEAREST)

    lw, lh = width * SCALE, height * SCALE
    view_w, view_h = 980, 680
    canvas = Image.new("RGBA", (view_w + lw + 60, view_h + 70), BACKGROUND + (255,))
    draw = ImageDraw.Draw(canvas)
    title_font, label_font, small_font = font(26, True), font(17, True), font(15)
    if args.title:
        draw.text((24, 18), args.title, font=title_font, fill=(235, 235, 235))

    # exploded view: panes spaced along the viewing axis, far plane at the back
    yaw, pitch, distance, focal = math.radians(-44), math.radians(9), 2300, 1650
    spacing = 470
    center = (view_w // 2 + 10, 95 + view_h // 2)
    quads = {}
    for i, (p, *_) in enumerate(PLANES):
        z = (len(PLANES) - 1 - i) * spacing - spacing
        corners = [(-lw / 2, -lh / 2, z), (lw / 2, -lh / 2, z), (lw / 2, lh / 2, z), (-lw / 2, lh / 2, z)]
        quads[p] = project(corners, yaw, pitch, distance, focal, center)
    for p, name, content, shift in PLANES:          # back to front
        quad = quads[p]
        pane = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(pane).polygon(quad, fill=(255, 255, 255, 18))
        canvas.alpha_composite(pane)
        coeffs = perspective_coeffs(quad, [(0, 0), (lw, 0), (lw, lh), (0, lh)])
        warped = layers[p].transform(canvas.size, Image.PERSPECTIVE, coeffs, Image.BILINEAR)
        canvas.alpha_composite(warped)
        draw = ImageDraw.Draw(canvas)
        draw.line(quad + [quad[0]], fill=(200, 200, 210), width=2)

    # labels in a row above the panes, with a leader line to each pane's top edge
    column = view_w // len(PLANES)
    for i, (p, name, content, shift) in enumerate(PLANES):
        cx, ly = column * i + column // 2 + 20, 80
        for text, f, colour in ((name, label_font, (240, 240, 240)), (content, small_font, (190, 190, 200)),
                                (shift, small_font, (190, 190, 200))):
            for line in wrap(draw, text, f, column - 30):
                w = draw.textlength(line, font=f)
                draw.text((cx - w / 2, ly), line, font=f, fill=colour)
                ly += f.size + 5
        quad = quads[p]
        tx, ty = (quad[0][0] + quad[1][0]) / 2, (quad[0][1] + quad[1][1]) / 2
        draw.line([(cx, ly + 6), (tx, ty)], fill=(150, 150, 160), width=1)
        draw.ellipse([tx - 4, ty - 4, tx + 4, ty + 4], fill=(220, 220, 230))

    # the picture GT_ANAGLYPH builds draw
    result = Image.frombytes("RGB", (width, height), hp.anaglyph(width, height, pixels, depths, args.mode))
    result = result.resize((lw, lh), Image.NEAREST)
    rx, ry = view_w + 30, 110 + (view_h - lh) // 2
    canvas.paste(result, (rx, ry))
    draw.text((rx, ry - 30), f"Red/cyan output, {args.mode} mode", font=label_font, fill=(240, 240, 240))
    draw.text((rx, ry + lh + 10), "Red lens over the left eye", font=small_font, fill=(190, 190, 200))
    canvas.convert("RGB").save(args.output, optimize=True)


if __name__ == "__main__":
    sys.exit(main())
