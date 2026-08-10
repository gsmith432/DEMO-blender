# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: Apache-2.0

"""
Regression tests for Preferences ``nodes_stack_limit``.

After the recursive-closure check was replaced with a shared stack-depth limit,
deeply nested node groups must fail closed (empty evaluated geometry) instead of
crashing or silently overflowing the call stack.

# ./blender.bin --background --factory-startup --python tests/python/bl_nodes_stack_limit.py
"""

import unittest

import bpy


def _make_pass_through_group(name, child=None):
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    node_in = ng.nodes.new("NodeGroupInput")
    node_out = ng.nodes.new("NodeGroupOutput")
    if child is None:
        ng.links.new(node_in.outputs[0], node_out.inputs[0])
    else:
        group_node = ng.nodes.new("GeometryNodeGroup")
        group_node.node_tree = child
        ng.links.new(node_in.outputs[0], group_node.inputs[0])
        ng.links.new(group_node.outputs[0], node_out.inputs[0])
    return ng


def _nested_group(wrapper_count):
    group = _make_pass_through_group("Leaf")
    for index in range(wrapper_count):
        group = _make_pass_through_group(f"Wrapper{index}", group)
    return group


def _evaluated_cube_vertex_count(wrapper_count, stack_limit):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.system.nodes_stack_limit = stack_limit

    bpy.ops.mesh.primitive_cube_add()
    obj = bpy.context.object
    modifier = obj.modifiers.new("NodesStackLimit", 'NODES')
    modifier.node_group = _nested_group(wrapper_count)

    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    return len(evaluated.data.vertices)


class TestNodesStackLimit(unittest.TestCase):
    def tearDown(self):
        # Restore a sane default for any later tests in the same process.
        bpy.context.preferences.system.nodes_stack_limit = 100

    def test_preference_exists_and_is_writable(self):
        prefs = bpy.context.preferences.system
        self.assertTrue(hasattr(prefs, "nodes_stack_limit"))
        self.assertFalse(hasattr(prefs, "geometry_nodes_stack_limit"))
        prefs.nodes_stack_limit = 7
        self.assertEqual(prefs.nodes_stack_limit, 7)

    def test_nested_groups_within_limit_preserve_geometry(self):
        # wrappers == limit - 1 stays under the call-depth cutoff.
        self.assertEqual(_evaluated_cube_vertex_count(wrapper_count=4, stack_limit=5), 8)

    def test_nested_groups_at_limit_fail_closed(self):
        # wrappers == limit hits the stack guard and returns empty geometry
        # instead of crashing or overflowing.
        self.assertEqual(_evaluated_cube_vertex_count(wrapper_count=5, stack_limit=5), 0)


if __name__ == "__main__":
    import sys
    sys.argv = [__file__] + (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    unittest.main()
