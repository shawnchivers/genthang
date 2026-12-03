#!/usr/bin/env python3
"""Render a testbench frame (PPM) the way src/framebuffer_sync.sv shows it on HDMI.

The Verilator testbenches stop at the Genesis video output, so scanlines and
composite blending (applied in the HDMI scaler) never appear in their frames.
This script repeats that arithmetic on a dumped frame: nearest-neighbour scaling
by whole numbers as on HDMI in TV mode (3 lines per Genesis line; 320-wide 3x, 256-wide
and the menu 4x), the nonlinear Genesis DAC table, the
left-neighbour blend and the scanline dimming of the last of each source line's
three screen lines. The output is the picture itself, without the 720p frame's bars. The VDP transparency flag is not in a frame dump, so the adaptive blend
mode cannot be previewed.

With --anaglyph it first applies the GT_ANAGLYPH=1 build's 3D write path (the
framebuffer write port in framebuffer_sync.sv) using the VDP layer map that the
reference testbench dumps next to each frame (frameNNNN.depth.pgm).

usage: hdmi_preview.py in.ppm out.png [--scanlines 0|1|2] [--blend] [--no-scale] [--overlay]
                       [--crop X,Y,W,H] [--anaglyph color|half] [--depth in.depth.pgm]
       --scanlines 1 = 25% dimming, 2 = 50% (the menu's Scanlines setting)
       --anaglyph   red/cyan 3D, the menu's 3D (red/cyan) setting on GT_ANAGLYPH=1 builds
       --crop       keep only this rectangle of the scaled picture (to zoom in on detail)
       --overlay    menu overlay dump (overlay_*.ppm): scale only, the board draws it
                    without the DAC table, blend or scanlines
"""
import argparse
import struct
import sys
import zlib

LINE_REPEAT = 3


def column_repeat(width):
    """Screen pixels per Genesis pixel in TV mode: 320-wide 3x, 256-wide (and the menu) 4x."""
    return 3 if width >= 320 else 4
DAC_LEVELS = (0, 27, 49, 71, 87, 103, 119, 130, 146, 157, 174, 190, 206, 228, 255, 255)


def read_ppm(path):
    with open(path, "rb") as f:
        data = f.read()
    fields, pos = [], 0
    while len(fields) < 4:
        while data[pos:pos + 1].isspace():
            pos += 1
        end = pos
        while not data[end:end + 1].isspace():
            end += 1
        fields.append(data[pos:end])
        pos = end
    assert fields[0] == b"P6" and fields[3] == b"255", "expected a binary 8-bit PPM"
    width, height = int(fields[1]), int(fields[2])
    return width, height, data[pos + 1:pos + 1 + width * height * 3]


def read_pgm(path):
    with open(path, "rb") as f:
        data = f.read()
    fields, pos = [], 0
    while len(fields) < 4:
        while data[pos:pos + 1].isspace():
            pos += 1
        end = pos
        while not data[end:end + 1].isspace():
            end += 1
        fields.append(data[pos:end])
        pos = end
    assert fields[0] == b"P5", "expected a binary PGM"
    width, height = int(fields[1]), int(fields[2])
    return width, height, data[pos + 1:pos + 1 + width * height]


# Depth planes of the GT_ANAGLYPH write path: VDP layer 0-1 (backdrop, plane B low) far,
# 2 (plane A low) middle, 3-6 (sprites, high-priority layers) screen. Each eye sees the
# far plane shifted 2 pixels and the middle plane 1 pixel; outside the line nothing matches.
FAR, MIDDLE, SCREEN, NO_PIXEL = 0, 1, 2, 3


def plane(depth):
    return FAR if depth <= 1 else MIDDLE if depth == 2 else SCREEN


def anaglyph(width, height, pixels, depths, mode):
    """Repeat framebuffer_sync.sv's write_3d block on a frame (4-bit channels in the top nibble)."""
    out = bytearray(pixels)
    for y in range(height):
        planes = [plane(depths[y * width + x]) for x in range(width)]

        def at(x):
            return planes[x] if 0 <= x < width else NO_PIXEL

        def color(x):
            return pixels[(y * width + x) * 3:(y * width + x) * 3 + 3]

        for x in range(width):
            if at(x) == SCREEN:
                left = right = color(x)
            else:
                left = color(x + 1) if at(x + 1) == MIDDLE else color(x + 2) if at(x + 2) == FAR else color(x)
                right = color(x - 1) if at(x - 1) == MIDDLE else color(x - 2) if at(x - 2) == FAR else color(x)
            if mode == "half":
                r, g, b = (v >> 4 for v in left)
                red = ((r + 2 * g + b) >> 2) << 4
            else:
                red = left[0]
            out[(y * width + x) * 3:(y * width + x) * 3 + 3] = bytes((red, right[1], right[2]))
    return bytes(out)


