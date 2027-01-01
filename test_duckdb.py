import io
import json
import math
import unittest

import duckdb

from radix_import import load_series


class TableTests(unittest.TestCase):
    def setUp(self):
        self.db = duckdb.connect(":memory:", config={
            "enable_external_access": False, "autoload_known_extensions": False,
            "autoinstall_known_extensions": False,
        })
        self.addCleanup(self.db.close)

    def test_sql_order_fidelity_and_types(self):
        csv = 'id;x\n"α;β";0,12345678_9\nbeta;\ngamma;-0,00\nfour;36685054769736589342_7\n'
        self.assertEqual(load_series(self.db, io.StringIO(csv), "x"), 4)
        rows = self.db.execute(
            "SELECT row_no, reading, source_json, canonical, typeof(reading) "
            "FROM radix_readings ORDER BY row_no"
        ).fetchall()
        self.assertEqual([r[0] for r in rows], [1, 2, 3, 4])
        self.assertEqual([r[1] for r in rows], [0.123456789, None, 0.0, 3.668505476973659e20])
        self.assertEqual(math.copysign(1, rows[2][1]), -1.0)
        self.assertEqual(json.loads(rows[0][2]), {"id": "α;β", "x": "0,12345678_9"})
        self.assertEqual(rows[-1][3:], ("366850547697365893427", "DOUBLE"))

    def test_bad_record_leaves_no_partial_table(self):
        with self.assertRaisesRegex(ValueError, "record 3"):
            load_series(self.db, io.StringIO("x\n1\n2\n3__4\n"), "x")
        self.assertEqual(self.db.execute("SHOW TABLES").fetchall(), [])

    def test_existing_table_survives(self):
        self.db.execute("CREATE TEMP TABLE radix_readings AS SELECT 42 AS result")
        with self.assertRaises(duckdb.CatalogException):
            load_series(self.db, io.StringIO("x\n1\n"), "x")
        self.assertEqual(self.db.execute("SELECT * FROM radix_readings").fetchall(), [(42,)])

    def test_empty_and_all_missing_series(self):
        self.assertEqual(load_series(self.db, io.StringIO("x\n"), "x"), 0)
        self.assertEqual(self.db.execute("SELECT * FROM radix_readings").fetchall(), [])
        self.db.execute("DROP TABLE radix_readings")
        self.assertEqual(load_series(self.db, io.StringIO('x\n""\n"  "\n'), "x"), 2)
        self.assertEqual(self.db.execute(
            "SELECT count(*), count(reading), typeof(sum(reading)) FROM radix_readings"
        ).fetchall(), [(2, 0, "DOUBLE")])


if __name__ == "__main__":
    unittest.main()
