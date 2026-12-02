import unittest
from datetime import date

from bot.validation import normalize_phone, normalize_plate, valid_vehicle_year


class PhoneTests(unittest.TestCase):
    def test_accepts_common_uzbek_formats(self):
        for value in ("+998 90 123-45-67", "998901234567", "901234567", "(90) 123 45 67"):
            self.assertEqual(normalize_phone(value), "998901234567", value)

    def test_rejects_short_foreign_or_empty_numbers(self):
        for value in (None, "", "12345", "+7 912 345 67 89", "99890123456"):
            self.assertIsNone(normalize_phone(value), value)


class PlateTests(unittest.TestCase):
    def test_removes_separators_and_uppercases(self):
        self.assertEqual(normalize_plate(" 01 a 123-bc "), "01A123BC")
        self.assertEqual(normalize_plate("01 123 ABC"), "01123ABC")

    def test_cyrillic_lookalikes_become_latin(self):
        self.assertEqual(normalize_plate("01А123ВС"), "01A123BC")

    def test_rejects_garbage(self):
        for value in (None, "", "abc", "01A!23BC", "ЖЖЖЖЖЖ", "1" * 11):
            self.assertIsNone(normalize_plate(value), value)


class YearTests(unittest.TestCase):
    def test_allows_next_model_year_only(self):
        today = date(2026, 12, 2)
        self.assertTrue(valid_vehicle_year("2027", today))
        self.assertFalse(valid_vehicle_year("2028", today))
        self.assertFalse(valid_vehicle_year("1979", today))
        self.assertFalse(valid_vehicle_year("20x0", today))


if __name__ == "__main__":
    unittest.main()
