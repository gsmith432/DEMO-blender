# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: Apache-2.0

"""Regression: compositor renders scenes referenced inside node groups.

``a939b4a6a24`` made the render pipeline discover Render Layers / Cryptomatte
scenes nested under compositor group nodes. Before that, only top-level nodes
were scanned, so nested multi-scene composites silently skipped the extra
engine pass and produced empty / wrong output.

These headless cases use Workbench + CPU compositor at low resolution so the
suite stays fast and independent of EEVEE/Vulkan.

# ./blender.bin --background --factory-startup \\
#   --python tests/python/bl_compositor_nested_scenes.py -- --verbose
"""

__all__ = (
    "main",
)

import glob
import os
import sys
import tempfile
import unittest

import bpy


def _center_rgb(image_path: str) -> tuple[float, float, float]:
    image = bpy.data.images.load(image_path)
    try:
        width, height = image.size
        pixels = list(image.pixels)
        index = ((height // 2) * width + (width // 2)) * image.channels
        return (pixels[index], pixels[index + 1], pixels[index + 2])
    finally:
        bpy.data.images.remove(image)


def _is_reddish(rgb: tuple[float, float, float]) -> bool:
    red, green, blue = rgb
    return red > 0.5 and red > green and red > blue


def _is_near_black(rgb: tuple[float, float, float], epsilon: float = 0.02) -> bool:
    return all(channel <= epsilon for channel in rgb)


def _setup_main_and_secondary(secondary_color=(1.0, 0.0, 0.0)):
    bpy.ops.wm.read_factory_settings(use_empty=True)

    secondary = bpy.data.scenes.new("Secondary")
    main = bpy.data.scenes.new("Main")

    for scene, cam_name in ((main, "MainCam"), (secondary, "SecCam")):
        camera_data = bpy.data.cameras.new(cam_name)
        camera = bpy.data.objects.new(cam_name, camera_data)
        camera.location = (0.0, -6.0, 0.0)
        camera.rotation_euler = (1.5708, 0.0, 0.0)
        scene.collection.objects.link(camera)
        scene.camera = camera

    bpy.context.window.scene = secondary
    bpy.ops.mesh.primitive_cube_add(location=(0.0, 0.0, 0.0))

    bpy.context.window.scene = main
    for scene in (main, secondary):
        scene.render.resolution_x = 48
        scene.render.resolution_y = 48
        scene.render.resolution_percentage = 100
        scene.render.engine = 'BLENDER_WORKBENCH'
        scene.display.shading.light = 'FLAT'
        scene.display.shading.color_type = 'SINGLE'
        scene.display.shading.single_color = (
            secondary_color if scene == secondary else (0.0, 0.0, 1.0)
        )

    main.render.compositor_device = 'CPU'
    main.render.use_compositing = True
    main.render.use_sequencer = False
    return main, secondary


def _new_compositor_tree(name: str) -> bpy.types.NodeTree:
    tree = bpy.data.node_groups.new(name, 'CompositorNodeTree')
    tree.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    return tree


def _link_group_output(tree: bpy.types.NodeTree, from_socket) -> None:
    group_output = tree.nodes.new("NodeGroupOutput")
    tree.links.new(from_socket, group_output.inputs[0])


def _render_still(scene: bpy.types.Scene) -> tuple[float, float, float]:
    outdir = tempfile.mkdtemp(prefix="bl_compositor_nested_")
    scene.render.filepath = os.path.join(outdir, "frame")
    result = bpy.ops.render.render(write_still=True)
    if result != {'FINISHED'}:
        raise RuntimeError(f"render.render returned {result!r}")
    files = glob.glob(os.path.join(outdir, "*"))
    if not files:
        raise RuntimeError(f"no render output written under {outdir}")
    return _center_rgb(files[0])


def _nested_rlayers_tree(secondary: bpy.types.Scene, depth: int) -> bpy.types.NodeTree:
    """Build ``depth`` nested compositor groups whose leaf is RLayers(secondary)."""
    leaf = _new_compositor_tree("CompNestedLeaf")
    render_layers = leaf.nodes.new("CompositorNodeRLayers")
    render_layers.scene = secondary
    _link_group_output(leaf, render_layers.outputs["Image"])

    tree = leaf
    for index in range(depth):
        wrapper = _new_compositor_tree(f"CompNestedWrap{index}")
        group = wrapper.nodes.new("CompositorNodeGroup")
        group.node_tree = tree
        _link_group_output(wrapper, group.outputs[0])
        tree = wrapper
    return tree


class TestCompositorNestedScenes(unittest.TestCase):
    def test_single_nested_group_renders_secondary_scene(self):
        main, secondary = _setup_main_and_secondary()
        main.compositing_node_group = _nested_rlayers_tree(secondary, depth=1)
        rgb = _render_still(main)
        self.assertTrue(
            _is_reddish(rgb),
            f"expected secondary (red) Workbench color through nested group, got {rgb}",
        )

    def test_double_nested_group_renders_secondary_scene(self):
        main, secondary = _setup_main_and_secondary()
        main.compositing_node_group = _nested_rlayers_tree(secondary, depth=2)
        rgb = _render_still(main)
        self.assertTrue(
            _is_reddish(rgb),
            f"expected secondary (red) through two group levels, got {rgb}",
        )

    def test_muted_nested_group_does_not_use_secondary_scene(self):
        # If discovery ignored mute flags, the secondary render would still tint output.
        main, secondary = _setup_main_and_secondary()
        root = _new_compositor_tree("CompMutedRoot")
        main.compositing_node_group = root

        inner = _new_compositor_tree("CompMutedInner")
        render_layers = inner.nodes.new("CompositorNodeRLayers")
        render_layers.scene = secondary
        _link_group_output(inner, render_layers.outputs["Image"])

        rgb_node = root.nodes.new("CompositorNodeRGB")
        rgb_node.outputs[0].default_value = (0.0, 0.0, 0.0, 1.0)
        group = root.nodes.new("CompositorNodeGroup")
        group.node_tree = inner
        group.mute = True
        _link_group_output(root, rgb_node.outputs[0])

        rgb = _render_still(main)
        self.assertTrue(
            _is_near_black(rgb),
            f"muted nested RLayers must not drive composite; got {rgb}",
        )


def main():
    argv = [sys.argv[0]]
    if '--' in sys.argv:
        argv += sys.argv[sys.argv.index('--') + 1:]
    unittest.main(argv=argv, verbosity=2)


if __name__ == "__main__":
    main()
