# Paper research dashboard

Generate an offline HTML snapshot from one-minute MNQ candles with timezone-aware
closing timestamps. It displays recent closes, a rolling model signal log, and
structure observations across 1, 15, 60 and 240 minutes.

```bash
python make_futures_sample.py work/dashboard-demo
python paper_dashboard.py work/dashboard-demo/synthetic_mnq.csv work/dashboard-demo/dashboard.html --at 2025-01-07T18:00:00Z
```

Open the HTML file in a browser. Outputs must be new files. The example is
synthetic and does not establish profitability. Without `--at`, the dashboard
uses the current time and suppresses the headline signal after 90 seconds.
It is a snapshot, so rerun it with new data to refresh it.

Patterns are descriptive approximations based on closed, UTC-aligned bars,
confirmed pivots and simple range sweeps or three-bar gaps. Missing buckets
break continuity. Higher timeframes can show UNKNOWN when history is short.
These patterns cannot identify institutional orders. The logistic up score is
uncalibrated and the structure display does not change the model decision.
There is no live feed, order routing or account connection. Use
`futures_preview.py` with a fresh paper account and calendar snapshot for
separate eligibility checks. A displayed signal is not authorization to trade.

## CSV normalization

```bash
python normalize_futures_csv.py input.csv work/normalized.csv --bar-stamp close
```

Use `--bar-stamp open` only when source timestamps mark the start of each
one-minute bar. Naive timestamps require `--assume-utc` and must actually be
UTC. Verify source timezone, contract, data rights and session coverage before
research. The normalizer validates OHLCV and refuses to overwrite outputs.
