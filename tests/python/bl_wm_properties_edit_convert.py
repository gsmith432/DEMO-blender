# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Regression tests for custom-property type conversion (#161438).

``wm.properties_edit`` used to raise when converting a non-numeric string
(or other non-convertible value) to a numeric type. The conversion helpers
must fall back to typed defaults instead of calling ``int("hello")``.

Usage:
  blender --background --factory-startup --python \\
    tests/python/bl_wm_properties_edit_convert.py
"""
__all__ = (
    "main",
)

import sys
import unittest

import bpy
from bl_operators.wm import WM_OT_properties_edit as PropertiesEdit


class TestPropertiesEditConvert(unittest.TestCase):
    def setUp(self):
        self.obj = bpy.data.objects.new("PropConvertTarget", None)
        bpy.context.collection.objects.link(self.obj)

    def tearDown(self):
        bpy.data.objects.remove(self.obj, do_unlink=True)

    def test_non_numeric_string_to_single_numeric_defaults(self):
        # #161438: int("hello") used to raise ValueError during type change.
        self.assertEqual(PropertiesEdit._convert_new_value_single("hello", int), 0)
        self.assertEqual(PropertiesEdit._convert_new_value_single("hello", float), 0.0)
        self.assertEqual(PropertiesEdit._convert_new_value_single("hello", bool), False)

    def test_non_numeric_string_to_numeric_array_defaults(self):
        self.assertEqual(PropertiesEdit._convert_new_value_array("hello", int, 3), [0, 0, 0])
        self.assertEqual(PropertiesEdit._convert_new_value_array("world", float, 2), [0.0, 0.0])
        self.assertEqual(PropertiesEdit._convert_new_value_array("x", bool, 4), [False, False, False, False])

    def test_group_none_and_datablock_to_numeric_defaults(self):
        self.obj["group"] = {"nested": 1}
        self.obj["none"] = None
        mesh = bpy.data.meshes.new("PropConvertMesh")
        self.obj["block"] = mesh
        try:
            self.assertEqual(PropertiesEdit._convert_new_value_single(self.obj["group"], int), 0)
            self.assertEqual(PropertiesEdit._convert_new_value_single(self.obj["none"], float), 0.0)
            self.assertEqual(PropertiesEdit._convert_new_value_single(self.obj["block"], int), 0)
            self.assertEqual(
                PropertiesEdit._convert_new_value_array(self.obj["group"], int, 3),
                [0, 0, 0],
            )
        finally:
            del self.obj["block"]
            bpy.data.meshes.remove(mesh)

    def test_numeric_conversions_still_preserve_values(self):
        self.assertEqual(PropertiesEdit._convert_new_value_single(5, float), 5.0)
        self.assertEqual(PropertiesEdit._convert_new_value_single([3, 4], int), 3)
        self.assertEqual(PropertiesEdit._convert_new_value_array(7, int, 3), [7, 7, 7])
        self.assertEqual(PropertiesEdit._convert_new_value_array([1.5, 2.5], int, 3), [1, 2, 0])


def main():
    argv = [sys.argv[0]]
    if "--" in sys.argv:
        argv += sys.argv[sys.argv.index("--") + 1:]
    unittest.main(argv=argv)


if __name__ == "__main__":
    main()
