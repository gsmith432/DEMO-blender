# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: Apache-2.0

"""Regression tests for RegionView3D.view_camera_roll.

Covers the camera-view roll RNA added for Grease Pencil canvas workflows
(``5b5b250825d`` / ``909bda1d671``): get/set, range clamping, and persistence
when leaving and re-entering camera view.

# ./blender.bin --background --factory-startup --python tests/python/bl_pyapi_view_camera_roll.py
"""

import unittest

import bpy


def _region_view3d():
    for area in bpy.context.window.screen.areas:
        if area.type == 'VIEW_3D':
            return area.spaces.active.region_3d
    raise RuntimeError("No VIEW_3D area in factory startup")


class ViewCameraRollTest(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=False)
        self.rv3d = _region_view3d()
        self.rv3d.view_perspective = 'CAMERA'
        self.rv3d.view_camera_roll = 0.0

    def test_get_set_in_camera_view(self):
        self.rv3d.view_camera_roll = 0.75
        self.assertAlmostEqual(self.rv3d.view_camera_roll, 0.75, places=5)

        self.rv3d.view_camera_roll = -0.5
        self.assertAlmostEqual(self.rv3d.view_camera_roll, -0.5, places=5)

    def test_clamped_to_pi_range(self):
        prop = self.rv3d.bl_rna.properties['view_camera_roll']
        self.assertAlmostEqual(prop.hard_min, -3.1415927, places=5)
        self.assertAlmostEqual(prop.hard_max, 3.1415927, places=5)

        # Values outside [-pi, pi] must clamp rather than wrap or store out-of-range.
        self.rv3d.view_camera_roll = 10.0
        self.assertLessEqual(self.rv3d.view_camera_roll, prop.hard_max + 1e-5)
        self.rv3d.view_camera_roll = -10.0
        self.assertGreaterEqual(self.rv3d.view_camera_roll, prop.hard_min - 1e-5)

    def test_persists_across_camera_enter_leave(self):
        """Roll must survive leaving camera view and be restored on re-enter.

        Regression for the follow-up that kept camroll when navigating to/from
        camera view (previously roll was lost on exit / ignored by smooth-view).
        """
        self.rv3d.view_camera_roll = 0.7
        self.rv3d.view_perspective = 'PERSP'
        self.assertAlmostEqual(self.rv3d.view_camera_roll, 0.7, places=5)

        self.rv3d.view_perspective = 'CAMERA'
        self.assertAlmostEqual(self.rv3d.view_camera_roll, 0.7, places=5)

        self.rv3d.view_perspective = 'ORTHO'
        self.rv3d.view_camera_roll = -0.25
        self.rv3d.view_perspective = 'CAMERA'
        self.assertAlmostEqual(self.rv3d.view_camera_roll, -0.25, places=5)


if __name__ == '__main__':
    import sys
    sys.argv = [__file__] + (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    unittest.main()
