import unittest

from src.hash_table import HashTable
from src.linear_probing import LinearProbingHashTable


class SharedHashTableInterfaceTests(unittest.TestCase):
    table_types = (HashTable, LinearProbingHashTable)

    def test_read_update_membership_get_and_delete(self):
        for table_type in self.table_types:
            with self.subTest(table_type=table_type.__name__):
                table = table_type(97, max_load=None)
                table["alpha"] = 1
                self.assertEqual(table["alpha"], 1)
                self.assertIn("alpha", table)
                self.assertEqual(table.get("missing", "fallback"), "fallback")

                table["alpha"] = 2
                self.assertEqual(table["alpha"], 2)
                self.assertEqual(len(table), 1)

                del table["alpha"]
                self.assertNotIn("alpha", table)
                self.assertEqual(len(table), 0)

    def test_missing_keys_raise_key_error(self):
        for table_type in self.table_types:
            with self.subTest(table_type=table_type.__name__):
                table = table_type()
                with self.assertRaises(KeyError):
                    _ = table["missing"]
                with self.assertRaises(KeyError):
                    del table["missing"]

    def test_non_string_keys_raise_type_error(self):
        for table_type in self.table_types:
            with self.subTest(table_type=table_type.__name__):
                table = table_type()
                with self.assertRaises(TypeError):
                    table[1] = "value"
                with self.assertRaises(TypeError):
                    _ = table[1]
                with self.assertRaises(TypeError):
                    _ = 1 in table
                with self.assertRaises(TypeError):
                    table.get(1)
                with self.assertRaises(TypeError):
                    del table[1]

    def test_invalid_capacities_raise_value_error(self):
        for table_type in self.table_types:
            for capacity in (0, -1, 1.5, "4", None):
                with self.subTest(
                    table_type=table_type.__name__,
                    capacity=capacity,
                ):
                    with self.assertRaises(ValueError):
                        table_type(capacity)


class LinearProbingHashTableTests(unittest.TestCase):
    def test_default_capacity_and_horner_hash(self):
        table = LinearProbingHashTable()
        self.assertEqual(len(table._slots), 97)

        table["ab"] = "value"
        expected = (31 * ord("a") + ord("b")) % 97
        self.assertEqual(table._slots[expected].key, "ab")

    def test_probe_wraps_from_last_slot_to_zero(self):
        table = LinearProbingHashTable(5, max_load=None)
        for key in ("c", "h", "m"):
            table[key] = key.upper()

        self.assertEqual(table._slots[4].key, "c")
        self.assertEqual(table._slots[0].key, "h")
        self.assertEqual(table._slots[1].key, "m")
        self.assertEqual([table[key] for key in ("c", "h", "m")], ["C", "H", "M"])

    def test_deleting_a_collision_keeps_the_cluster_reachable(self):
        table = LinearProbingHashTable(7, max_load=None)
        for key in ("a", "h", "o"):
            table[key] = key.upper()

        del table["h"]

        self.assertEqual(table["a"], "A")
        self.assertEqual(table["o"], "O")
        self.assertNotIn("h", table)
        self.assertEqual(len(table), 2)

    def test_resize_when_load_exceeds_half(self):
        table = LinearProbingHashTable(5)
        table["first"] = 1
        table["second"] = 2

        self.assertEqual(len(table._slots), 5)
        table["third"] = 3

        self.assertEqual(len(table._slots), 11)
        self.assertEqual([table[key] for key in ("first", "second", "third")], [1, 2, 3])

    def test_none_max_load_disables_resize(self):
        table = LinearProbingHashTable(3, max_load=None)
        for key in ("first", "second", "third"):
            table[key] = key

        self.assertEqual(len(table._slots), 3)
        self.assertEqual(len(table), 3)
        self.assertEqual(table.get("missing"), None)
        for key in ("first", "second", "third"):
            self.assertEqual(table[key], key)

    def test_deleting_from_a_full_fixed_table_preserves_remaining_keys(self):
        table = LinearProbingHashTable(5, max_load=None)
        keys = ("c", "h", "m", "r", "w")
        for key in keys:
            table[key] = key.upper()

        with self.assertRaises(OverflowError):
            table["extra"] = "EXTRA"

        del table["m"]

        self.assertEqual(len(table._slots), 5)
        self.assertEqual(len(table), 4)
        self.assertNotIn("m", table)
        for key in ("c", "h", "r", "w"):
            self.assertEqual(table[key], key.upper())


if __name__ == "__main__":
    unittest.main()
