# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: Apache-2.0

"""
Regression tests for ``Window.global_areas`` (top bar / status bar).

Covers the RNA exposure and path resolution added so scripts can reach global
areas that are owned by the window rather than ``Screen.areas``.

# ./blender.bin --background --factory-startup --python tests/python/bl_pyapi_window_global_areas.py
"""

import unittest

import bpy


class TestWindowGlobalAreas(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=False)

    def test_global_areas_expose_topbar_and_statusbar(self):
        win = bpy.context.window
        self.assertIsNotNone(win)
        self.assertTrue(hasattr(win, "global_areas"))

        types = [area.type for area in win.global_areas]
        self.assertIn('TOPBAR', types)
        self.assertIn('STATUSBAR', types)
        self.assertEqual(len(win.global_areas), 2)

        screen_types = {area.type for area in win.screen.areas}
        self.assertNotIn('TOPBAR', screen_types)
        self.assertNotIn('STATUSBAR', screen_types)

    def test_global_area_and_space_rna_paths(self):
        win = bpy.context.window
        for index, area in enumerate(win.global_areas):
            self.assertEqual(area.path_from_id(), f"windows[0].global_areas[{index}]")
            space = area.spaces.active
            self.assertIsNotNone(space)
            self.assertEqual(
                space.path_from_id(),
                f"windows[0].global_areas[{index}].spaces[0]",
            )

    def test_global_areas_support_tag_redraw(self):
        # Theme / status-bar scripts need to force redraws on global areas.
        win = bpy.context.window
        for area in win.global_areas:
            area.tag_redraw()


if __name__ == "__main__":
    import sys
    sys.argv = [__file__] + (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    unittest.main()
