# Radix Import

Read a CSV measurement into DuckDB while keeping the original field, its exact decimal spelling and its nearest binary64 value side by side. The importer handles explicit decimal commas or points and underscores between digits. It checks every record before writing a temporary table.

## Why keep both forms?

On DuckDB 1.5.5 the following ordinary inputs produced different results through the native reader and this importer. The first two rows used a semicolon-delimited file with a decimal comma. The last used a text cast with a decimal point.

| Input | Native DOUBLE | Radix Import DOUBLE |
| --- | ---: | ---: |
| `7,0801822301004873060291311` | 7.0 | 7.080182230100487 |
| `36685054769736589342_7` | 3.668505476973659e+21 | 3.668505476973659e+20 |
| `0.12345678_9` | NULL from TRY_CAST | 0.123456789 |

The exact string for the second row is `366850547697365893427`. Use the `canonical` text where all digits matter. A binary64 approximation alone cannot represent every integer or decimal exactly.

## Try it

Python 3.11+ is sufficient for the CLI and parser tests. DuckDB integration was tested with the Python package `duckdb==1.5.5`. No database service is required.

```sh
python radix_import.py reading < sample.csv
python -m unittest -v test_radix
```

With DuckDB installed, include a round trip through a new in-memory table.

```sh
python radix_import.py reading --duckdb < sample.csv
python -m unittest -v test_radix test_duckdb
python check_duckdb.py
```

In PowerShell use `Get-Content sample.csv | python radix_import.py reading --duckdb`. For data with embedded line endings, use the library with `newline=""` as shown below.

Output is one JSON object per input record in file order. It includes all original columns under `source`. An empty numeric field gives null for both `reading` and `canonical`. A measured zero stays zero. On an invalid record the CLI exits with status 2 and prints no result rows.

## Query the imported data

```python
import duckdb
from radix_import import load_series

with duckdb.connect(":memory:") as db:
    with open("sample.csv", encoding="utf-8", newline="") as source:
        assert load_series(db, source, "reading") == 5
    print(db.execute("""
        SELECT row_no, raw, canonical, reading
        FROM radix_readings ORDER BY row_no
    """).fetchall())
```

The table also contains `source_json`, the full decoded source record as JSON text. Row numbers start at one after the header and count logical records. Use a fresh session. An existing temporary table with the same name makes creation fail. The importer uses a single parameterized statement with typed arrays. DuckDB receives the measurements as numbers, so its decimal text parser is bypassed.

## Input contract and limits

- One selected numeric column per invocation. Supply the exact column name, a single delimiter (default `;`) and a decimal mark (default `,`). For dot decimals and comma-delimited records use `--decimal . --delimiter ,`. Quote any field that contains the delimiter.
- The header must be unique and nonempty. Every data record must have the same width. Blank physical records are rejected. A quoted empty field is allowed. A UTF-8 BOM at the beginning is supported.
- The numeric grammar accepts an optional sign, digits with an optional fractional part, and an optional signed exponent. Underscores must sit between digits. Outer whitespace is ignored for conversion. No locale guessing or thousands punctuation is applied.
- Nonfinite values, overflow and nonzero values that round to zero are rejected. Normal binary64 rounding, including subnormal values, is expected. The original decimal characters remain available after normalization.
- This tool buffers the complete series in memory. Python's CSV field-size limit applies. It does not update DuckDB itself or cover single-precision FLOAT conversion, arbitrary CSV dialect inference or unrelated reader issues.

[Reproduction details](VERIFICATION.md) · [MIT license](LICENSE) · [DuckDB attribution](DUCKDB-LICENSE)
