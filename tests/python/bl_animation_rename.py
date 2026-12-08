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


def _channelbag_fcurves(id_data: bpy.types.ID):
    """Return the first channelbag fcurves for ``id_data``'s Action."""
    action = id_data.animation_data.action
    return action.layers[0].strips[0].channelbags[0].fcurves


class MaskLayerRenameTest(unittest.TestCase):
    """Mask layer rename must remap FCurves and cross-ID driver targets under layers[...]."""

    def setUp(self) -> None:
        super().setUp()
        bpy.ops.wm.read_homefile(use_factory_startup=True)
        self.mask = bpy.data.masks.new("TestMask")
        self.layer = self.mask.layers.new(name="LayerA")
        self.other_layer = self.mask.layers.new(name="LayerB")
        self.driver_obj = bpy.data.objects.new("MaskDriverCarrier", None)
        bpy.context.scene.collection.objects.link(self.driver_obj)

    def test_rename_mask_layer_animation_and_driver(self) -> None:
        self.layer.keyframe_insert("alpha")
        self.other_layer.keyframe_insert("alpha")
        fcurves = _channelbag_fcurves(self.mask)
        paths = {fcu.data_path for fcu in fcurves}
        self.assertEqual(paths, {'layers["LayerA"].alpha', 'layers["LayerB"].alpha'})

        fcu = self.driver_obj.driver_add("location", 0)
        _set_up_driver(fcu.driver, self.mask, 'layers["LayerA"].alpha')

        self.layer.name = "LayerA_Renamed"

        paths = {fcu.data_path for fcu in fcurves}
        self.assertEqual(paths, {'layers["LayerA_Renamed"].alpha', 'layers["LayerB"].alpha'})
        self.assertEqual(
            fcu.driver.variables[0].targets[0].data_path,
            'layers["LayerA_Renamed"].alpha',
        )


class BoneCollectionRenameTest(unittest.TestCase):
    """Bone collection rename remaps collections / collections_all animation and drivers."""

    def setUp(self) -> None:
        super().setUp()
        bpy.ops.wm.read_homefile(use_factory_startup=True)
        self.arm = bpy.data.armatures.new("TestArmature")
        self.arm_obj = bpy.data.objects.new("TestArmatureObj", self.arm)
        bpy.context.scene.collection.objects.link(self.arm_obj)
        self.bcoll = self.arm.collections.new("CollA")
        self.other = self.arm.collections.new("CollB")
        self.driver_obj = bpy.data.objects.new("BoneCollDriverCarrier", None)
        bpy.context.scene.collection.objects.link(self.driver_obj)

    def test_rename_bone_collection_animation_and_driver(self) -> None:
        # Keyframe via RNA path that versioning prefers (collections_all).
        self.arm.keyframe_insert(data_path='collections_all["CollA"].is_visible')
        self.arm.keyframe_insert(data_path='collections_all["CollB"].is_visible')
        fcurves = _channelbag_fcurves(self.arm)
        paths = {fcu.data_path for fcu in fcurves}
        self.assertEqual(
            paths,
            {
                'collections_all["CollA"].is_visible',
                'collections_all["CollB"].is_visible',
            },
        )

        # Also cover the legacy ``collections`` prefix remap used by older files.
        # keyframe_insert always writes collections_all paths, so insert the legacy
        # prefix directly on the channelbag.
        channelbag = self.arm.animation_data.action.layers[0].strips[0].channelbags[0]
        channelbag.fcurves.new(data_path='collections["CollA"].is_solo')
        fcurves = _channelbag_fcurves(self.arm)

        fcu = self.driver_obj.driver_add("location", 0)
        _set_up_driver(fcu.driver, self.arm, 'collections_all["CollA"].is_visible')

        self.bcoll.name = "CollA_Renamed"

        paths = {curve.data_path for curve in fcurves}
        self.assertEqual(
            paths,
            {
                'collections_all["CollA_Renamed"].is_visible',
                'collections_all["CollB"].is_visible',
                'collections["CollA_Renamed"].is_solo',
            },
        )
        self.assertEqual(
            fcu.driver.variables[0].targets[0].data_path,
            'collections_all["CollA_Renamed"].is_visible',
        )


