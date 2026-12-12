# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Regression coverage for node-socket index AnimData remapping.

When a node group's interface sockets are reordered or removed,
``refresh_node_sockets_animation_inout`` must rewrite (or drop) FCurve /
driver paths of the form ``nodes["…"].inputs[N].…`` on trees that instance
the group. A multi-pass rewrite would leave swapped sockets with their
original paths (see the single-pass note in node_socket.cc).
"""

import unittest

import bpy


def _set_up_driver(driver: bpy.types.Driver, target_id: bpy.types.ID, target_path: str) -> None:
    driver_variable_name = "var"

    driver.type = 'AVERAGE'
    driver.expression = driver_variable_name

    driver_var = driver.variables.new()
    driver_var.name = driver_variable_name
    driver_var.type = 'SINGLE_PROP'

    driver_target = driver_var.targets[0]
    driver_target.id_type = target_id.id_type
    driver_target.id = target_id
    driver_target.data_path = target_path


def _channelbag_fcurves(id_data: bpy.types.ID):
    action = id_data.animation_data.action
    return action.layers[0].strips[0].channelbags[0].fcurves


def _make_group_with_two_float_inputs():
    """Parent tree instances a child group with two float inputs (A, B)."""
    bpy.ops.wm.read_homefile(use_factory_startup=True)

    child = bpy.data.node_groups.new("ChildGroup", 'GeometryNodeTree')
    child.interface.new_socket("A", in_out='INPUT', socket_type='NodeSocketFloat')
    child.interface.new_socket("B", in_out='INPUT', socket_type='NodeSocketFloat')
    # Group trees need I/O nodes to be valid for evaluation, but interface
    # refresh (and AnimData remapping) does not depend on them.
    child.nodes.new("NodeGroupInput")
    child.nodes.new("NodeGroupOutput")

    parent = bpy.data.node_groups.new("ParentTree", 'GeometryNodeTree')
    group_node = parent.nodes.new("GeometryNodeGroup")
    group_node.name = "Group"
    group_node.node_tree = child

    return parent, child, group_node


class NodeSocketIndexRemapTest(unittest.TestCase):
    def test_reorder_remaps_fcurve_and_same_tree_driver(self) -> None:
        parent, child, group_node = _make_group_with_two_float_inputs()
        self.assertEqual([s.name for s in group_node.inputs], ["A", "B"])

        group_node.inputs[1].default_value = 2.5
        group_node.inputs[1].keyframe_insert("default_value", frame=1)

        fcurves = _channelbag_fcurves(parent)
        self.assertEqual(len(fcurves), 1)
        self.assertEqual(fcurves[0].data_path, 'nodes["Group"].inputs[1].default_value')

        # Driver FCurve on the other input — only the driven rna_path is rewritten
        # (driver variable targets are intentionally not handled by this path).
        driver_fcu = group_node.inputs[0].driver_add("default_value")
        self.assertEqual(driver_fcu.data_path, 'nodes["Group"].inputs[0].default_value')

        # Move B before A in the interface → group inputs become [B, A].
        sock_b = child.interface.items_tree["B"]
        child.interface.move(sock_b, 0)

        self.assertEqual([s.name for s in group_node.inputs], ["B", "A"])
        self.assertEqual(fcurves[0].data_path, 'nodes["Group"].inputs[0].default_value')
        self.assertEqual(driver_fcu.data_path, 'nodes["Group"].inputs[1].default_value')

    def test_swap_remaps_both_fcurves_in_one_pass(self) -> None:
        """Swapping two animated sockets must not leave either path unchanged."""
        parent, child, group_node = _make_group_with_two_float_inputs()

        group_node.inputs[0].default_value = 1.0
        group_node.inputs[0].keyframe_insert("default_value", frame=1)
        group_node.inputs[1].default_value = 2.0
        group_node.inputs[1].keyframe_insert("default_value", frame=1)

        fcurves = _channelbag_fcurves(parent)
        paths = {fc.data_path for fc in fcurves}
        self.assertEqual(
            paths,
            {
                'nodes["Group"].inputs[0].default_value',
                'nodes["Group"].inputs[1].default_value',
            },
        )

        # Swap by moving B to position 0.
        child.interface.move(child.interface.items_tree["B"], 0)
        self.assertEqual([s.name for s in group_node.inputs], ["B", "A"])

        remapped = {fc.data_path for fc in fcurves}
        self.assertEqual(
            remapped,
            {
                'nodes["Group"].inputs[0].default_value',
                'nodes["Group"].inputs[1].default_value',
            },
        )
        # Values must travel with the sockets: former inputs[0] (A) is now index 1.
        by_path = {fc.data_path: fc for fc in fcurves}
        self.assertAlmostEqual(
            by_path['nodes["Group"].inputs[1].default_value'].evaluate(1.0), 1.0)
        self.assertAlmostEqual(
            by_path['nodes["Group"].inputs[0].default_value'].evaluate(1.0), 2.0)

    def test_remove_socket_drops_fcurve(self) -> None:
        parent, child, group_node = _make_group_with_two_float_inputs()

        group_node.inputs[1].default_value = 3.0
        group_node.inputs[1].keyframe_insert("default_value", frame=1)
        fcurves = _channelbag_fcurves(parent)
        self.assertEqual(len(fcurves), 1)
        self.assertEqual(fcurves[0].data_path, 'nodes["Group"].inputs[1].default_value')

        child.interface.remove(child.interface.items_tree["B"])
        self.assertEqual([s.name for s in group_node.inputs], ["A"])
        self.assertEqual(len(_channelbag_fcurves(parent)), 0)


class ParticleTextureSlotMoveRemapTest(unittest.TestCase):
    """TEXTURE_OT_slot_move remaps indexed texture_slots AnimData paths.

    The operator swaps via a temporary ``texture_slots[-1]`` path, which may
    log ``Array iterator out of range … (index -1)`` once; that is expected.
    """

    def setUp(self) -> None:
        super().setUp()
        bpy.ops.wm.read_homefile(use_factory_startup=True)
        self.obj = bpy.data.objects["Cube"]
        self.obj.modifiers.new("Part", 'PARTICLE_SYSTEM')
        self.settings = self.obj.particle_systems[0].settings

        self.tex0 = bpy.data.textures.new("Tex0", 'CLOUDS')
        self.tex1 = bpy.data.textures.new("Tex1", 'CLOUDS')
        self.slot0 = self.settings.texture_slots.create(0)
        self.slot0.texture = self.tex0
        self.slot1 = self.settings.texture_slots.create(1)
        self.slot1.texture = self.tex1

    def test_slot_move_up_remaps_fcurve_and_driver(self) -> None:
        self.settings.active_texture_index = 1
        self.slot1.default_value = 0.75
        self.slot1.keyframe_insert("default_value", frame=1)

        fcurves = _channelbag_fcurves(self.settings)
        self.assertEqual(len(fcurves), 1)
        self.assertEqual(fcurves[0].data_path, "texture_slots[1].default_value")

        cube_driver = self.obj.driver_add("location", 0)
        _set_up_driver(cube_driver.driver, self.settings, "texture_slots[1].default_value")

        # Neighbor slot also animated — must move the opposite way.
        self.slot0.default_value = 0.25
        self.slot0.keyframe_insert("default_value", frame=1)

        with bpy.context.temp_override(texture_slot=self.settings.texture_slots[1]):
            result = bpy.ops.texture.slot_move(type='UP')
        self.assertEqual(result, {'FINISHED'})

        paths = {fc.data_path for fc in _channelbag_fcurves(self.settings)}
        self.assertEqual(paths, {"texture_slots[0].default_value", "texture_slots[1].default_value"})
        by_path = {fc.data_path: fc for fc in _channelbag_fcurves(self.settings)}
        self.assertAlmostEqual(by_path["texture_slots[0].default_value"].evaluate(1.0), 0.75)
        self.assertAlmostEqual(by_path["texture_slots[1].default_value"].evaluate(1.0), 0.25)
        self.assertEqual(
            cube_driver.driver.variables[0].targets[0].data_path,
            "texture_slots[0].default_value",
        )
        self.assertEqual(self.settings.active_texture_index, 0)


if __name__ == "__main__":
    import sys
    sys.argv = [__file__] + (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    unittest.main()
