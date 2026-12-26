# Audit historical MNQ data

After importing an authorized, single-contract CSV, inspect it before running
the offline comparison.

```bash
python audit_futures.py normalized.csv
python audit_futures.py normalized.csv --calendar verified_calendar.json
```

The input uses timezone-aware closing timestamps. The audit reports gaps between
bars. With a verified calendar it also counts expected and observed minutes per
session and bars outside the supplied sessions. The calendar should cover the
period being audited. Session opening timestamps are exclusive for bar closes,
and session closing timestamps are inclusive.

Missing minutes can reflect no trades, exchange breaks, or incomplete data.
Check the provider's conventions and calendar before interpreting them. The
audit never fills gaps and cannot verify the data license or calendar accuracy.
Keep raw and normalized licensed data out of Git unless redistribution is allowed.
