# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: Apache-2.0

# Regression coverage for sequencer editor creation defaults (#161774).
#
# ./blender.bin --background --factory-startup --python tests/python/bl_sequencer_editor_defaults.py -- --verbose

__all__ = (
    "main",
)

import unittest

import bpy


class TestSequencerEditorDefaults(unittest.TestCase):
    """New SEQUENCE_EDITOR spaces must enable composition guides and metadata.

    #161774: sequencer_create omitted SEQ_PREVIEW_SHOW_COMPOSITION_GUIDES (and
    metadata) so newly opened VSE preview editors hid guides by default.
    """

    def _first_area(self, area_type):
        for area in bpy.context.screen.areas:
            if area.type == area_type:
                return area
        self.fail(f"No area of type {area_type!r} in factory startup")

    def test_new_sequence_editor_enables_composition_guides_and_metadata(self):
        bpy.ops.wm.read_factory_settings(use_empty=False)
        area = self._first_area('VIEW_3D')
        area.type = 'SEQUENCE_EDITOR'

        space = area.spaces.active
        self.assertEqual(space.type, 'SEQUENCE_EDITOR')
        overlay = space.preview_overlay
        self.assertTrue(
            overlay.show_composition_guides,
            "New sequencer editors must enable composition guides by default",
        )
        self.assertTrue(
            overlay.show_metadata,
            "New sequencer editors must enable preview metadata by default",
        )

    def test_second_new_sequence_editor_matches_defaults(self):
        # Changing a different area type exercises sequencer_create again.
        bpy.ops.wm.read_factory_settings(use_empty=False)
        area = self._first_area('OUTLINER')
        area.type = 'SEQUENCE_EDITOR'
        overlay = area.spaces.active.preview_overlay
        self.assertTrue(overlay.show_composition_guides)
        self.assertTrue(overlay.show_metadata)


def main():
    import sys
    sys.argv = [__file__] + (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    unittest.main()


if __name__ == "__main__":
    main()
