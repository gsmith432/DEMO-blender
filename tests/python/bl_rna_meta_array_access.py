# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Regression coverage for RNA meta-data PointerRNA array access (#161362).

Introspecting RNA type definitions must not treat STRUCT_RNA_DEFINITION
PointerRNAs as instance data when reading array length / dimensions.
"""

import unittest

import bpy


class RnaMetaArrayAccessTest(unittest.TestCase):
    def test_meta_struct_array_properties_do_not_crash(self) -> None:
        # Types known to expose dynamic-length and fixed array properties.
        type_names = (
            "Object",
            "Mesh",
            "Scene",
            "Material",
            "Node",
            "NodeTree",
            "PoseBone",
            "Constraint",
            "Modifier",
        )
        seen_arrays = 0
        for type_name in type_names:
            srna = getattr(bpy.types, type_name).bl_rna
            for prop in srna.properties:
                # Touching these on the Property definition itself must succeed.
                self.assertTrue(prop.identifier)
                _ = prop.type
                # POINTER/COLLECTION/STRING/ENUM wrappers do not expose array accessors.
                if not hasattr(prop, "is_array"):
                    continue
                _ = prop.is_array
                if not prop.is_array:
                    continue
                seen_arrays += 1
                length = prop.array_length
                dims = tuple(prop.array_dimensions)
                self.assertGreaterEqual(length, 0)
                self.assertEqual(len(dims), 3)
                # Fixed-length arrays should report a positive length from meta data.
                if prop.type in {'FLOAT', 'INT', 'BOOLEAN'} and length > 0:
                    self.assertGreaterEqual(sum(1 for d in dims if d > 0), 1)

        self.assertGreater(seen_arrays, 0, "Expected at least one array property among sampled types")

    def test_instance_array_access_still_works(self) -> None:
        # Sanity: the meta-data guard must not break normal instance array reads.
        bpy.ops.wm.read_homefile(use_factory_startup=True)
        obj = bpy.data.objects["Cube"]
        self.assertEqual(len(obj.location), 3)
        self.assertEqual(len(obj.scale), 3)
        matrix = obj.matrix_world
        self.assertEqual(len(matrix), 4)
        self.assertEqual(len(matrix[0]), 4)


if __name__ == "__main__":
    import sys
    sys.argv = [__file__] + (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    unittest.main()
