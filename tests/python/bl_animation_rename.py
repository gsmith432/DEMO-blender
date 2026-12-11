# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later


import unittest
import bpy
import pathlib
import sys


_BONE_NAME_A = "bone_a"
_BONE_NAME_B = "bone_b"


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


class PoseBoneRenameTest(unittest.TestCase):
    """Ensure that drivers and animation are moved to the correct RNA path once a pose bone is renamed."""

    def setUp(self) -> None:
        super().setUp()
        bpy.ops.wm.read_homefile(use_factory_startup=True)

        armature = bpy.data.armatures.new("test_armature")
        self.armature_obj = bpy.data.objects.new("test_armature_object", armature)
        bpy.context.scene.collection.objects.link(self.armature_obj)
        bpy.context.view_layer.objects.active = self.armature_obj
        self.armature_obj.select_set(True)

        bpy.ops.object.mode_set(mode='EDIT')
        edit_bone = armature.edit_bones.new(_BONE_NAME_A)
        edit_bone.head = (1, 0, 0)
        edit_bone.tail = (0, 0, 0)

        edit_bone = armature.edit_bones.new(_BONE_NAME_B)
        edit_bone.head = (1, 1, 0)
        edit_bone.tail = (0, 1, 0)
        bpy.ops.object.mode_set(mode='OBJECT')

        # This is useful to check if the rename does not affect animation on identically named
        # bones in a different object.
        self.armature_obj_dupli = self.armature_obj.copy()
        self.armature_obj_dupli.data = armature.copy()
        bpy.context.scene.collection.objects.link(self.armature_obj_dupli)

    def test_rename_bone_driver(self) -> None:
        fcu = self.armature_obj.data.bones[_BONE_NAME_A].driver_add("bbone_segments", -1)
        self.assertEqual(fcu.data_path, f'bones["{_BONE_NAME_A}"].bbone_segments')
        _set_up_driver(fcu.driver, self.armature_obj, f'pose.bones["{_BONE_NAME_B}"].location[0]')

        # Setting up the same driver on the duplicate armature.
        fcu_dupli = self.armature_obj_dupli.data.bones[_BONE_NAME_A].driver_add("bbone_segments", -1)
        self.assertEqual(fcu_dupli.data_path, fcu.data_path)
        _set_up_driver(fcu_dupli.driver, self.armature_obj_dupli, f'pose.bones["{_BONE_NAME_B}"].location[0]')

        bone_a_new_name = "bone_a_2"
        self.armature_obj.pose.bones[_BONE_NAME_A].name = bone_a_new_name

        # `bbone_segments` is a property of the bone thus armature.
        self.assertEqual(len(self.armature_obj.data.animation_data.drivers), 1, "Shouldn't remove the driver")
        self.assertEqual(fcu.data_path, f'bones["{bone_a_new_name}"].bbone_segments')

        self.assertEqual(
            fcu_dupli.data_path,
            f'bones["{_BONE_NAME_A}"].bbone_segments',
            "Should not modify duplicate armature")

        bone_b_new_name = "bone_b_2"
        self.armature_obj.pose.bones[_BONE_NAME_B].name = bone_b_new_name

        # Testing if driver targets are still correct after a rename.
        driver_target = fcu.driver.variables[0].targets[0]
        self.assertEqual(driver_target.data_path, f"pose.bones[\"{bone_b_new_name}\"].location[0]")

    def test_rename_pose_bone_driver(self) -> None:
        fcu = self.armature_obj.pose.bones[_BONE_NAME_A].driver_add("hide", -1)
        self.assertEqual(fcu.data_path, f'pose.bones["{_BONE_NAME_A}"].hide')
        _set_up_driver(fcu.driver, self.armature_obj, f'pose.bones["{_BONE_NAME_B}"].location[0]')

        # Setting up the same driver on the duplicate armature.
        fcu_dupli = self.armature_obj_dupli.pose.bones[_BONE_NAME_A].driver_add("hide", -1)
        self.assertEqual(fcu_dupli.data_path, fcu.data_path)
        _set_up_driver(fcu_dupli.driver, self.armature_obj_dupli, f'pose.bones["{_BONE_NAME_B}"].location[0]')

        bone_a_new_name = "bone_a_2"
        self.armature_obj.pose.bones[_BONE_NAME_A].name = bone_a_new_name

        # `hide` is a property on the pose bone thus object.
        self.assertEqual(len(self.armature_obj.animation_data.drivers), 1, "Shouldn't remove the driver")
        self.assertEqual(fcu.data_path, f'pose.bones["{bone_a_new_name}"].hide')

        self.assertEqual(
            fcu_dupli.data_path,
            f'pose.bones["{_BONE_NAME_A}"].hide',
            "Should not modify the duplicate armature")

        bone_b_new_name = "bone_b_2"
        self.armature_obj.pose.bones[_BONE_NAME_B].name = bone_b_new_name

        # Testing if driver targets are still correct after a rename.
        driver_target = fcu.driver.variables[0].targets[0]
        self.assertEqual(driver_target.data_path, f"pose.bones[\"{bone_b_new_name}\"].location[0]")

    def test_rename_bone_animation(self) -> None:
        # Not particularly useful to animate this property, but it can be done, so better test it.
        self.armature_obj.data.bones[_BONE_NAME_A].keyframe_insert("bbone_segments")
        self.assertNotEqual(self.armature_obj.data.animation_data.action, None)
        action = self.armature_obj.data.animation_data.action
        fcurves = action.layers[0].strips[0].channelbags[0].fcurves
        self.assertEqual(fcurves[0].data_path, f'bones[\"{_BONE_NAME_A}"].bbone_segments')

        self.armature_obj_dupli.data.bones[_BONE_NAME_A].keyframe_insert("bbone_segments")
        self.assertNotEqual(self.armature_obj_dupli.data.animation_data.action, None)

        bone_a_new_name = "bone_a_2"
        # Renaming the pose bone also renames the bone itself, which should rename the fcurve data path too.
        self.armature_obj.pose.bones[_BONE_NAME_A].name = bone_a_new_name

        self.assertEqual(fcurves[0].data_path, f'bones[\"{bone_a_new_name}"].bbone_segments')

        dupli_action = self.armature_obj_dupli.data.animation_data.action
        dupli_fcurves = dupli_action.layers[0].strips[0].channelbags[0].fcurves
        self.assertEqual(dupli_fcurves[0].data_path, f'bones[\"{_BONE_NAME_A}"].bbone_segments')

    def test_rename_pose_bone_animation(self) -> None:
        self.armature_obj.pose.bones[_BONE_NAME_A].keyframe_insert("location")
        self.assertNotEqual(self.armature_obj.animation_data.action, None)
        action = self.armature_obj.animation_data.action
        fcurves = action.layers[0].strips[0].channelbags[0].fcurves
        for fcurve in fcurves:
            self.assertEqual(fcurve.data_path, f'pose.bones[\"{_BONE_NAME_A}"].location')

        self.armature_obj_dupli.pose.bones[_BONE_NAME_A].keyframe_insert("location")
        self.assertNotEqual(self.armature_obj_dupli.animation_data.action, None)

        bone_a_new_name = "bone_a_2"
        self.armature_obj.pose.bones[_BONE_NAME_A].name = bone_a_new_name

        for fcurve in fcurves:
            self.assertEqual(fcurve.data_path, f'pose.bones[\"{bone_a_new_name}"].location')

        dupli_action = self.armature_obj_dupli.animation_data.action
        for fcurve in dupli_action.layers[0].strips[0].channelbags[0].fcurves:
            self.assertEqual(fcurve.data_path, f'pose.bones[\"{_BONE_NAME_A}"].location')


