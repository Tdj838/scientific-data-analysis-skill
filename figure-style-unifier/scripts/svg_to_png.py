#!/usr/bin/env python3
"""Rasterize an SVG to PNG using the first available local renderer.

Tries, in order: rsvg-convert, ImageMagick `convert`, Inkscape, cairosvg
(Python), Playwright (Chromium). Writes the PNG next to the SVG, or reports a
clear failure so the caller can record it honestly in result.json.

Exit: 0 success, 1 no renderer available, 2 input missing.
"""
import os
import shutil
import subprocess
import sys


def which(name):
    return shutil.which(name)


def run(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, errors="replace",
                           timeout=180)
        return r.returncode == 0 and os.path.exists(cmd[-1])
    except Exception:  # noqa: BLE001
        return False


def main():
    if len(sys.argv) != 3:
        print("usage: svg_to_png.py INPUT.svg OUTPUT.png", file=sys.stderr)
        return 2
    svg, png = sys.argv[1], sys.argv[2]
    if not os.path.exists(svg):
        print("input missing: %s" % svg, file=sys.stderr)
        return 2
    width = 1600

    attempts = []
    if which("rsvg-convert"):
        attempts.append(["rsvg-convert", "-w", str(width), svg, "-o", png])
    if which("convert") or which("magick"):
        magick = which("magick") or which("convert")
        attempts.append([magick, "-density", "192", svg, png])
    if which("inkscape"):
        attempts.append(["inkscape", svg, "--export-filename=" + png,
                         "--export-width=" + str(width)])

    for cmd in attempts:
        if run(cmd):
            print("rendered via %s -> %s" % (os.path.basename(cmd[0]), png))
            return 0

    # Python-based renderers
    try:
        import cairosvg  # noqa: F401
        cairosvg.svg2png(url=svg, write_to=png, output_width=width)
        print("rendered via cairosvg -> %s" % png)
        return 0
    except Exception:  # noqa: BLE001
        pass

    try:
        from playwright.sync_api import sync_playwright  # noqa: F401
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(viewport={"width": width, "height": width})
            pg.goto("file://" + os.path.abspath(svg))
            el = pg.query_selector("svg")
            if el is not None:
                el.screenshot(path=png)
                b.close()
                print("rendered via playwright -> %s" % png)
                return 0
            b.close()
    except Exception:  # noqa: BLE001
        pass

    print("no SVG renderer available (rsvg-convert/convert/inkscape/cairosvg/"
          "playwright); record PNG as missing in uncertainty", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
