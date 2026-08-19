# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: Apache-2.0

"""Regression: Geometry Nodes Attribute Domain Size reports correct counts.

Domain Size sits on many asset / modifier entry paths. Wrong or missing
component handling silently yields zeros or (with empty components) can crash
when attribute accessors are forced. These cases cover the main component
modes with observable Mesh Line vertex counts driven by Domain Size outputs.

# ./blender.bin --background --factory-startup \\
#   --python tests/python/bl_geo_attribute_domain_size.py -- --verbose
"""

__all__ = (
    "main",
)

import unittest

import bpy
import bmesh


def _new_domain_size_tree(
        component: str,
        count_socket: str,
        source_object: bpy.types.Object | None = None,
) -> bpy.types.NodeTree:
    """Domain Size ``count_socket`` feeds Mesh Line Count; output is that mesh.

    When ``source_object`` is set, geometry is read via Object Info so the
    modifier can live on a mesh carrier while measuring curves/points/GP/etc.
    """
    tree = bpy.data.node_groups.new(f"DomainSize_{component}_{count_socket}", "GeometryNodeTree")
    tree.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    tree.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')

    group_in = tree.nodes.new("NodeGroupInput")
    group_out = tree.nodes.new("NodeGroupOutput")
    domain = tree.nodes.new("GeometryNodeAttributeDomainSize")
    domain.component = component
    mesh_line = tree.nodes.new("GeometryNodeMeshLine")
    mesh_line.mode = 'END_POINTS'

    if source_object is not None:
        obj_info = tree.nodes.new("GeometryNodeObjectInfo")
        obj_info.inputs["Object"].default_value = source_object
        obj_info.transform_space = 'RELATIVE'
        tree.links.new(obj_info.outputs["Geometry"], domain.inputs["Geometry"])
    else:
        tree.links.new(group_in.outputs["Geometry"], domain.inputs["Geometry"])

    tree.links.new(domain.outputs[count_socket], mesh_line.inputs["Count"])
    tree.links.new(mesh_line.outputs["Mesh"], group_out.inputs["Geometry"])
    return tree


def _eval_vert_count(tree: bpy.types.NodeTree) -> int:
    """Evaluate ``tree`` on a fresh empty mesh object; return Mesh Line vert count."""
    mesh = bpy.data.meshes.new("DomainSizeCarrier")
    obj = bpy.data.objects.new("DomainSizeCarrier", mesh)
    bpy.context.scene.collection.objects.link(obj)
    mod = obj.modifiers.new("DomainSizeTest", 'NODES')
    mod.node_group = tree
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    evaluated_mesh = evaluated.to_mesh()
    try:
        return len(evaluated_mesh.vertices)
    finally:
        evaluated.to_mesh_clear()


def _cube_object() -> bpy.types.Object:
    mesh = bpy.data.meshes.new("CubeMesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("CubeObj", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _empty_mesh_object() -> bpy.types.Object:
    mesh = bpy.data.meshes.new("EmptyMesh")
    obj = bpy.data.objects.new("EmptyObj", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _curves_object(curve_count: int, points_per_curve: int) -> bpy.types.Object:
    curves = bpy.data.hair_curves.new("Curves")
    curves.add_curves([points_per_curve] * curve_count)
    for curve_i in range(curve_count):
        for point_i in range(points_per_curve):
            curves.points[curve_i * points_per_curve + point_i].position = (
                float(point_i), float(curve_i), 0.0)
    obj = bpy.data.objects.new("CurvesObj", curves)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _pointcloud_object(point_count: int) -> bpy.types.Object:
    points = bpy.data.pointclouds.new("Points")
    points.resize(point_count)
    for i in range(point_count):
        points.attributes["position"].data[i].vector = (float(i), 0.0, 0.0)
    obj = bpy.data.objects.new("PointsObj", points)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _grease_pencil_object(layer_count: int) -> bpy.types.Object:
    gp = bpy.data.grease_pencils.new("GP")
    for i in range(layer_count):
        gp.layers.new(f"Layer{i}")
    obj = bpy.data.objects.new("GPObj", gp)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _instances_object(instance_count: int) -> bpy.types.Object:
    """Object whose evaluated geometry is ``instance_count`` instances."""
    tree = bpy.data.node_groups.new("MakeInstances", "GeometryNodeTree")
    tree.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    tree.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    tree.nodes.new("NodeGroupInput")
    group_out = tree.nodes.new("NodeGroupOutput")
    grid = tree.nodes.new("GeometryNodeMeshGrid")
    grid.inputs["Vertices X"].default_value = instance_count
    grid.inputs["Vertices Y"].default_value = 1
    ico = tree.nodes.new("GeometryNodeMeshIcoSphere")
    ico.inputs["Subdivisions"].default_value = 0
    instances = tree.nodes.new("GeometryNodeInstanceOnPoints")
    tree.links.new(grid.outputs["Mesh"], instances.inputs["Points"])
    tree.links.new(ico.outputs["Mesh"], instances.inputs["Instance"])
    tree.links.new(instances.outputs["Instances"], group_out.inputs["Geometry"])

    mesh = bpy.data.meshes.new("InstancerMesh")
    obj = bpy.data.objects.new("Instancer", mesh)
    bpy.context.scene.collection.objects.link(obj)
    mod = obj.modifiers.new("MakeInstances", 'NODES')
    mod.node_group = tree
    return obj


class TestAttributeDomainSize(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def test_mesh_cube_domain_counts(self):
        cube = _cube_object()
        # Cube: 8 verts, 12 edges, 6 faces, 24 corners.
        self.assertEqual(
            _eval_vert_count(_new_domain_size_tree('MESH', "Point Count", cube)), 8)
        self.assertEqual(
            _eval_vert_count(_new_domain_size_tree('MESH', "Edge Count", cube)), 12)
        self.assertEqual(
            _eval_vert_count(_new_domain_size_tree('MESH', "Face Count", cube)), 6)
        self.assertEqual(
            _eval_vert_count(_new_domain_size_tree('MESH', "Face Corner Count", cube)), 24)

    def test_empty_mesh_domain_counts_are_zero(self):
        empty = _empty_mesh_object()
        self.assertEqual(
            _eval_vert_count(_new_domain_size_tree('MESH', "Point Count", empty)), 0)
        self.assertEqual(
            _eval_vert_count(_new_domain_size_tree('MESH', "Face Count", empty)), 0)

    def test_curves_point_and_spline_counts(self):
        curves = _curves_object(curve_count=3, points_per_curve=4)
        self.assertEqual(
            _eval_vert_count(_new_domain_size_tree('CURVE', "Point Count", curves)), 12)
        self.assertEqual(
            _eval_vert_count(_new_domain_size_tree('CURVE', "Spline Count", curves)), 3)

    def test_pointcloud_point_count(self):
        points = _pointcloud_object(7)
        self.assertEqual(
            _eval_vert_count(_new_domain_size_tree('POINTCLOUD', "Point Count", points)), 7)

    def test_grease_pencil_layer_count(self):
        gp = _grease_pencil_object(layer_count=4)
        self.assertEqual(
            _eval_vert_count(_new_domain_size_tree('GREASEPENCIL', "Layer Count", gp)), 4)

    def test_instance_count(self):
        instancer = _instances_object(instance_count=5)
        self.assertEqual(
            _eval_vert_count(_new_domain_size_tree('INSTANCES', "Instance Count", instancer)), 5)


def main():
    import sys
    sys.argv = [__file__] + (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    unittest.main()


if __name__ == "__main__":
    main()