class GreasePencilTimeSegmentRenameTest(unittest.TestCase):
    """Time modifier segment rename must remap nested modifiers[\"…\"].segments[\"…\"] paths.

    Also locks the in-place `BLI_uniquename_cb` overload used by
    `rna_GreasePencilTimeModifierSegment_name_set` (the string-returning overload was
    previously called and its result discarded, allowing duplicate segment names).
    """

    def setUp(self) -> None:
        super().setUp()
        bpy.ops.wm.read_homefile(use_factory_startup=True)

        gp = bpy.data.grease_pencils.new("TimeRenameGP")
        self.gp_obj = bpy.data.objects.new("TimeRenameGPObject", gp)
        bpy.context.scene.collection.objects.link(self.gp_obj)
        bpy.context.view_layer.objects.active = self.gp_obj

        self.mod = self.gp_obj.modifiers.new("TimeMod", 'GREASE_PENCIL_TIME')
        self.assertGreaterEqual(len(self.mod.segments), 1)
        self.mod.segments[0].name = "SegA"

    def test_rename_time_segment_updates_fcurve_and_driver(self) -> None:
        segment = self.mod.segments["SegA"]
        segment.keyframe_insert("segment_start")
        action = self.gp_obj.animation_data.action
        fcurves = action.layers[0].strips[0].channelbags[0].fcurves
        self.assertEqual(
            fcurves[0].data_path,
            'modifiers["TimeMod"].segments["SegA"].segment_start',
        )

        empty = bpy.data.objects.new("TimeSegDriverEmpty", None)
        bpy.context.scene.collection.objects.link(empty)
        fcu_cross = empty.driver_add("location", 0)
        _set_up_driver(
            fcu_cross.driver,
            self.gp_obj,
            'modifiers["TimeMod"].segments["SegA"].segment_start',
        )

        # Sibling property on the same segment: only the name infix should rewrite.
        segment.keyframe_insert("segment_end")
        segment.keyframe_insert("segment_repeat")

        segment.name = "SegRenamed"

        channelbag = self.gp_obj.animation_data.action.layers[0].strips[0].channelbags[0]
        paths = {fc.data_path for fc in channelbag.fcurves}
        self.assertEqual(
            paths,
            {
                'modifiers["TimeMod"].segments["SegRenamed"].segment_start',
                'modifiers["TimeMod"].segments["SegRenamed"].segment_end',
                'modifiers["TimeMod"].segments["SegRenamed"].segment_repeat',
            },
        )
        self.assertEqual(
            fcu_cross.driver.variables[0].targets[0].data_path,
            'modifiers["TimeMod"].segments["SegRenamed"].segment_start',
        )

    def test_rename_time_segment_uniquifies_against_sibling(self) -> None:
        """Collision with an existing sibling name must uniquify and remap to the final name."""
        bpy.ops.object.grease_pencil_time_modifier_segment_add(modifier="TimeMod")
        self.assertEqual(len(self.mod.segments), 2)
        self.mod.segments[1].name = "SegB"

        segment_a = self.mod.segments["SegA"]
        segment_a.keyframe_insert("segment_start")
        channelbag = self.gp_obj.animation_data.action.layers[0].strips[0].channelbags[0]
        self.assertEqual(
            channelbag.fcurves[0].data_path,
            'modifiers["TimeMod"].segments["SegA"].segment_start',
        )

        # Requested name collides with SegB → uniquename yields SegB.001 (or similar).
        segment_a.name = "SegB"
        final_name = segment_a.name
        self.assertNotEqual(final_name, "SegB")
        self.assertTrue(final_name.startswith("SegB"))
        self.assertEqual(
            {seg.name for seg in self.mod.segments},
            {"SegB", final_name},
        )
        self.assertEqual(
            channelbag.fcurves[0].data_path,
            f'modifiers["TimeMod"].segments["{final_name}"].segment_start',
        )

    def test_add_time_segment_uniquifies_default_name(self) -> None:
        self.mod.segments[0].name = "Segment"
        bpy.ops.object.grease_pencil_time_modifier_segment_add(modifier="TimeMod")
        bpy.ops.object.grease_pencil_time_modifier_segment_add(modifier="TimeMod")
        names = [seg.name for seg in self.mod.segments]
        self.assertEqual(len(names), 3)
        self.assertEqual(len(set(names)), 3, f"duplicate segment names: {names}")


