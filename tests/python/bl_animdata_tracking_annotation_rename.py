# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Regression coverage for AnimData path remapping on rename.

Covers:
- MovieClip tracking track rename (camera object + non-camera tracking object)
- Annotation layer rename (`info` / layers[...])

Track rename previously used an RNA-path prefix that omitted ``.tracks``, so
``BKE_animdata_fix_paths`` never matched keyframed
``tracking.objects[...].tracks[...]`` paths. Annotation layer rename already
called the remap helper but had no automated coverage.
"""

from __future__ import annotations

import pathlib
import struct
import tempfile
import unittest
import zlib

import bpy


def _write_tiny_png(path: pathlib.Path, width: int = 16, height: int = 16) -> None:
    """Write a minimal RGB PNG without third-party dependencies."""

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(
            ">I", zlib.crc32(tag + data) & 0xFFFFFFFF
        )

    raw = b"".join(b"\x00" + bytes((255, 0, 0)) * width for _ in range(height))
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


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


class MovieClipTrackRenameTest(unittest.TestCase):
    """Track rename must remap tracking.objects[...].tracks[...] FCurves and drivers."""

    def setUp(self) -> None:
        super().setUp()
        bpy.ops.wm.read_homefile(use_factory_startup=True)

        self._tmpdir = tempfile.TemporaryDirectory()
        png_path = pathlib.Path(self._tmpdir.name) / "clip.png"
        _write_tiny_png(png_path)

        self.clip = bpy.data.movieclips.load(filepath=str(png_path))
        self.track_a = self.clip.tracking.tracks.new(name="TrackA", frame=1)
        self.track_b = self.clip.tracking.tracks.new(name="TrackB", frame=1)

        self.driver_obj = bpy.data.objects.new("TrackDriverCarrier", None)
        bpy.context.scene.collection.objects.link(self.driver_obj)

    def tearDown(self) -> None:
        self._tmpdir.cleanup()
        super().tearDown()

    def test_rename_camera_track_animation_and_driver(self) -> None:
        self.track_a.keyframe_insert("weight")
        self.track_b.keyframe_insert("weight")
        fcurves = _channelbag_fcurves(self.clip)
        paths = {fcu.data_path for fcu in fcurves}
        self.assertEqual(
            paths,
            {
                'tracking.objects["Camera"].tracks["TrackA"].weight',
                'tracking.objects["Camera"].tracks["TrackB"].weight',
            },
        )

        fcu = self.driver_obj.driver_add("location", 0)
        _set_up_driver(
            fcu.driver,
            self.clip,
            'tracking.objects["Camera"].tracks["TrackA"].weight',
        )

        self.track_a.name = "TrackA_Renamed"

        paths = {fcu.data_path for fcu in fcurves}
        self.assertEqual(
            paths,
            {
                'tracking.objects["Camera"].tracks["TrackA_Renamed"].weight',
                'tracking.objects["Camera"].tracks["TrackB"].weight',
            },
        )
        self.assertEqual(
            fcu.driver.variables[0].targets[0].data_path,
            'tracking.objects["Camera"].tracks["TrackA_Renamed"].weight',
        )

    def test_rename_object_track_animation_and_driver(self) -> None:
        tracking_obj = self.clip.tracking.objects.new("ObjectA")
        obj_track_a = tracking_obj.tracks.new(name="ObjTrackA", frame=1)
        obj_track_b = tracking_obj.tracks.new(name="ObjTrackB", frame=1)

        obj_track_a.keyframe_insert("weight")
        obj_track_b.keyframe_insert("weight")
        fcurves = _channelbag_fcurves(self.clip)
        paths = {fcu.data_path for fcu in fcurves}
        self.assertEqual(
            paths,
            {
                'tracking.objects["ObjectA"].tracks["ObjTrackA"].weight',
                'tracking.objects["ObjectA"].tracks["ObjTrackB"].weight',
            },
        )

        fcu = self.driver_obj.driver_add("location", 1)
        _set_up_driver(
            fcu.driver,
            self.clip,
            'tracking.objects["ObjectA"].tracks["ObjTrackA"].weight',
        )

        obj_track_a.name = "ObjTrackA_Renamed"

        paths = {fcu.data_path for fcu in fcurves}
        self.assertEqual(
            paths,
            {
                'tracking.objects["ObjectA"].tracks["ObjTrackA_Renamed"].weight',
                'tracking.objects["ObjectA"].tracks["ObjTrackB"].weight',
            },
        )
        self.assertEqual(
            fcu.driver.variables[0].targets[0].data_path,
            'tracking.objects["ObjectA"].tracks["ObjTrackA_Renamed"].weight',
        )


class AnnotationLayerRenameTest(unittest.TestCase):
    """Annotation layer rename must remap layers[...] FCurves and same-ID drivers.

    Cross-ID drivers that target Annotation datablocks are avoided here: after
    such drivers exist, ``wm.read_homefile`` can abort in the depsgraph builder
    (legacy GP / Annotation ID handling). Same-ID driver ``data_path`` remapping
    still exercises the rename helper.
    """

    def setUp(self) -> None:
        super().setUp()
        bpy.ops.wm.read_homefile(use_factory_startup=True)

        self.annotation = bpy.data.annotations.new("TestAnnotation")
        self.layer_a = self.annotation.layers.new(name="LayerA")
        self.layer_b = self.annotation.layers.new(name="LayerB")

    def test_rename_annotation_layer_animation_and_driver(self) -> None:
        # ``lock`` remains animatable on AnnotationLayer; opacity/color are not.
        self.layer_a.keyframe_insert("lock")
        self.layer_b.keyframe_insert("lock")
        fcurves = _channelbag_fcurves(self.annotation)
        paths = {fcu.data_path for fcu in fcurves}
        self.assertEqual(paths, {'layers["LayerA"].lock', 'layers["LayerB"].lock'})

        driver_fcu = self.annotation.driver_add('layers["LayerA"].lock')
        self.assertEqual(driver_fcu.data_path, 'layers["LayerA"].lock')

        # Name property RNA id is ``info`` (also the struct name property).
        self.layer_a.info = "LayerA_Renamed"

        paths = {fcu.data_path for fcu in fcurves}
        self.assertEqual(paths, {'layers["LayerA_Renamed"].lock', 'layers["LayerB"].lock'})
        self.assertEqual(driver_fcu.data_path, 'layers["LayerA_Renamed"].lock')


if __name__ == "__main__":
    import sys

    sys.argv = [__file__] + (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    unittest.main()
