# Importing Databento minute bars

Use a CSV or gzip-compressed CSV exported from Databento's `ohlcv-1m` schema
with `ts_event`, `symbol`, `open`, `high`, `low`, `close`, and `volume`.
The importer selects one exact MNQ outright, validates prices and ordering,
and converts the inclusive bar start to the closing timestamp expected by the
paper tools. No missing bars are synthesized. Gaps include normal market breaks.

```bash
python import_databento.py mnq_1m.csv work/mnqh6.csv --symbol MNQH6
python evaluate_futures.py work/mnqh6.csv
```

For raw fixed-point integer prices, add `--price-format fixed`. Databento's
`pretty_px=True` and `pretty_ts=True` CSV output uses display prices and UTC
timestamps. The default importer expects display prices. Unix nanosecond
timestamps are also supported. Select the actual contract symbol in your file.
The output must be a new file. For a comparison, supply a verified calendar
to `compare_futures.py` as described in the LucidDaily guide.

The importer does not download data, access accounts or combine contracts.
For a multi-month study, import each outright separately and verify a roll
policy before combining them. Continuous aliases are deliberately rejected.
Confirm the dataset license, timestamp convention and schema with your provider.

Sources

- [Databento OHLCV conventions](https://databento.com/docs/schemas/ohlcv)
- [Databento CSV options](https://databento.com/docs/api-historical/helpers/dbn-store-to-csv?lang=python)
