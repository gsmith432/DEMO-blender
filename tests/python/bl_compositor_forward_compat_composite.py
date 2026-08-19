# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: Apache-2.0

"""Regression: compositor forward-compat Composite node has a non-zero width.

``617adc13dea`` fixed saving compositor node groups for Blender 4.5. The
deprecated Composite node written for forward compatibility previously used
``version_node_add_unknown(..., false)`` without width/height, so 4.5 opened
the node with width 0. The writer now passes explicit 140x100 dimensions.

This test saves a 5.x compositor group and inspects the on-disk ``bNode`` DNA
for ``CompositorNodeComposite`` so a regression does not require Blender 4.5.

# ./blender.bin --background --factory-startup \\
#   --python tests/python/bl_compositor_forward_compat_composite.py -- --verbose
"""

__all__ = (
    "main",
)

import pathlib
import sys
import tempfile
import unittest

import bpy


def _blendfile_module():
    """Load Blender's in-tree blendfile DNA reader (needs Blender's Python)."""
    root = pathlib.Path(__file__).resolve().parents[2]
    tools_modules = root / "tools" / "modules"
    scripts_modules = root / "scripts" / "modules"
    for path in (tools_modules, scripts_modules):
        path_str = str(path)
        if path_str not in sys.path:
            sys.path.insert(0, path_str)
    import blendfile
    return blendfile


def _save_compositor_group_blend(path: str) -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    tree = bpy.data.node_groups.new("CompForwardCompat", "CompositorNodeTree")
    tree.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    scene.compositing_node_group = tree

    rgb = tree.nodes.new("CompositorNodeRGB")
    group_output = tree.nodes.new("NodeGroupOutput")
    group_output.location = (200.0, 100.0)
    tree.links.new(rgb.outputs[0], group_output.inputs[0])

    bpy.ops.wm.save_as_mainfile(filepath=path)


def _composite_nodes_from_blend(path: str) -> list[tuple[str, float, float]]:
    blendfile = _blendfile_module()
    found = []
    with blendfile.open_blend(path) as blend:
        bnode_index = blend.sdna_index_from_id[b'bNode']
        for block in blend.blocks:
            if block.sdna_index != bnode_index:
                continue
            idname = block.get(b'idname')
            if isinstance(idname, bytes):
                idname = idname.split(b'\0', 1)[0].decode()
            if idname != 'CompositorNodeComposite':
                continue
            found.append((idname, float(block.get(b'width')), float(block.get(b'height'))))
    return found


class TestCompositorForwardCompatComposite(unittest.TestCase):
    def test_forward_compat_composite_node_has_default_size(self):
        with tempfile.TemporaryDirectory(prefix="bl_comp_fwd_") as tmp:
            path = str(pathlib.Path(tmp) / "compositor_forward.blend")
            _save_compositor_group_blend(path)
            composites = _composite_nodes_from_blend(path)

        self.assertEqual(
            len(composites),
            1,
            f"expected exactly one forward-compat Composite node, got {composites!r}",
        )
        _idname, width, height = composites[0]
        self.assertEqual(width, 140.0, f"Composite width should be 140, got {width}")
        self.assertEqual(height, 100.0, f"Composite height should be 100, got {height}")


def main():
    import sys
    sys.argv = [__file__] + (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    unittest.main()


if __name__ == "__main__":
    main()
