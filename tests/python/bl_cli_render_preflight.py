# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: Apache-2.0

"""
Regression tests for CLI / operator render preflight (`RE_is_rendering_allowed`).

``a55f08354a8`` made CLI ``-f`` / ``-a`` consult the same preflight as the render
operator so a missing camera rejects the render instead of starting one.

These tests assert that rejection path: the operator errors, and CLI frame
render writes no output files. Exit-code / stop-later-args hardening is tracked
separately (draft PR #18) and is intentionally not asserted here.

# ./blender.bin --background --factory-startup --python tests/python/bl_cli_render_preflight.py
"""

import os
import subprocess
import tempfile
import unittest

import bpy


class TestRenderOperatorPreflight(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=False)
        for obj in list(bpy.data.objects):
            if obj.type == 'CAMERA':
                bpy.data.objects.remove(obj, do_unlink=True)
        bpy.context.scene.camera = None

    def test_render_operator_rejects_missing_camera(self):
        with self.assertRaisesRegex(RuntimeError, "no camera"):
            bpy.ops.render.render(write_still=False)


class TestCLIRenderPreflight(unittest.TestCase):
    def test_cli_frame_render_skips_output_without_camera(self):
        blender = bpy.app.binary_path
        self.assertTrue(blender, "bpy.app.binary_path must point at the Blender binary")

        with tempfile.TemporaryDirectory() as tmp:
            blend_path = os.path.join(tmp, "nocamera.blend")
            out_pattern = os.path.join(tmp, "frame_#")

            prepare = (
                "import bpy;"
                "[bpy.data.objects.remove(o, do_unlink=True) "
                "for o in list(bpy.data.objects) if o.type == 'CAMERA'];"
                "bpy.context.scene.camera = None;"
                f"bpy.ops.wm.save_as_mainfile(filepath=r'{blend_path}')"
            )
            prep = subprocess.run(
                [blender, "--background", "--factory-startup", "--python-expr", prepare],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(prep.returncode, 0, prep.stderr or prep.stdout)
            self.assertTrue(os.path.exists(blend_path))

            render = subprocess.run(
                [
                    blender,
                    "--background",
                    "--factory-startup",
                    blend_path,
                    "-o",
                    out_pattern,
                    "-f",
                    "1",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            combined = (render.stdout or "") + (render.stderr or "")
            self.assertIn("No camera found", combined)

            written = [
                name for name in os.listdir(tmp)
                if name.startswith("frame_") and name != "nocamera.blend"
            ]
            self.assertEqual(
                written,
                [],
                f"Rejected CLI render must not write frames, found: {written}",
            )


if __name__ == "__main__":
    import sys
    sys.argv = [__file__] + (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    unittest.main()