class ShaderFxRenameTest(unittest.TestCase):
    """Grease Pencil shader effect rename remaps object FCurves and drivers."""

    def setUp(self) -> None:
        super().setUp()
        bpy.ops.wm.read_homefile(use_factory_startup=True)
        self.gp = bpy.data.grease_pencils.new("TestGP")
        self.gp_obj = bpy.data.objects.new("TestGPObj", self.gp)
        bpy.context.scene.collection.objects.link(self.gp_obj)
        bpy.context.view_layer.objects.active = self.gp_obj
        self.fx = self.gp_obj.shader_effects.new("BlurFX", 'FX_BLUR')
        self.other_fx = self.gp_obj.shader_effects.new("WaveFX", 'FX_WAVE')
        self.driver_obj = bpy.data.objects.new("ShaderFxDriverCarrier", None)
        bpy.context.scene.collection.objects.link(self.driver_obj)

    def test_rename_shader_fx_animation_and_driver(self) -> None:
        self.fx.keyframe_insert("samples")
        self.other_fx.keyframe_insert("amplitude")
        fcurves = _channelbag_fcurves(self.gp_obj)
        paths = {fcu.data_path for fcu in fcurves}
        self.assertEqual(
            paths,
            {
                'shader_effects["BlurFX"].samples',
                'shader_effects["WaveFX"].amplitude',
            },
        )

        fcu = self.driver_obj.driver_add("location", 0)
        _set_up_driver(fcu.driver, self.gp_obj, 'shader_effects["BlurFX"].samples')

        self.fx.name = "BlurFX_Renamed"

        paths = {curve.data_path for curve in fcurves}
        self.assertEqual(
            paths,
            {
                'shader_effects["BlurFX_Renamed"].samples',
                'shader_effects["WaveFX"].amplitude',
            },
        )
        self.assertEqual(
            fcu.driver.variables[0].targets[0].data_path,
            'shader_effects["BlurFX_Renamed"].samples',
        )


class GreasePencilLayerRenameTest(unittest.TestCase):
    """Grease Pencil layer rename remaps FCurves and driver targets under layers[...]."""

    def setUp(self) -> None:
        super().setUp()
        bpy.ops.wm.read_homefile(use_factory_startup=True)
        self.gp = bpy.data.grease_pencils.new("TestGPAnim")
        self.layer = self.gp.layers.new("GPLayerA")
        self.other_layer = self.gp.layers.new("GPLayerB")
        self.driver_obj = bpy.data.objects.new("GPLayerDriverCarrier", None)
        bpy.context.scene.collection.objects.link(self.driver_obj)

    def test_rename_gp_layer_animation_and_driver(self) -> None:
        self.gp.keyframe_insert(data_path='layers["GPLayerA"].opacity')
        self.gp.keyframe_insert(data_path='layers["GPLayerB"].opacity')
        fcurves = _channelbag_fcurves(self.gp)
        paths = {fcu.data_path for fcu in fcurves}
        self.assertEqual(
            paths,
            {'layers["GPLayerA"].opacity', 'layers["GPLayerB"].opacity'},
        )

        fcu = self.driver_obj.driver_add("location", 0)
        _set_up_driver(fcu.driver, self.gp, 'layers["GPLayerA"].opacity')

        self.layer.name = "GPLayerA_Renamed"

        paths = {curve.data_path for curve in fcurves}
        self.assertEqual(
            paths,
            {'layers["GPLayerA_Renamed"].opacity', 'layers["GPLayerB"].opacity'},
        )
        self.assertEqual(
            fcu.driver.variables[0].targets[0].data_path,
            'layers["GPLayerA_Renamed"].opacity',
        )


class ViewLayerRenameTest(unittest.TestCase):
    """Scene view-layer rename remaps view_layers[...] FCurves and drivers."""

    def setUp(self) -> None:
        super().setUp()
        bpy.ops.wm.read_homefile(use_factory_startup=True)
        self.scene = bpy.context.scene
        # Factory startup already has one view layer; add a second so remap is selective.
        self.vl_a = self.scene.view_layers.new("VL_A")
        self.vl_b = self.scene.view_layers.new("VL_B")
        self.driver_obj = bpy.data.objects.new("ViewLayerDriverCarrier", None)
        self.scene.collection.objects.link(self.driver_obj)

    def test_rename_view_layer_animation_and_driver(self) -> None:
        self.scene.keyframe_insert(data_path='view_layers["VL_A"].use')
        self.scene.keyframe_insert(data_path='view_layers["VL_B"].use')
        fcurves = _channelbag_fcurves(self.scene)
        paths = {fcu.data_path for fcu in fcurves}
        self.assertEqual(
            paths,
            {'view_layers["VL_A"].use', 'view_layers["VL_B"].use'},
        )

        fcu = self.driver_obj.driver_add("location", 0)
        _set_up_driver(fcu.driver, self.scene, 'view_layers["VL_A"].use')

        self.vl_a.name = "VL_A_Renamed"

        paths = {curve.data_path for curve in fcurves}
        self.assertEqual(
            paths,
            {'view_layers["VL_A_Renamed"].use', 'view_layers["VL_B"].use'},
        )
        self.assertEqual(
            fcu.driver.variables[0].targets[0].data_path,
            'view_layers["VL_A_Renamed"].use',
        )


if __name__ == "__main__":
    import sys
    sys.argv = [__file__] + (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    unittest.main()
