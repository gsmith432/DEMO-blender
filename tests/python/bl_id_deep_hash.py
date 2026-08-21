# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: Apache-2.0

"""Regression tests for ``ID.deep_hash`` RNA bytestring access.

Covers the read-only ``deep_hash`` property added in ``33fc0eb202f``. The initial
RNA wiring used generated ``string_sdna`` accessors (``strlen``/``strcpy``) on a
fixed 16-byte binary ``IDHash``, which asserts or truncates for real packed
hashes. Custom get/length funcs must return the full digest (or empty for local
IDs).

# ./blender.bin --background --factory-startup --python tests/python/bl_id_deep_hash.py
"""

import os
import tempfile
import unittest

import bpy


class IDDeepHashTest(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)

    def test_local_id_has_empty_deep_hash(self):
        mesh = bpy.data.meshes.new("LocalMesh")
        obj = bpy.data.objects.new("LocalObj", mesh)

        self.assertEqual(mesh.deep_hash, b"")
        self.assertEqual(obj.deep_hash, b"")
        self.assertFalse(mesh.is_linked_packed)
        self.assertFalse(obj.is_linked_packed)

    def test_packed_linked_id_deep_hash_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            lib_path = os.path.join(tmp, "lib.blend")
            work_path = os.path.join(tmp, "work.blend")

            mesh = bpy.data.meshes.new("LibMesh")
            # Non-trivial geometry so the content hash is clearly non-null.
            mesh.vertices.add(3)
            mesh.vertices[0].co = (0.0, 0.0, 0.0)
            mesh.vertices[1].co = (1.0, 0.0, 0.0)
            mesh.vertices[2].co = (0.0, 1.0, 0.0)
            obj = bpy.data.objects.new("LibMesh", mesh)
            bpy.context.scene.collection.objects.link(obj)
            bpy.ops.wm.save_as_mainfile(filepath=lib_path, check_existing=False)

            bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
            bpy.ops.wm.link(
                directory=os.path.join(lib_path, "Object") + os.sep,
                filename="LibMesh",
                instance_object_data=False,
            )

            linked_obj = bpy.data.objects["LibMesh"]
            self.assertIsNotNone(linked_obj.library)
            # Linked (not yet packed) IDs keep a null deep hash.
            self.assertEqual(linked_obj.deep_hash, b"")
            self.assertEqual(linked_obj.data.deep_hash, b"")

            packed_obj = bpy.data.pack_linked_ids_hierarchy(linked_obj)
            bpy.context.scene.collection.objects.link(packed_obj)

            self.assertTrue(packed_obj.is_linked_packed)
            self.assertTrue(packed_obj.data.is_linked_packed)

            packed_hash = packed_obj.deep_hash
            packed_mesh_hash = packed_obj.data.deep_hash

            self.assertIsInstance(packed_hash, bytes)
            self.assertEqual(len(packed_hash), 16)
            self.assertNotEqual(packed_hash, b"")
            self.assertEqual(len(packed_mesh_hash), 16)
            self.assertNotEqual(packed_mesh_hash, b"")
            # Object and mesh digests cover different ID graphs.
            self.assertNotEqual(packed_hash, packed_mesh_hash)

            bpy.ops.wm.save_as_mainfile(filepath=work_path, check_existing=False)
            bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
            bpy.ops.wm.open_mainfile(filepath=work_path, load_ui=False)

            reloaded = next(ob for ob in bpy.data.objects if ob.is_linked_packed)
            self.assertEqual(reloaded.deep_hash, packed_hash)
            self.assertEqual(reloaded.data.deep_hash, packed_mesh_hash)

    def test_identical_packed_hierarchies_share_deep_hash(self):
        """Packing the same linked hierarchy twice must yield the same digest."""
        with tempfile.TemporaryDirectory() as tmp:
            lib_path = os.path.join(tmp, "lib.blend")

            mesh = bpy.data.meshes.new("LibMesh")
            mesh.vertices.add(2)
            mesh.vertices[0].co = (0.0, 0.0, 0.0)
            mesh.vertices[1].co = (0.0, 0.0, 1.0)
            obj = bpy.data.objects.new("LibMesh", mesh)
            bpy.context.scene.collection.objects.link(obj)
            bpy.ops.wm.save_as_mainfile(filepath=lib_path, check_existing=False)

            hashes = []
            for _ in range(2):
                bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
                bpy.ops.wm.link(
                    directory=os.path.join(lib_path, "Object") + os.sep,
                    filename="LibMesh",
                    instance_object_data=False,
                )
                packed = bpy.data.pack_linked_ids_hierarchy(bpy.data.objects["LibMesh"])
                hashes.append((packed.deep_hash, packed.data.deep_hash))

            self.assertEqual(hashes[0][0], hashes[1][0])
            self.assertEqual(hashes[0][1], hashes[1][1])


if __name__ == "__main__":
    import sys

    sys.argv = [__file__] + (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    unittest.main()
