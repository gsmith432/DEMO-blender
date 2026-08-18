# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: Apache-2.0

"""Regression: Grease Pencil join remaps layer animation paths.

When joining Grease Pencil objects whose layer names collide, the join
operator renames incoming layers and must rewrite F-Curve ``data_path`` values
that reference ``layers[...]``. Without that remap, keyframes silently drive
the wrong layer (or nothing).

This covers the F-Curve half of the join animation-mapping path fixed around
``aacbf2815e1`` (driver-target remapping uses the same layer name map).

# ./blender.bin --background --factory-startup \\
#   --python tests/python/bl_grease_pencil_join_layer_anim.py -- --verbose
"""

__all__ = (
    "main",
)

import sys
import unittest

import bpy


def _channelbag(animated_id: bpy.types.ID) -> bpy.types.ActionChannelbag:
    action = animated_id.animation_data.action
    action_slot = animated_id.animation_data.action_slot
    channelbag = action.layers[0].strips[0].channelbag(action_slot)
    assert channelbag is not None
    return channelbag


def _make_gp_object(name: str, layer_name: str) -> tuple[bpy.types.Object, bpy.types.GreasePencil]:
    gp = bpy.data.grease_pencils.new(name)
    obj = bpy.data.objects.new(name, gp)
    bpy.context.collection.objects.link(obj)
    layer = gp.layers.new(layer_name)
    layer.frames.new(1)
    return obj, gp


class GreasePencilJoinLayerAnimTest(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def test_join_renames_layer_fcurve_paths(self):
        dst_obj, dst_gp = _make_gp_object("GP_Dst", "Layer")
        src_obj, src_gp = _make_gp_object("GP_Src", "Layer")

        src_layer = src_gp.layers["Layer"]
        src_layer.opacity = 0.25
        src_gp.keyframe_insert(data_path='layers["Layer"].opacity', frame=1)
        src_layer.opacity = 0.75
        src_gp.keyframe_insert(data_path='layers["Layer"].opacity', frame=10)

        before_paths = [fcurve.data_path for fcurve in _channelbag(src_gp).fcurves]
        self.assertEqual(before_paths, ['layers["Layer"].opacity'])

        bpy.context.view_layer.objects.active = dst_obj
        dst_obj.select_set(True)
        src_obj.select_set(True)
        self.assertEqual(bpy.ops.object.join(), {'FINISHED'})

        self.assertEqual([layer.name for layer in dst_gp.layers], ["Layer", "Layer.001"])

        after_paths = [fcurve.data_path for fcurve in _channelbag(dst_gp).fcurves]
        self.assertEqual(
            after_paths,
            ['layers["Layer.001"].opacity'],
            "Join must rewrite layer F-Curve paths to the renamed layer",
        )

        bpy.context.scene.frame_set(1)
        self.assertAlmostEqual(dst_gp.layers["Layer.001"].opacity, 0.25)
        bpy.context.scene.frame_set(10)
        self.assertAlmostEqual(dst_gp.layers["Layer.001"].opacity, 0.75)
        # Destination's original layer must remain unaffected by remapped keys.
        self.assertAlmostEqual(dst_gp.layers["Layer"].opacity, 1.0)

    def test_join_without_name_collision_keeps_path(self):
        dst_obj, dst_gp = _make_gp_object("GP_Dst", "Base")
        src_obj, src_gp = _make_gp_object("GP_Src", "Detail")

        src_layer = src_gp.layers["Detail"]
        src_layer.opacity = 0.4
        src_gp.keyframe_insert(data_path='layers["Detail"].opacity', frame=1)

        bpy.context.view_layer.objects.active = dst_obj
        dst_obj.select_set(True)
        src_obj.select_set(True)
        self.assertEqual(bpy.ops.object.join(), {'FINISHED'})

        self.assertEqual([layer.name for layer in dst_gp.layers], ["Base", "Detail"])
        after_paths = [fcurve.data_path for fcurve in _channelbag(dst_gp).fcurves]
        self.assertEqual(after_paths, ['layers["Detail"].opacity'])

        bpy.context.scene.frame_set(1)
        self.assertAlmostEqual(dst_gp.layers["Detail"].opacity, 0.4)


def main():
    import argparse

    argv = [sys.argv[0]]
    if "--" in sys.argv:
        argv.extend(sys.argv[sys.argv.index("--") + 1:])

    parser = argparse.ArgumentParser()
    parser.add_argument("--verbose", action="store_true")
    args, remaining = parser.parse_known_args(argv[1:])

    unittest_args = [argv[0], *remaining]
    if args.verbose:
        unittest_args.insert(1, "-v")
    unittest.main(argv=unittest_args, exit=True)


if __name__ == "__main__":
    main()
