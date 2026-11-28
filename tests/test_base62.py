import unittest

from src.base62 import decode, encode


class Base62Tests(unittest.TestCase):
    def test_zero_round_trips(self):
        self.assertEqual(encode(0), "0")
        self.assertEqual(decode("0"), 0)

    def test_alphabet_boundaries(self):
        self.assertEqual(encode(61), "Z")
        self.assertEqual(encode(62), "10")
        self.assertEqual(decode("z"), 35)
        self.assertEqual(decode("Z"), 61)

    def test_large_values_round_trip(self):
        for number in (1, 10, 61, 62, 3844, 2**128):
            with self.subTest(number=number):
                self.assertEqual(decode(encode(number)), number)

    def test_rejects_negative_and_non_integer_inputs(self):
        with self.assertRaises(ValueError):
            encode(-1)
        with self.assertRaises(TypeError):
            encode(True)
        with self.assertRaises(TypeError):
            encode("1")

    def test_rejects_empty_or_invalid_codes(self):
        for code in ("", "!", "ab?"):
            with self.subTest(code=code):
                with self.assertRaises(ValueError):
                    decode(code)
        with self.assertRaises(TypeError):
            decode(1)


if __name__ == "__main__":
    unittest.main()
