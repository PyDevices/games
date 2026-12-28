"""Crop a window capture to the native menu area, using its solid sky margin."""

import sys

from PIL import Image, ImageChops

path, size = sys.argv[1:]
width, height = map(int, size.split("x"))
with Image.open(path) as capture:
    pixels = capture.convert("RGB")
r, g, b = (
    band.point(lambda value: 255 if value == sky else 0)
    for band, sky in zip(pixels.split(), (8, 16, 49))
)
bounds = ImageChops.multiply(r, ImageChops.multiply(g, b)).getbbox()
assert bounds, "The capture has no menu background"
left, top, right, bottom = bounds
# On native Windows, the frame edge can cover the first column of the client.
assert width - 1 <= right - left <= width and bottom - top == height, (path, bounds, size)
pixels.crop((right - width, top, right, bottom)).save(path)
