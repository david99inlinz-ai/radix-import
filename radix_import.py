"""Import one explicitly formatted CSV measurement as text and binary64."""

import argparse
import csv
import io
import json
import math
import re
import sys
from typing import NamedTuple, TextIO

_DIGITS = r"[0-9](?:_?[0-9])*"
_NUMBER = re.compile(
    rf"[+-]?(?:{_DIGITS}(?:\.(?:{_DIGITS})?)?|\.{_DIGITS})(?:[eE][+-]?{_DIGITS})?"
)


class Reading(NamedTuple):
    row_no: int
    raw: str
    canonical: str | None
    reading: float | None
    source_json: str


def parse_number(text: object, decimal: str = ",") -> tuple[str | None, float | None]:
    """Keep exact decimal spelling beside the nearest finite binary64 value."""
    if decimal not in (",", ".") or not isinstance(text, str):
        raise ValueError("expected text and a decimal comma or point")
    token = text.strip()
    if not token:
        return None, None
    if decimal == "," and "." in token:
        raise ValueError("unexpected decimal point")
    normalized = token.replace(decimal, ".")
    if _NUMBER.fullmatch(normalized) is None:
        raise ValueError("invalid digits, separator or exponent")
    canonical = normalized.replace("_", "")
    value = float(canonical)
    if not math.isfinite(value):
        raise ValueError("number exceeds binary64 range")
    if value == 0 and re.search("[1-9]", canonical.lower().partition("e")[0]):
        raise ValueError("nonzero number rounds to zero")
    return canonical, value


def read_rows(source: TextIO, column: str, *, decimal: str = ",",
              delimiter: str = ";") -> list[Reading]:
    """Validate an entire CSV before returning any measurements."""
    if decimal not in (",", "."):
        raise ValueError("decimal must be a comma or point")
    if len(delimiter) != 1 or delimiter in '"\r\n\0':
        raise ValueError("expected one delimiter other than a quote, NUL or line break")
    reader = csv.reader(source, delimiter=delimiter, strict=True)
    records: list[Reading] = []
    try:
        header = next(reader, [])
        if header:
            header[0] = header[0].removeprefix("\ufeff")
        if not header or any(not key.strip() for key in header):
            raise ValueError("expected a header with nonempty column names")
        if len(header) != len(set(header)) or column not in header:
            raise ValueError("expected unique headers including the selected column")
        target = header.index(column)
        for number, fields in enumerate(reader, 1):
            if len(fields) != len(header):
                raise ValueError(f"record {number}: wrong field count")
            raw = fields[target]
            try:
                canonical, value = parse_number(raw, decimal)
            except ValueError as exc:
                raise ValueError(f"record {number}: {exc}") from exc
            original = json.dumps(dict(zip(header, fields)), ensure_ascii=False)
            records.append(Reading(number, raw, canonical, value, original))
    except csv.Error as exc:
        raise ValueError(f"CSV line {reader.line_num}: {exc}") from exc
    return records


def load_series(connection, source: TextIO, column: str, *, decimal: str = ",",
                delimiter: str = ";") -> int:
    """Create a session-local DuckDB table in a single parameterized statement."""
    rows = read_rows(source, column, decimal=decimal, delimiter=delimiter)
    connection.execute(
        """
        CREATE TEMP TABLE radix_readings AS
        SELECT unnest(?::BIGINT[]) AS row_no,
               unnest(?::VARCHAR[]) AS raw,
               unnest(?::VARCHAR[]) AS canonical,
               unnest(?::DOUBLE[]) AS reading,
               unnest(?::VARCHAR[]) AS source_json
        """,
        [[row[i] for row in rows] for i in range(len(Reading._fields))],
    )
    return len(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Read CSV on stdin and emit JSON Lines.")
    parser.add_argument("column", help="exact header of the numeric field")
    parser.add_argument("--decimal", choices=[",", "."], default=",", metavar="MARK",
                        help="decimal mark, comma or point (default comma)")
    parser.add_argument("--delimiter", default=";", help="one CSV delimiter (default semicolon)")
    parser.add_argument("--duckdb", action="store_true", help="round trip through an in-memory table")
    args = parser.parse_args()
    if isinstance(sys.stdin, io.TextIOWrapper):
        sys.stdin.reconfigure(encoding="utf-8-sig", newline="")
    try:
        if args.duckdb:
            try:
                import duckdb
            except ModuleNotFoundError:
                parser.error("the --duckdb option requires the duckdb package")
            with duckdb.connect(":memory:", config={
                "enable_external_access": False, "autoload_known_extensions": False,
                "autoinstall_known_extensions": False,
            }) as con:
                load_series(con, sys.stdin, args.column, decimal=args.decimal,
                            delimiter=args.delimiter)
                result = con.execute("SELECT * FROM radix_readings ORDER BY row_no")
                rows = [Reading(*item) for item in result.fetchall()]
        else:
            rows = read_rows(sys.stdin, args.column, decimal=args.decimal,
                             delimiter=args.delimiter)
    except ValueError as exc:
        parser.error(str(exc))
    for row in rows:
        item = row._asdict()
        item["source"] = json.loads(item.pop("source_json"))
        print(json.dumps(item, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
