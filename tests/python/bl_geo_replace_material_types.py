# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Regression: Geometry Nodes Replace Material on non-mesh geometry types.

``08865ec5994`` extended Replace Material to Curves, Volume, and PointCloud
(Grease Pencil was already supported). Curves paths are covered separately;
these headless cases cover PointCloud, Volume, and Grease Pencil without the
LFS ``set_materials.blend`` fixture.

# ./blender.bin --background --factory-startup \\
#   --python tests/python/bl_geo_replace_material_types.py -- --verbose
"""

__all__ = (
    "main",
)

import unittest

import bpy


def _new_geometry_group(name: str) -> bpy.types.NodeTree:
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    return ng


def _attach_replace_material(
        obj: bpy.types.Object,
        group_name: str,
        mat_old: bpy.types.Material,
        mat_new: bpy.types.Material,
) -> None:
    ng = _new_geometry_group(group_name)
    n_in = ng.nodes.new("NodeGroupInput")
    n_out = ng.nodes.new("NodeGroupOutput")
    replace = ng.nodes.new("GeometryNodeReplaceMaterial")
    replace.inputs["Old"].default_value = mat_old
    replace.inputs["New"].default_value = mat_new
    ng.links.new(n_in.outputs[0], replace.inputs["Geometry"])
    ng.links.new(replace.outputs["Geometry"], n_out.inputs[0])
    modifier = obj.modifiers.new("GeometryNodes", 'NODES')
    modifier.node_group = ng


def _evaluated_data(obj: bpy.types.Object, expected_type: str):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    assert evaluated.type == expected_type
    return evaluated.data


def _material_names(id_data) -> list[str]:
    return [m.name if m else None for m in id_data.materials]


class TestReplaceMaterialOnPointCloud(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def test_replace_swaps_matching_slots_only(self):
        pc = bpy.data.pointclouds.new("ReplaceMatPC")
        pc.resize(4)
        obj = bpy.data.objects.new("ReplaceMatPC", pc)
        bpy.context.scene.collection.objects.link(obj)

        mat_old = bpy.data.materials.new("MatOldPC")
        mat_new = bpy.data.materials.new("MatNewPC")
        mat_keep = bpy.data.materials.new("MatKeepPC")
        pc.materials.append(mat_old)
        pc.materials.append(mat_keep)

        _attach_replace_material(obj, "ReplaceMatPCGroup", mat_old, mat_new)

        evaluated = _evaluated_data(obj, 'POINTCLOUD')
        self.assertEqual(_material_names(evaluated), ["MatNewPC", "MatKeepPC"])
        # Original data-block slots must remain unchanged (eval-only replace).
        self.assertEqual(_material_names(pc), ["MatOldPC", "MatKeepPC"])

    def test_set_material_index_does_not_create_attribute(self):
        """PointCloud has no material_index domain; Set Material Index is a no-op."""
        pc = bpy.data.pointclouds.new("SetMatIndexPC")
        pc.resize(3)
        obj = bpy.data.objects.new("SetMatIndexPC", pc)
        bpy.context.scene.collection.objects.link(obj)

        ng = _new_geometry_group("SetMatIndexPCGroup")
        n_in = ng.nodes.new("NodeGroupInput")
        n_out = ng.nodes.new("NodeGroupOutput")
        set_idx = ng.nodes.new("GeometryNodeSetMaterialIndex")
        set_idx.inputs["Material Index"].default_value = 2
        ng.links.new(n_in.outputs[0], set_idx.inputs["Geometry"])
        ng.links.new(set_idx.outputs["Geometry"], n_out.inputs[0])
        modifier = obj.modifiers.new("GeometryNodes", 'NODES')
        modifier.node_group = ng

        evaluated = _evaluated_data(obj, 'POINTCLOUD')
        self.assertNotIn("material_index", evaluated.attributes)
        self.assertEqual(list(evaluated.attributes.keys()), ["position"])


class TestReplaceMaterialOnVolume(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def test_replace_swaps_matching_slots_only(self):
        volume = bpy.data.volumes.new("ReplaceMatVolume")
        obj = bpy.data.objects.new("ReplaceMatVolume", volume)
        bpy.context.scene.collection.objects.link(obj)

        mat_old = bpy.data.materials.new("MatOldVol")
        mat_new = bpy.data.materials.new("MatNewVol")
        mat_keep = bpy.data.materials.new("MatKeepVol")
        volume.materials.append(mat_old)
        volume.materials.append(mat_keep)

        _attach_replace_material(obj, "ReplaceMatVolumeGroup", mat_old, mat_new)

        evaluated = _evaluated_data(obj, 'VOLUME')
        self.assertEqual(_material_names(evaluated), ["MatNewVol", "MatKeepVol"])
        self.assertEqual(_material_names(volume), ["MatOldVol", "MatKeepVol"])

    def test_nonmatching_old_is_noop(self):
        volume = bpy.data.volumes.new("ReplaceMatVolumeNoop")
        obj = bpy.data.objects.new("ReplaceMatVolumeNoop", volume)
        bpy.context.scene.collection.objects.link(obj)

        mat_keep = bpy.data.materials.new("MatKeepVolNoop")
        mat_absent = bpy.data.materials.new("MatAbsentVol")
        mat_new = bpy.data.materials.new("MatNewVolNoop")
        volume.materials.append(mat_keep)

        _attach_replace_material(obj, "ReplaceMatVolumeNoopGroup", mat_absent, mat_new)

        evaluated = _evaluated_data(obj, 'VOLUME')
        self.assertEqual(_material_names(evaluated), ["MatKeepVolNoop"])
        self.assertEqual(_material_names(volume), ["MatKeepVolNoop"])


class TestReplaceMaterialOnGreasePencil(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def test_replace_swaps_grease_pencil_slots(self):
        gp = bpy.data.grease_pencils.new("ReplaceMatGP")
        obj = bpy.data.objects.new("ReplaceMatGP", gp)
        bpy.context.scene.collection.objects.link(obj)

        mat_old = bpy.data.materials.new("MatOldGP")
        mat_new = bpy.data.materials.new("MatNewGP")
        gp.materials.append(mat_old)

        _attach_replace_material(obj, "ReplaceMatGPGroup", mat_old, mat_new)

        evaluated = _evaluated_data(obj, 'GREASEPENCIL')
        self.assertEqual(_material_names(evaluated), ["MatNewGP"])
        self.assertEqual(_material_names(gp), ["MatOldGP"])


def main():
    import sys
    sys.argv = [__file__] + (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    unittest.main()


if __name__ == "__main__":
    main()
