#!/usr/bin/env python3
"""Setzt drei Screenshots (Hell, Dunkel, Gruvbox) nebeneinander zu screenshots/designs.png zusammen.

Aufruf: python3 tools/designs.py <hell.png> <dunkel.png> <gruvbox.png> <ziel.png>
"""

import sys

import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf  # noqa: E402

GAP, WIDTH = 16, 700
srcs = [GdkPixbuf.Pixbuf.new_from_file(p) for p in sys.argv[1:4]]
height = round(srcs[0].get_height() * WIDTH / srcs[0].get_width())
out = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, 3 * WIDTH + 2 * GAP, height)
out.fill(0x00000000)
for i, pb in enumerate(srcs):
    pb.scale_simple(WIDTH, height, GdkPixbuf.InterpType.HYPER).copy_area(0, 0, WIDTH, height, out, i * (WIDTH + GAP), 0)
out.savev(sys.argv[4], "png", [], [])
