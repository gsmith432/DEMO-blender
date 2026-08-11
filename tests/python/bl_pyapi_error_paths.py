# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: Apache-2.0

# Regression coverage for production-only Python API safety fixes (mostly !161562)
# that previously mutated state after raising, corrupted arguments, or swapped keywords.
#
# ./blender.bin --background --factory-startup --python tests/python/bl_pyapi_error_paths.py -- --verbose

__all__ = (
    "main",
)

import tempfile
import unittest
from pathlib import Path

import bmesh
import bpy


class TestBMeshLayerRemoveMismatch(unittest.TestCase):
    """layers.remove() must raise and leave layers intact on type/htype mismatch.

    Before the !161562 fix, remove() set ValueError then still freed a layer by
    index — deleting the wrong layer and finishing with SystemError.
    """

    def setUp(self):
        self.bm = bmesh.new()
        v0 = self.bm.verts.new((0.0, 0.0, 0.0))
        v1 = self.bm.verts.new((1.0, 0.0, 0.0))
        v2 = self.bm.verts.new((0.0, 1.0, 0.0))
        self.bm.faces.new((v0, v1, v2))
        self.vert_float = self.bm.verts.layers.float.new("VF")
        self.vert_int = self.bm.verts.layers.int.new("VI")
        self.face_float = self.bm.faces.layers.float.new("FF")

    def tearDown(self):
        self.bm.free()

    def test_remove_type_mismatch_preserves_layers(self):
        with self.assertRaisesRegex(ValueError, "not in layers"):
            self.bm.verts.layers.float.remove(self.vert_int)

        self.assertEqual([layer.name for layer in self.bm.verts.layers.float], ["VF"])
        self.assertEqual([layer.name for layer in self.bm.verts.layers.int], ["VI"])

    def test_remove_htype_mismatch_preserves_layers(self):
        with self.assertRaisesRegex(ValueError, "not in layers"):
            self.bm.verts.layers.float.remove(self.face_float)

        self.assertEqual([layer.name for layer in self.bm.verts.layers.float], ["VF"])
        self.assertEqual([layer.name for layer in self.bm.faces.layers.float], ["FF"])

    def test_remove_matching_layer(self):
        self.bm.verts.layers.float.remove(self.vert_float)
        self.assertEqual([layer.name for layer in self.bm.verts.layers.float], [])
        self.assertEqual([layer.name for layer in self.bm.verts.layers.int], ["VI"])


class TestIDPropertyEnumUIDataErrors(unittest.TestCase):
    """Invalid id_properties_ui enum updates must TypeError without clobbering items.

    !161562 fixed leaks on parse failure / non-sequence `items`; these cases are the
    behavioral surface that must keep raising cleanly.
    """

    def setUp(self):
        self.obj = bpy.data.objects.new("IDPEnumProbe", None)
        bpy.context.collection.objects.link(self.obj)
        self.obj["enum_prop"] = 0
        self.ui = self.obj.id_properties_ui("enum_prop")
        self.ui.update(items=[
            ("TOMATOES", "Tomatoes", "Solanum lycopersicum"),
            ("CUCUMBERS", "Cucumbers", "Cucumis sativus"),
        ])

    def tearDown(self):
        bpy.data.objects.remove(self.obj, do_unlink=True)

    def test_non_sequence_items_raises(self):
        with self.assertRaisesRegex(TypeError, "sequence of tuples"):
            self.ui.update(items=42)
        items = self.ui.as_dict()["items"]
        self.assertEqual(items[0][0], "TOMATOES")
        self.assertEqual(items[1][0], "CUCUMBERS")

    def test_invalid_item_raises_and_keeps_previous(self):
        with self.assertRaisesRegex(TypeError, "tuple containing"):
            self.ui.update(items=[("OK", "Ok", "ok"), "not-a-tuple"])
        items = self.ui.as_dict()["items"]
        self.assertEqual(items[0][0], "TOMATOES")
        self.assertEqual(items[1][0], "CUCUMBERS")


class TestKeyframeDeleteOptions(unittest.TestCase):
    """keyframe_delete(options=...) must accept a set (not corrupt PySet_Type).

    !161562 used the wrong PyArg format (`O!s` vs `Os!`), writing into Python's set type.
    """

    def setUp(self):
        self.obj = bpy.data.objects.new("KeyframeProbe", None)
        bpy.context.collection.objects.link(self.obj)
        self.obj.location = (1.0, 2.0, 3.0)

    def tearDown(self):
        bpy.data.objects.remove(self.obj, do_unlink=True)

    def test_options_empty_set_deletes(self):
        self.assertTrue(self.obj.keyframe_insert("location", frame=1))
        self.assertTrue(self.obj.keyframe_delete("location", frame=1, options=set()))
        # Second delete should report nothing removed.
        self.assertFalse(self.obj.keyframe_delete("location", frame=1, options=set()))

    def test_options_wrong_type_raises(self):
        self.assertTrue(self.obj.keyframe_insert("location", frame=1))
        with self.assertRaises(TypeError):
            self.obj.keyframe_delete("location", frame=1, options=[])
        with self.assertRaises(TypeError):
            self.obj.keyframe_delete("location", frame=1, options="INSERTKEY_NEEDED")
        # Key still present after rejected calls.
        self.assertTrue(self.obj.keyframe_delete("location", frame=1, options=set()))


class TestLibrariesLoadSetFakeKeyword(unittest.TestCase):
    """libraries.load(set_fake=True) must set fake_user (not the recursive flag).

    !161562 swapped set_fake / recursive in the C keyword parse list.
    """

    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.blend_path = str(Path(self._tmpdir.name) / "lib_set_fake.blend")

        bpy.ops.wm.read_factory_settings(use_empty=True)
        mesh = bpy.data.meshes.new("LibMeshUnique")
        obj = bpy.data.objects.new("LibObjUnique", mesh)
        bpy.context.collection.objects.link(obj)
        bpy.ops.wm.save_as_mainfile(filepath=self.blend_path)
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def tearDown(self):
        self._tmpdir.cleanup()

    def test_set_fake_true_marks_fake_user(self):
        with bpy.data.libraries.load(
                self.blend_path, link=False, set_fake=True, recursive=False) as (data_from, data_to):
            self.assertIn("LibMeshUnique", data_from.meshes)
            data_to.meshes = ["LibMeshUnique"]

        mesh = bpy.data.meshes.get("LibMeshUnique")
        self.assertIsNotNone(mesh)
        self.assertTrue(mesh.use_fake_user)

    def test_set_fake_false_leaves_fake_user_off(self):
        with bpy.data.libraries.load(
                self.blend_path, link=False, set_fake=False, recursive=False) as (data_from, data_to):
            data_to.meshes = ["LibMeshUnique"]

        mesh = bpy.data.meshes.get("LibMeshUnique")
        self.assertIsNotNone(mesh)
        self.assertFalse(mesh.use_fake_user)


def main():
    import sys
    sys.argv = [__file__] + (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    unittest.main()


if __name__ == "__main__":
    main()