class GreasePencilDashSegmentUniquenameTest(unittest.TestCase):
    """Dash segment add/rename must uniquify names (same discarded-uniquename bug class)."""

    def setUp(self) -> None:
        super().setUp()
        bpy.ops.wm.read_homefile(use_factory_startup=True)

        gp = bpy.data.grease_pencils.new("DashUniqueGP")
        self.gp_obj = bpy.data.objects.new("DashUniqueGPObject", gp)
        bpy.context.scene.collection.objects.link(self.gp_obj)
        bpy.context.view_layer.objects.active = self.gp_obj

        self.mod = self.gp_obj.modifiers.new("DashMod", 'GREASE_PENCIL_DASH')
        self.assertGreaterEqual(len(self.mod.segments), 1)
        self.mod.segments[0].name = "SegA"

    def test_rename_dash_segment_uniquifies_against_sibling(self) -> None:
        bpy.ops.object.grease_pencil_dash_modifier_segment_add(modifier="DashMod")
        self.assertEqual(len(self.mod.segments), 2)
        self.mod.segments[1].name = "SegB"

        segment_a = self.mod.segments["SegA"]
        segment_a.keyframe_insert("dash")
        channelbag = self.gp_obj.animation_data.action.layers[0].strips[0].channelbags[0]

        segment_a.name = "SegB"
        final_name = segment_a.name
        self.assertNotEqual(final_name, "SegB")
        self.assertEqual(
            channelbag.fcurves[0].data_path,
            f'modifiers["DashMod"].segments["{final_name}"].dash',
        )

    def test_add_dash_segment_uniquifies_default_name(self) -> None:
        # Reset first segment to the DNA default so add must suffix.
        self.mod.segments[0].name = "Segment"
        bpy.ops.object.grease_pencil_dash_modifier_segment_add(modifier="DashMod")
        bpy.ops.object.grease_pencil_dash_modifier_segment_add(modifier="DashMod")
        names = [seg.name for seg in self.mod.segments]
        self.assertEqual(len(names), 3)
        self.assertEqual(len(set(names)), 3, f"duplicate segment names: {names}")


