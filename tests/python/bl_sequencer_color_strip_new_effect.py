# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Regression tests for Color strip dimensions via ``strips.new_effect`` (#161468).

The RNA ``new_effect`` path previously left ``SolidColorVars`` width/height at
zero, unlike the sequencer add-effect operator. Scripts that create COLOR
strips then got empty/incorrect image bounds.

Usage:
  blender --background --factory-startup --python \\
    tests/python/bl_sequencer_color_strip_new_effect.py
"""
__all__ = (
    "main",
)

import sys
import unittest

import bpy


class TestColorStripNewEffect(unittest.TestCase):
    def setUp(self):
        bpy.context.scene.sequence_editor_create()
        self.scene = bpy.context.scene
        self.strips = self.scene.sequence_editor.strips

    def tearDown(self):
        self.scene.sequence_editor_clear()

    def test_color_strip_inherits_scene_resolution(self):
        self.scene.render.resolution_x = 1280
        self.scene.render.resolution_y = 720

        strip = self.strips.new_effect(
            name="Color",
            type='COLOR',
            channel=1,
            frame_start=1,
            length=10,
        )

        self.assertEqual(strip.type, 'COLOR')
        self.assertEqual(strip.width, 1280)
        self.assertEqual(strip.height, 720)

    def test_color_strip_uses_current_scene_resolution(self):
        # A second strip after a resolution change must pick up the new size.
        self.scene.render.resolution_x = 640
        self.scene.render.resolution_y = 360
        first = self.strips.new_effect(
            name="ColorA",
            type='COLOR',
            channel=1,
            frame_start=1,
            length=5,
        )
        self.assertEqual((first.width, first.height), (640, 360))

        self.scene.render.resolution_x = 1920
        self.scene.render.resolution_y = 1080
        second = self.strips.new_effect(
            name="ColorB",
            type='COLOR',
            channel=2,
            frame_start=1,
            length=5,
        )
        self.assertEqual((second.width, second.height), (1920, 1080))
        # Existing strips keep their original dimensions.
        self.assertEqual((first.width, first.height), (640, 360))


def main():
    argv = [sys.argv[0]]
    if "--" in sys.argv:
        argv += sys.argv[sys.argv.index("--") + 1:]
    unittest.main(argv=argv)


if __name__ == "__main__":
    main()
