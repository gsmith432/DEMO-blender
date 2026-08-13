# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Regression: Geometry Nodes material assignment on Curves geometry.

``08865ec5994`` extended Set Material / Set Material Index / Replace Material to
support Curves (with selection fields). The only accompanying regression asset
is an LFS ``.blend``; these headless cases cover the new curves paths without
that fixture.

# ./blender.bin --background --factory-startup \\
#   --python tests/python/bl_geo_set_material_curves.py -- --verbose
"""

__all__ = (
    "main",
)

import unittest

import bpy


def _new_curves_object(name: str, curve_sizes: list[int]) -> bpy.types.Object:
    curves = bpy.data.hair_curves.new(name)
    curves.add_curves(curve_sizes)
    for i, point in enumerate(curves.points):
        point.position = (float(i), 0.0, 0.0)
    obj = bpy.data.objects.new(name, curves)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _new_geometry_group(name: str) -> bpy.types.NodeTree:
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    return ng


def _index_equals(ng: bpy.types.NodeTree, value: int) -> bpy.types.NodeSocket:
    idx = ng.nodes.new("GeometryNodeInputIndex")
    cmp_node = ng.nodes.new("FunctionNodeCompare")
    cmp_node.data_type = 'INT'
    cmp_node.operation = 'EQUAL'
    cmp_node.inputs["B"].default_value = value
    ng.links.new(idx.outputs["Index"], cmp_node.inputs["A"])
    return cmp_node.outputs["Result"]


def _evaluated_curves(obj: bpy.types.Object) -> bpy.types.Curves:
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    assert evaluated.type == 'CURVES'
    return evaluated.data


class TestSetMaterialOnCurves(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def test_selection_field_assigns_per_curve_materials(self):
        obj = _new_curves_object("SetMatCurves", [2, 2, 2])
        mat_a = bpy.data.materials.new("MatA")
        mat_b = bpy.data.materials.new("MatB")

        ng = _new_geometry_group("SetMatCurvesGroup")
        n_in = ng.nodes.new("NodeGroupInput")
        n_out = ng.nodes.new("NodeGroupOutput")
        set_a = ng.nodes.new("GeometryNodeSetMaterial")
        set_b = ng.nodes.new("GeometryNodeSetMaterial")
        set_a.inputs["Material"].default_value = mat_a
        set_b.inputs["Material"].default_value = mat_b

        ng.links.new(n_in.outputs[0], set_a.inputs["Geometry"])
        ng.links.new(set_a.outputs["Geometry"], set_b.inputs["Geometry"])
        ng.links.new(_index_equals(ng, 0), set_b.inputs["Selection"])
        ng.links.new(set_b.outputs["Geometry"], n_out.inputs[0])

        modifier = obj.modifiers.new("GeometryNodes", 'NODES')
        modifier.node_group = ng

        curves = _evaluated_curves(obj)
        self.assertEqual([m.name for m in curves.materials], ["MatA", "MatB"])
        material_index = curves.attributes["material_index"]
        self.assertEqual(material_index.domain, 'CURVE')
        self.assertEqual(material_index.data_type, 'INT')
        # Curve 0 selected for MatB (slot 1); remaining curves keep MatA (slot 0).
        self.assertEqual([item.value for item in material_index.data], [1, 0, 0])


class TestSetMaterialIndexOnCurves(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def test_selection_field_writes_curve_domain_indices(self):
        obj = _new_curves_object("SetMatIndexCurves", [2, 2, 2])

        ng = _new_geometry_group("SetMatIndexCurvesGroup")
        n_in = ng.nodes.new("NodeGroupInput")
        n_out = ng.nodes.new("NodeGroupOutput")
        set_idx = ng.nodes.new("GeometryNodeSetMaterialIndex")
        set_idx.inputs["Material Index"].default_value = 3

        ng.links.new(n_in.outputs[0], set_idx.inputs["Geometry"])
        ng.links.new(_index_equals(ng, 1), set_idx.inputs["Selection"])
        ng.links.new(set_idx.outputs["Geometry"], n_out.inputs[0])

        modifier = obj.modifiers.new("GeometryNodes", 'NODES')
        modifier.node_group = ng

        curves = _evaluated_curves(obj)
        material_index = curves.attributes["material_index"]
        self.assertEqual(material_index.domain, 'CURVE')
        self.assertEqual([item.value for item in material_index.data], [0, 3, 0])


class TestReplaceMaterialOnCurves(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def test_replace_swaps_curve_material_slots(self):
        obj = _new_curves_object("ReplaceMatCurves", [2, 2])
        mat_old = bpy.data.materials.new("MatOld")
        mat_new = bpy.data.materials.new("MatNew")
        obj.data.materials.append(mat_old)

        ng = _new_geometry_group("ReplaceMatCurvesGroup")
        n_in = ng.nodes.new("NodeGroupInput")
        n_out = ng.nodes.new("NodeGroupOutput")
        replace = ng.nodes.new("GeometryNodeReplaceMaterial")
        replace.inputs["Old"].default_value = mat_old
        replace.inputs["New"].default_value = mat_new

        ng.links.new(n_in.outputs[0], replace.inputs["Geometry"])
        ng.links.new(replace.outputs["Geometry"], n_out.inputs[0])

        modifier = obj.modifiers.new("GeometryNodes", 'NODES')
        modifier.node_group = ng

        curves = _evaluated_curves(obj)
        self.assertEqual([m.name for m in curves.materials], ["MatNew"])
        # Original data block slots must remain unchanged (eval-only replace).
        self.assertEqual([m.name for m in obj.data.materials], ["MatOld"])


def main():
    import sys
    sys.argv = [__file__] + (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    unittest.main()


if __name__ == "__main__":
    main()