class GreasePencilTimeFrameRangeClampTest(unittest.TestCase):
    """Custom range setters must keep frame_start/frame_end ordered after assignment."""

    def setUp(self) -> None:
        super().setUp()
        bpy.ops.wm.read_homefile(use_factory_startup=True)

        gp = bpy.data.grease_pencils.new("TimeClampGP")
        self.gp_obj = bpy.data.objects.new("TimeClampGPObject", gp)
        bpy.context.scene.collection.objects.link(self.gp_obj)
        self.mod = self.gp_obj.modifiers.new("TimeClamp", 'GREASE_PENCIL_TIME')
        self.mod.frame_start = 10
        self.mod.frame_end = 50

    def test_raising_start_past_end_snaps_end(self) -> None:
        self.mod.frame_start = 80
        self.assertEqual(self.mod.frame_start, 80)
        self.assertEqual(self.mod.frame_end, 80)

    def test_lowering_end_past_start_snaps_start(self) -> None:
        self.mod.frame_end = 5
        self.assertEqual(self.mod.frame_end, 5)
        self.assertEqual(self.mod.frame_start, 5)

    def test_ordered_assignment_preserves_range(self) -> None:
        self.mod.frame_start = 20
        self.mod.frame_end = 40
        self.assertEqual(self.mod.frame_start, 20)
        self.assertEqual(self.mod.frame_end, 40)


if __name__ == "__main__":
    import sys
    sys.argv = [__file__] + (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    unittest.main()