def crop(rgb, size, rect):
    pw, ph = size
    x, y, w, h = rect
    assert 0 <= x and 0 <= y and x + w <= pw and y + h <= ph, "crop outside the picture"
    rows = [rgb[((y + r) * pw + x) * 3:((y + r) * pw + x + w) * 3] for r in range(h)]
    return w, h, b"".join(rows)


def write_png(path, width, height, rgb):
    rows = b"".join(b"\x00" + rgb[y * width * 3:(y + 1) * width * 3] for y in range(height))

    def chunk(kind, body):
        crc = zlib.crc32(kind + body) & 0xFFFFFFFF
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", crc)

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(rows, 9)))
        f.write(chunk(b"IEND", b""))


def channel(a, b, blend, dim):
    """chan() from framebuffer_sync.sv; a, b are 4-bit values (this pixel, left pixel)."""
    da, db = DAC_LEVELS[a], DAC_LEVELS[b]
    v = ((da + db) if blend else (da << 1)) >> 1
    if dim == 1:
        return v - (v >> 2)
    if dim == 2:
        return v >> 1
    return v


def render(width, height, pixels, scanlines, blend):
    hx = column_repeat(width)
    out = bytearray()
    for row in range(height * LINE_REPEAT):
        src_y = row // LINE_REPEAT
        dim = scanlines if row % LINE_REPEAT == LINE_REPEAT - 1 else 0
        line = bytearray()
        for col in range(width * hx):
            src_x = col // hx
            left_x = max(src_x - 1, 0)
            here = (src_y * width + src_x) * 3
            left = (src_y * width + left_x) * 3
            for c in range(3):
                line.append(channel(pixels[here + c] >> 4, pixels[left + c] >> 4, blend, dim))
        out += line
    return bytes(out)


def render_overlay(width, height, pixels):
    hx = column_repeat(width)
    out = bytearray()
    for row in range(height * LINE_REPEAT):
        src_y = row // LINE_REPEAT
        for col in range(width * hx):
            here = (src_y * width + col // hx) * 3
            out += pixels[here:here + 3]
    return bytes(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--scanlines", type=int, choices=(0, 1, 2), default=0)
    ap.add_argument("--blend", action="store_true")
    ap.add_argument("--no-scale", action="store_true", help="write the frame at its native size")
    ap.add_argument("--overlay", action="store_true", help="input is a menu overlay dump")
    ap.add_argument("--crop", type=lambda s: tuple(int(v) for v in s.split(",")),
                    help="X,Y,W,H in scaled-picture pixels")
    ap.add_argument("--anaglyph", choices=("color", "half"),
                    help="red/cyan 3D as GT_ANAGLYPH=1 builds draw it (replaces scanlines)")
    ap.add_argument("--depth", help="VDP layer map (default: the input name with .depth.pgm)")
    args = ap.parse_args()
    if args.anaglyph and args.scanlines:
        ap.error("GT_ANAGLYPH=1 builds have no scanlines")

    width, height, pixels = read_ppm(args.input)
    if args.anaglyph:
        depth_path = args.depth or args.input.rsplit(".", 1)[0] + ".depth.pgm"
        dw, dh, depths = read_pgm(depth_path)
        assert (dw, dh) == (width, height), "layer map does not match the frame size"
        pixels = anaglyph(width, height, pixels, depths, args.anaglyph)
    if args.no_scale:
        write_png(args.output, width, height, pixels)
    else:
        if args.overlay:
            image = render_overlay(width, height, pixels)
        else:
            image = render(width, height, pixels, args.scanlines, args.blend)
        out_w, out_h = width * column_repeat(width), height * LINE_REPEAT
        if args.crop:
            out_w, out_h, image = crop(image, (out_w, out_h), args.crop)
        write_png(args.output, out_w, out_h, image)


if __name__ == "__main__":
    sys.exit(main())
