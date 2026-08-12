# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: Apache-2.0

"""Regression tests for Object.instance_collection cycle prevention (#159295).

The RNA setter must refuse collections that already contain the object
(directly or via nested/instanced collections), and must not crash when the
object previously had no instance collection (null ``id_us_min`` path).

# ./blender.bin --background --factory-startup --python \\
#     tests/python/bl_object_instance_collection_cycle.py
"""

import unittest

import bpy


class InstanceCollectionCycleTest(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def test_rejects_direct_cycle(self):
        col = bpy.data.collections.new("InstCol")
        bpy.context.scene.collection.children.link(col)

        empty = bpy.data.objects.new("Empty", None)
        col.objects.link(empty)
        empty.instance_type = 'COLLECTION'

        empty.instance_collection = col
        self.assertIsNone(
            empty.instance_collection,
            "Direct self-instance must be rejected without creating a cycle",
        )

    def test_rejects_indirect_nested_cycle(self):
        outer = bpy.data.collections.new("Outer")
        inner = bpy.data.collections.new("Inner")
        bpy.context.scene.collection.children.link(outer)
        outer.children.link(inner)

        empty = bpy.data.objects.new("Empty", None)
        inner.objects.link(empty)
        empty.instance_type = 'COLLECTION'

        # Object lives under Outer via Inner; instancing Outer would recurse.
        empty.instance_collection = outer
        self.assertIsNone(
            empty.instance_collection,
            "Indirect membership must be detected (recursive/instanced check)",
        )

    def test_assign_from_null_instance_collection(self):
        """Assigning a valid collection when none was set must not crash.

        Pre-fix ``id_us_min(&ob->instance_collection->id)`` dereferenced null.
        """
        target = bpy.data.collections.new("Target")
        bpy.context.scene.collection.children.link(target)

        empty = bpy.data.objects.new("Empty", None)
        bpy.context.scene.collection.objects.link(empty)
        empty.instance_type = 'COLLECTION'
        self.assertIsNone(empty.instance_collection)

        empty.instance_collection = target
        self.assertEqual(empty.instance_collection, target)

    def test_valid_instance_outside_collection(self):
        col = bpy.data.collections.new("InstCol")
        bpy.context.scene.collection.children.link(col)

        # Extra object only inside the collection (not the instancer).
        mesh = bpy.data.meshes.new("Mesh")
        child = bpy.data.objects.new("Child", mesh)
        col.objects.link(child)

        empty = bpy.data.objects.new("Empty", None)
        bpy.context.scene.collection.objects.link(empty)
        empty.instance_type = 'COLLECTION'
        empty.instance_collection = col
        self.assertEqual(empty.instance_collection, col)


if __name__ == '__main__':
    import sys
    sys.argv = [__file__] + (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    unittest.main()
