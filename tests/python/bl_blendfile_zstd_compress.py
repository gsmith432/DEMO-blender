# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: Apache-2.0

"""
Regression coverage for threaded ZSTD blendfile compression (``fc8a33ad090``).

Existing blendfile IO tests almost always save with ``compress=False``. The
rewrite of ``ZstdWriteWrap`` changed how compression tasks and ordered frame
writes interact; these cases exercise the compressed writer with enough data
to produce multiple ZSTD frames (chunk size is 1 MiB) and verify a clean
round-trip.

Usage:
  blender --background --factory-startup --python \\
    tests/python/bl_blendfile_zstd_compress.py -- --verbose
"""
__all__ = (
    "main",
)

import os
import sys
import tempfile
import unittest

import bmesh
import bpy

# ZSTD_CHUNK_SIZE in writefile.cc is 1 MiB. A dense mesh + float attribute
# produces a multi-frame compressed file without relying on image packing.
_GRID_SEGMENTS = 256
_ZSTD_MAGIC = b"\x28\xb5\x2f\xfd"


class TestBlendFileZstdCompress(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self._tmpdir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self._tmpdir.name, "zstd_roundtrip.blend")

    def tearDown(self):
        self._tmpdir.cleanup()

    def _populate_compressible_mesh(self):
        mesh = bpy.data.meshes.new("ZstdMesh")
        bm = bmesh.new()
        bmesh.ops.create_grid(
            bm,
            x_segments=_GRID_SEGMENTS,
            y_segments=_GRID_SEGMENTS,
            size=1.0,
        )
        bm.to_mesh(mesh)
        bm.free()
        mesh.use_fake_user = True

        attr = mesh.attributes.new(name="bulk", type='FLOAT', domain='POINT')
        values = [float((i * 13) % 97) for i in range(len(mesh.vertices))]
        attr.data.foreach_set("value", values)

        for i in range(20):
            extra = bpy.data.meshes.new(f"ZstdExtra{i:02d}")
            extra.use_fake_user = True
            mat = bpy.data.materials.new(f"ZstdMat{i:02d}")
            mat.use_fake_user = True

        return mesh.name, len(mesh.vertices), values[0], values[1], values[100]

    def test_compressed_save_writes_zstd_and_reloads(self):
        mesh_name, nverts, v0, v1, v100 = self._populate_compressible_mesh()

        bpy.ops.wm.save_as_mainfile(
            filepath=self.path,
            check_existing=False,
            compress=True,
        )

        self.assertTrue(os.path.isfile(self.path))
        size = os.path.getsize(self.path)
        # Must be large enough that multiple 1 MiB ZSTD frames were produced.
        self.assertGreater(size, 1024 * 1024)
        self.assertLess(size, 20 * 1024 * 1024)

        with open(self.path, "rb") as fh:
            magic = fh.read(4)
        self.assertEqual(
            magic,
            _ZSTD_MAGIC,
            "compress=True must write a ZSTD seekable blendfile",
        )

        bpy.ops.wm.open_mainfile(filepath=self.path, load_ui=False)

        self.assertIn(mesh_name, bpy.data.meshes)
        mesh = bpy.data.meshes[mesh_name]
        self.assertEqual(len(mesh.vertices), nverts)
        self.assertIn("bulk", mesh.attributes)

        reloaded = [0.0] * nverts
        mesh.attributes["bulk"].data.foreach_get("value", reloaded)
        self.assertEqual(reloaded[0], v0)
        self.assertEqual(reloaded[1], v1)
        self.assertEqual(reloaded[100], v100)

        mesh_names = {m.name for m in bpy.data.meshes}
        mat_names = {m.name for m in bpy.data.materials}
        for i in range(20):
            self.assertIn(f"ZstdExtra{i:02d}", mesh_names)
            self.assertIn(f"ZstdMat{i:02d}", mat_names)

    def test_compressed_save_empty_file_roundtrip(self):
        # Small-file path still uses ZstdWriteWrap; must not hang or corrupt.
        bpy.ops.wm.save_as_mainfile(
            filepath=self.path,
            check_existing=False,
            compress=True,
        )
        with open(self.path, "rb") as fh:
            self.assertEqual(fh.read(4), _ZSTD_MAGIC)
        bpy.ops.wm.open_mainfile(filepath=self.path, load_ui=False)
        self.assertIsNotNone(bpy.context.scene)


def main():
    argv = [sys.argv[0]]
    if "--" in sys.argv:
        argv += sys.argv[sys.argv.index("--") + 1:]
    unittest.main(argv=argv)


if __name__ == "__main__":
    main()
