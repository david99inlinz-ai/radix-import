import io
import math
import unittest

from radix_import import parse_number, read_rows


class RadixImportTests(unittest.TestCase):
    def assert_number(self, raw, normalized, decimal=","):
        canonical, reading = parse_number(raw, decimal=decimal)
        self.assertEqual(canonical, normalized)
        self.assertIs(type(reading), float)
        self.assertEqual(reading, float(normalized))

    def test_long_mantissas_and_underscore_after_many_digits(self):
        cases = [
            ("7,0801822301004873060291311", "7.0801822301004873060291311"),
            ("36685054769736589342_7", "366850547697365893427"),
            ("0,12345678_9", "0.123456789"),
        ]
        for raw, normalized in cases:
            with self.subTest(raw=raw):
                self.assert_number(raw, normalized)

    def test_canonical_preserves_sign_leading_zeroes_and_exponent_spelling(self):
        for raw, decimal, expected in (
            (" \t+001_2,30_0E-0_2\r\n", ",", "+0012.300E-02"),
            ("-,5e+01", ",", "-.5e+01"),
            ("  +.50_0E+0_2 ", ".", "+.500E+02"),
            ("1_2e-3_4", ".", "12e-34"),
            ("5e-324", ".", "5e-324"),
        ):
            with self.subTest(raw=raw, decimal=decimal):
                self.assert_number(raw, expected, decimal)

    def test_missing_values_and_negative_zero(self):
        for raw in ("", " ", "\t\r\n", "\u00a0"):
            with self.subTest(raw=raw):
                self.assertEqual(parse_number(raw), (None, None))
        for raw, expected in (("-0", "-0"), (" -0_0,00E+03 ", "-00.00E+03")):
            with self.subTest(raw=raw):
                canonical, number = parse_number(raw)
                self.assertEqual(canonical, expected)
                self.assertEqual(number, 0.0)
                assert number is not None
                self.assertEqual(math.copysign(1, number), -1.0)

    def test_rejects_wrong_radix_malformed_underscores_and_invalid_syntax(self):
        for raw in ("_12", "12_", "1__2", "1_,2", "1,_2", "1e_2", "1_e2",
                    "1e+_2", "_", "1.2", "1,2,3", ".", ",", "+", "1e", "1 2"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_number(raw)
        with self.assertRaises(ValueError):
            parse_number("1,2", decimal=".")
        with self.assertRaises(ValueError):
            parse_number("1", decimal=";")
        for raw in (None, 1, False):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_number(raw)

    def test_rejects_nonfinite_overflow_and_nonzero_underflow(self):
        for raw in ("NaN", "nan", "Infinity", "-inf", "1e999", "-1e999", "1e-999", "-1e-999"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_number(raw)

    def test_csv_preserves_quoted_raw_values_empty_rows_and_logical_row_numbers(self):
        source = io.StringIO(
            'note;value\r\n'
            '"first; note";" 7,0801822301004873060291311 "\r\n'
            '"two\r\nphysical lines";\r\n'
            'third;"\t "\r\n'
            '"double ""quote""";"\n-0,0 "\r\n'
        )
        rows = read_rows(source, "value")
        self.assertIsInstance(rows, list)
        self.assertEqual([r.row_no for r in rows], [1, 2, 3, 4])
        self.assertEqual([r.raw for r in rows], [" 7,0801822301004873060291311 ", "", "\t ", "\n-0,0 "])
        self.assertEqual([r.canonical for r in rows], ["7.0801822301004873060291311", None, None, "-0.0"])
        self.assertEqual([r.reading for r in rows], [float("7.0801822301004873060291311"), None, None, 0.0])
        last = rows[-1].reading
        assert last is not None
        self.assertEqual(math.copysign(1, last), -1.0)

    def test_csv_custom_separator_and_header_only(self):
        source = io.StringIO('name|number\n"item|1"|+.1_2E+02\n')
        rows = read_rows(source, "number", decimal=".", delimiter="|")
        self.assertEqual([(r.row_no, r.raw, r.canonical, r.reading) for r in rows],
                         [(1, "+.1_2E+02", "+.12E+02", 12.0)])
        self.assertEqual(read_rows(io.StringIO("name;number\n"), "number"), [])

    def test_csv_rejects_bad_schema_bad_width_and_late_invalid_number(self):
        for text in (
            "", "name;other\nitem;1\n", "name;value;value\nitem;0;1\n",
            "name;name;value\na;b;1\n", "name;value\na;1\nb\n",
            "name;value\na;1\nb;2;3\n", "name;value\na;1\nb;1__2\n",
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                read_rows(io.StringIO(text), "value")


if __name__ == "__main__":
    unittest.main()
