# Reproducing the conversion differences

The comparison used the DuckDB Python package 1.5.5. The engine reported source ID `d8cdaa33fd`, matching tag [v1.5.5 at d8cdaa33fda8df955cc76ef58a280f68f4cd43fa](https://github.com/duckdb/duckdb/commit/d8cdaa33fda8df955cc76ef58a280f68f4cd43fa).

- [Decimal comma report](https://github.com/duckdb/duckdb/pull/30969) and [underscore report](https://github.com/duckdb/duckdb/pull/30970) were superseded by [upstream proposal #31022](https://github.com/duckdb/duckdb/pull/31022). Newer engines may behave differently.
- The [CSV scanner](https://github.com/duckdb/duckdb/blob/d8cdaa33fda8df955cc76ef58a280f68f4cd43fa/src/execution/operator/csv_scanner/scanner/string_value_scanner.cpp#L346-L353) passes a decimal separator to the numeric reader. Relevant conversion paths include [the high precision fallback](https://github.com/duckdb/duckdb/blob/d8cdaa33fda8df955cc76ef58a280f68f4cd43fa/third_party/fast_float/fast_float/fast_float.h#L2373) and [digit-span counting](https://github.com/duckdb/duckdb/blob/d8cdaa33fda8df955cc76ef58a280f68f4cd43fa/third_party/fast_float/fast_float/fast_float.h#L548-L550).
- The Python importer independently validates the separators and converts canonical text with Python's binary64 conversion. It binds numeric values directly, and stores the original decimal representation alongside them. No DuckDB implementation source or binary is bundled. DuckDB is an optional third-party dependency. See its [original license](https://github.com/duckdb/duckdb/blob/d8cdaa33fda8df955cc76ef58a280f68f4cd43fa/LICENSE) and the preserved [license copy](DUCKDB-LICENSE).

## Repeat the checks

Run from this directory with the tested package available.

```sh
python check_duckdb.py --native
python check_duckdb.py
```

Both commands check three measurements against identical expected binary64 values. The native check reads the two records in [comparison.csv](comparison.csv) with strict parsing and then uses TRY_CAST on the third spelling. The second check imports the same two records and processes the third spelling with the point-decimal option in a separate session. It also verifies all three canonical strings.

On the pinned engine the native check reported `[false, false, false]` and exited 1. The typed import reported `[true, true, true]` and exited 0. The native check exits 0 if the installed engine gives all three expected values.

## Additional checks

The Python suite has eight parser tests and four DuckDB integration tests, including invalid late records, negative zero, header-only input and table-name collisions. Fourteen command-line checks covered successful output and rejected records. In a separate seeded run, 2,500 generated inputs for each decimal mark were read back from DuckDB and compared against values independently calculated from exact rational numbers. All 5,000 normalized strings and corresponding binary64 values matched. These results apply to the tested cases.
