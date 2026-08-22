# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: Apache-2.0

"""
Regression tests for VSE strip transform with off-center origins at reduced
output resolution (#161421 / ``4bf6b0461cb``).

``calc_strip_transform_matrix`` previously applied internal
``image_scale_factor`` about the user origin instead of the image center.
With a non-centered origin and ``resolution_percentage`` < 100, that moved
the strip incorrectly on the canvas.

These cases lock relative placement (centroid / canvas) so a regression
cannot silently reintroduce the offset at preview or final scale.

Usage:
  blender --background --factory-startup --python \\
    tests/python/bl_sequencer_origin_resolution.py -- --verbose
"""
__all__ = (
    "main",
)

import os
import sys
import tempfile
import unittest
from array import array

import bpy


def _red_centroid_normalized(image):
    """Return (cx, cy) of red pixels in 0..1 image space, or None if empty."""
    width, height = image.size
    buf = array('f', [0.0]) * (width * height * 4)
    image.pixels.foreach_get(buf)

    sx = sy = 0.0
    count = 0
    for y in range(height):
        row = y * width * 4
        for x in range(width):
            i = row + x * 4
            if buf[i] > 0.5:
                sx += x
                sy += y
                count += 1
    if count == 0:
        return None
    return (sx / count) / width, (sy / count) / height


def _render_color_strip(resolution_percentage, origin, scale=0.5, res=(200, 100)):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.sequence_editor_create()
    scene.render.resolution_x = res[0]
    scene.render.resolution_y = res[1]
    scene.render.resolution_percentage = resolution_percentage
    scene.render.image_settings.file_format = 'PNG'
    scene.render.use_sequencer = True
    scene.frame_set(1)

    strip = scene.sequence_editor.strips.new_effect(
        name="Color",
        type='COLOR',
        channel=1,
        frame_start=1,
        length=10,
    )
    strip.color = (1.0, 0.0, 0.0)
    strip.transform.origin = origin
    strip.transform.scale_x = scale
    strip.transform.scale_y = scale
    strip.transform.offset_x = 0.0
    strip.transform.offset_y = 0.0

    with tempfile.TemporaryDirectory() as tmp:
        scene.render.filepath = os.path.join(tmp, "frame")
        bpy.ops.render.render(write_still=True)
        files = os.listdir(tmp)
        assert files, "render wrote no output"
        image = bpy.data.images.load(os.path.join(tmp, files[0]))
        try:
            return image.size[:] + (_red_centroid_normalized(image),)
        finally:
            bpy.data.images.remove(image)


class TestSequencerOriginResolution(unittest.TestCase):
    """Off-center origins must keep the same relative placement at all scales."""

    # Integer pixel rounding at low percentages; keep tolerance tight enough to
    # catch the pre-fix offset error (often several percent of the canvas).
    _TOL = 0.04

    def test_center_origin_stable_across_resolution_percentage(self):
        for pct in (100, 50, 25):
            _w, _h, centroid = _render_color_strip(pct, (0.5, 0.5))
            self.assertIsNotNone(centroid, f"no red pixels at {pct}%")
            self.assertAlmostEqual(centroid[0], 0.5, delta=self._TOL)
            self.assertAlmostEqual(centroid[1], 0.5, delta=self._TOL)

    def test_corner_origins_stable_across_resolution_percentage(self):
        # scale=0.5 about a corner keeps the filled quadrant; centroid sits near
        # the quadrant center (0.25 / 0.75), independent of resolution %.
        cases = (
            ((0.0, 0.0), (0.25, 0.25)),
            ((1.0, 1.0), (0.75, 0.75)),
            ((0.0, 1.0), (0.25, 0.75)),
            ((1.0, 0.0), (0.75, 0.25)),
        )
        for origin, expected in cases:
            centroids = []
            for pct in (100, 50, 25):
                _w, _h, centroid = _render_color_strip(pct, origin)
                self.assertIsNotNone(
                    centroid,
                    f"no red pixels at {pct}% origin={origin}",
                )
                self.assertAlmostEqual(
                    centroid[0],
                    expected[0],
                    delta=self._TOL,
                    msg=f"pct={pct} origin={origin} x",
                )
                self.assertAlmostEqual(
                    centroid[1],
                    expected[1],
                    delta=self._TOL,
                    msg=f"pct={pct} origin={origin} y",
                )
                centroids.append(centroid)

            # Cross-percentage agreement (the actual #161421 regression signal).
            ref = centroids[0]
            for centroid in centroids[1:]:
                self.assertAlmostEqual(centroid[0], ref[0], delta=self._TOL)
                self.assertAlmostEqual(centroid[1], ref[1], delta=self._TOL)


def main():
    argv = [sys.argv[0]]
    if "--" in sys.argv:
        argv += sys.argv[sys.argv.index("--") + 1:]
    unittest.main(argv=argv)


if __name__ == "__main__":
    main()
