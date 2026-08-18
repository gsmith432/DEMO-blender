# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: Apache-2.0

"""Regression: enter Edit Mode on library-override objects (#161329).

``8d0b447660b`` stopped treating ``ID_IS_OVERRIDE_LIBRARY(ob)`` as an automatic
block for edit mode. Override *objects* with local, non-override object data
must be editable; linked object data (and linked objects without an override)
must still be rejected.

# ./blender.bin --background --factory-startup \\
#   --python tests/python/bl_liboverride_edit_mode.py -- --verbose
"""

__all__ = (
    "main",
)

import pathlib
import sys
import tempfile
import unittest

import bmesh
import bpy


def _write_mesh_library(path: pathlib.Path) -> None:
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)

    mesh = bpy.data.meshes.new("LibMesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("LibObj", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.ops.wm.save_as_mainfile(filepath=str(path), check_existing=False, compress=False)


def _link_object(lib_path: pathlib.Path) -> bpy.types.Object:
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
    bpy.ops.wm.link(directory=str(lib_path / "Object"), filename="LibObj")
    return bpy.data.objects["LibObj"]


def _activate(obj: bpy.types.Object) -> None:
    # Name lookup is insufficient: a linked original and its override can share
    # the same ``name`` while remaining distinct IDs.
    collection = bpy.context.scene.collection
    already_linked = any(
        existing.as_pointer() == obj.as_pointer() for existing in collection.objects)
    if not already_linked:
        collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


class LibOverrideEditModeTest(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory(prefix="bl_liboverride_edit_mode_")
        self.lib_path = pathlib.Path(self._tmpdir.name) / "lib.blend"
        _write_mesh_library(self.lib_path)

    def tearDown(self):
        self._tmpdir.cleanup()

    def test_override_with_local_mesh_enters_edit_mode(self):
        """Object override + local mesh data must enter Edit Mode (#161329)."""
        linked = _link_object(self.lib_path)
        override = linked.override_create()
        _activate(override)

        self.assertIsNotNone(override.override_library)
        self.assertIsNotNone(override.data.library)

        # Keep the object override, but give it editable local mesh data.
        override.data = override.data.copy()
        self.assertIsNone(override.data.library)
        self.assertIsNone(override.data.override_library)
        self.assertIsNotNone(override.override_library)

        result = bpy.ops.object.mode_set(mode='EDIT')
        self.assertEqual(result, {'FINISHED'})
        self.assertEqual(override.mode, 'EDIT')
        self.assertEqual(bpy.context.mode, 'EDIT_MESH')

        # Prove edit mode is fully usable (not just mode flag flipped).
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.subdivide(number_cuts=1)

        bpy.ops.object.mode_set(mode='OBJECT')
        self.assertEqual(override.mode, 'OBJECT')
        # Cube starts with 8 verts; one cut adds midpoints on every edge.
        self.assertGreater(len(override.data.vertices), 8)

    def test_override_with_linked_mesh_cannot_enter_edit_mode(self):
        """Object override still cannot edit when mesh data remains linked."""
        linked = _link_object(self.lib_path)
        override = linked.override_create()
        _activate(override)

        self.assertIsNotNone(override.override_library)
        self.assertIsNotNone(override.data.library)

        with self.assertRaises(RuntimeError):
            bpy.ops.object.mode_set(mode='EDIT')
        self.assertEqual(override.mode, 'OBJECT')

    def test_linked_object_without_override_cannot_enter_edit_mode(self):
        """Plain linked objects remain non-editable."""
        linked = _link_object(self.lib_path)
        _activate(linked)

        self.assertIsNotNone(linked.library)
        self.assertIsNone(linked.override_library)

        with self.assertRaises(RuntimeError):
            bpy.ops.object.mode_set(mode='EDIT')
        self.assertEqual(linked.mode, 'OBJECT')


def main():
    import argparse

    argv = [sys.argv[0]]
    if "--" in sys.argv:
        argv.extend(sys.argv[sys.argv.index("--") + 1:])

    parser = argparse.ArgumentParser()
    parser.add_argument("--verbose", action="store_true")
    args, remaining = parser.parse_known_args(argv[1:])

    unittest_args = [argv[0], *remaining]
    if args.verbose:
        unittest_args.insert(1, "-v")
    unittest.main(argv=unittest_args, exit=True)


if __name__ == "__main__":
    main()
