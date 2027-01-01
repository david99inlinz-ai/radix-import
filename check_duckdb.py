"""Compare two native CSV conversions and one text cast with a typed import."""

import argparse
import io
import json
import math
from pathlib import Path

import duckdb

from radix_import import load_series


def run() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", action="store_true", help="test the engine's own conversions")
    args = parser.parse_args()
    path = Path(__file__).with_name("comparison.csv").resolve()
    data = path.read_text(encoding="utf-8")
    expected = [7.080182230100487, 3.668505476973659e20, 0.123456789]
    with duckdb.connect(":memory:", config={
        "autoload_known_extensions": False, "autoinstall_known_extensions": False,
        "enable_external_access": args.native, "threads": 1,
    }) as db:
        version = db.execute("PRAGMA version").fetchall()[0][:2]
        if args.native:
            native = db.execute("""
                SELECT reading FROM read_csv(?, delim=';', header=true,
                    decimal_separator=',', ignore_errors=false,
                    columns={'id':'INT', 'reading':'DOUBLE'}) ORDER BY id
            """, [str(path)]).fetchall()
            found = [row[0] for row in native]
            found += [db.execute("SELECT try_cast(? AS DOUBLE)",
                                 ["0.12345678_9"]).fetchall()[0][0]]
        else:
            if load_series(db, io.StringIO(data), "reading") != 2:
                raise AssertionError("unexpected record count")
            found = [row[0] for row in db.execute(
                "SELECT reading FROM radix_readings ORDER BY row_no"
            ).fetchall()]
            exact = [row[0] for row in db.execute(
                "SELECT canonical FROM radix_readings ORDER BY row_no"
            ).fetchall()]
            with duckdb.connect(":memory:", config={
                "enable_external_access": False, "autoload_known_extensions": False,
                "autoinstall_known_extensions": False,
            }) as alternate:
                load_series(alternate, io.StringIO("reading\n0.12345678_9\n"),
                            "reading", decimal=".")
                third = alternate.execute(
                    "SELECT canonical, reading FROM radix_readings"
                ).fetchall()[0]
                exact.append(third[0])
                found.append(third[1])
            if exact != ["7.0801822301004873060291311", "366850547697365893427", "0.123456789"]:
                raise AssertionError("lost decimal text")
    matches = [x is not None and math.isfinite(x) and x == y for x, y in zip(found, expected)]
    print(json.dumps({"version": version, "native": args.native, "actual": found,
                      "expected": expected, "matches": matches}))
    return 0 if len(found) == len(expected) and all(matches) else 1


if __name__ == "__main__":
    raise SystemExit(run())
