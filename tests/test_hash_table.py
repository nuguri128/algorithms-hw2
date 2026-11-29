import unittest

from src.hash_table import HashTable


class HashTableTests(unittest.TestCase):
    def _chain_keys(self, table, bucket_index):
        keys = []
        node = table._buckets[bucket_index]
        while node is not None:
            keys.append(node.key)
            node = node.next
        return keys

    def test_empty_table_and_default_capacity(self):
        table = HashTable()

        self.assertEqual(len(table), 0)
        self.assertEqual(len(table._buckets), 97)

    def test_empty_string_key_uses_bucket_zero(self):
        table = HashTable()
        table[""] = "empty key"

        self.assertEqual(self._chain_keys(table, 0), [""])
        self.assertEqual(table[""], "empty key")

    def test_horner_hash_places_key_in_expected_bucket(self):
        table = HashTable(97)
        key = "ab"
        expected_bucket = (31 * ord("a") + ord("b")) % 97

        table[key] = "value"

        self.assertEqual(self._chain_keys(table, expected_bucket), [key])

    def test_collisions_keep_values_and_insert_new_nodes_at_chain_head(self):
        table = HashTable(97)
        keys = ("", "a", "Â")

        for key in keys:
            table[key] = f"value for {key}"

        self.assertEqual(self._chain_keys(table, 0), ["Â", "a", ""])
        for key in keys:
            self.assertEqual(table[key], f"value for {key}")
        self.assertEqual(len(table), 3)

    def test_updates_membership_get_and_delete(self):
        table = HashTable(1)
        table["key"] = "first"
        table["key"] = "updated"

        self.assertEqual(table["key"], "updated")
        self.assertEqual(len(table), 1)
        self.assertIn("key", table)
        self.assertEqual(table.get("missing", "fallback"), "fallback")

        del table["key"]
        self.assertNotIn("key", table)
        self.assertEqual(len(table), 0)

    def test_missing_keys_raise_key_error(self):
        table = HashTable()

        with self.assertRaises(KeyError):
            _ = table["missing"]
        with self.assertRaises(KeyError):
            del table["missing"]

    def test_non_string_keys_raise_type_error(self):
        table = HashTable()

        with self.assertRaises(TypeError):
            table[1] = "value"
        with self.assertRaises(TypeError):
            _ = table[1]
        with self.assertRaises(TypeError):
            table.get(1)
        with self.assertRaises(TypeError):
            _ = 1 in table
        with self.assertRaises(TypeError):
            del table[1]

    def test_invalid_capacities_raise_value_error(self):
        for capacity in (0, -1, 1.5, "4", None):
            with self.subTest(capacity=capacity):
                with self.assertRaises(ValueError):
                    HashTable(capacity)

    def test_resize_only_when_load_factor_exceeds_one(self):
        table = HashTable()
        for index in range(97):
            table[f"key-{index}"] = index

        self.assertEqual(len(table._buckets), 97)
        table["key-0"] = "updated"
        self.assertEqual(len(table._buckets), 97)

        table["key-97"] = 97
        self.assertEqual(len(table._buckets), 197)
        self.assertEqual(len(table), 98)
        self.assertEqual(table["key-0"], "updated")
        for index in range(1, 98):
            self.assertEqual(table[f"key-{index}"], index)

    def test_capacity_one_handles_collisions(self):
        table = HashTable(1)
        for key in ("first", "second", "third"):
            table[key] = key.upper()

        self.assertEqual(len(table), 3)
        for key in ("first", "second", "third"):
            self.assertEqual(table[key], key.upper())

    def test_delete_from_middle_and_tail_of_chain(self):
        table = HashTable(97)
        for key in ("", "a", "Â"):          # 모두 0번 버킷, 체인: Â → a → ""
            table[key] = key

        del table["a"]                       # 중간 삭제
        self.assertEqual(self._chain_keys(table, 0), ["Â", ""])
        del table[""]                        # 끝 삭제
        self.assertEqual(self._chain_keys(table, 0), ["Â"])
        self.assertEqual(len(table), 1)
        self.assertEqual(table["Â"], "Â")

    def test_resize_from_non_prime_capacity(self):
        table = HashTable(8)
        for index in range(9):               # 9 / 8 > 1
            table[f"k{index}"] = index

        self.assertEqual(len(table._buckets), 17)   # 16 이상인 가장 작은 소수
        for index in range(9):
            self.assertEqual(table[f"k{index}"], index)

    def test_custom_max_load_controls_resize_threshold(self):
        table = HashTable(5, max_load=0.5)
        for index in range(2):
            table[f"key-{index}"] = index

        self.assertEqual(len(table._buckets), 5)
        table["key-2"] = 2
        self.assertEqual(len(table._buckets), 11)
        for index in range(3):
            self.assertEqual(table[f"key-{index}"], index)

    def test_none_max_load_disables_resize(self):
        table = HashTable(3, max_load=None)
        for index in range(12):
            table[f"key-{index}"] = index

        self.assertEqual(len(table._buckets), 3)
        for index in range(12):
            self.assertEqual(table[f"key-{index}"], index)

    def test_invalid_max_loads_raise_value_error(self):
        for max_load in (0, -1, 0.0, float("inf"), float("nan"), True, "1"):
            with self.subTest(max_load=max_load):
                with self.assertRaises(ValueError):
                    HashTable(max_load=max_load)

    def test_get_existing_key_and_none_value(self):
        table = HashTable()
        table["a"] = 1
        table["n"] = None

        self.assertEqual(table.get("a", "fallback"), 1)
        self.assertIn("n", table)
        self.assertIsNone(table["n"])
        self.assertEqual(table.get("n", "fallback"), None)

    def test_does_not_use_builtin_hash(self):
        from unittest import mock
        with mock.patch("builtins.hash", side_effect=AssertionError("hash() 사용 금지")):
            table = HashTable()
            table["a"] = 1
            self.assertEqual(table["a"], 1)
            self.assertIn("a", table)

if __name__ == "__main__":
    unittest.main()
