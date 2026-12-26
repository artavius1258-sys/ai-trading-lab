# LucidDaily futures research prototype

For the offline multi-timeframe display, see [the paper dashboard guide](paper-dashboard.md).
For Databento minute CSVs, see [the import guide](databento-import.md).

This is a **paper-only** MNQ research layer. It reads CSV files and JSON snapshots.
It has no TradeSea connection, order routing, live market feed or live account monitor.
The existing daily equity workflow remains separate.

## Account assumptions

The configured $50K evaluation uses a $3,000 target, $2,000 intraday trailing
maximum loss, 40% consistency and an enabled $1,200 daily loss limit.
The trailing floor starts at $48,000, follows peak equity including unrealized
P&L, and is capped at $50,100. A touch is treated as a breach. Confirm the
dashboard settings before relying on a simulation.

Consistency is best net day divided by total net profit. Required profit is
the larger of $3,000 and best day / 0.40. Loss days reduce net profit.
The simulator uses internal pauses at +$300 and -$150, a one-MNQ maximum,
$50 estimated risk per trade and a $25 floor reserve. Costs and slippage
are illustrative defaults in `LucidRules`, not verified broker charges.

## Run the synthetic example

```bash
python make_futures_sample.py work/futures-demo
python futures_preview.py work/futures-demo/synthetic_mnq.csv --at 2025-01-07T18:00:00Z --context work/futures-demo/synthetic_context.json
python evaluate_futures.py work/futures-demo/synthetic_mnq.csv
python simulate_futures.py work/futures-demo/synthetic_mnq.csv --calendar work/futures-demo/synthetic_context.json --profile sandbox --output work/futures-demo/report.json
python -m unittest discover -s tests -t . -v
```

The generated prices, calendar and account are fictional. The example does
not represent a real market session or account. Use a different directory
if sample files already exist.

## Local sandbox simulation

The default sandbox profile starts at a hypothetical $100,000. Set
`--balance` to another simulated amount. `--profile lucid` instead uses the
$50,000 LucidDaily assumptions. Neither profile accesses an actual account.
The simulator records hypothetical next-bar-open fills, applies configurable
round-trip fees and per-side slippage, and writes trades and an equity curve
when `--output` is supplied. Output files must be new.

The supplied calendar controls entry windows and news avoidance. Missing
coverage blocks entries. Stops and targets are evaluated using candle highs
and lows. If both could have filled, the stop is chosen. A favorable extreme
can raise the trailing floor before an adverse extreme is checked. This
conservative approximation cannot establish the actual intrabar order of
events or reproduce exchange fills. Gaps while a position is open invalidate
the simulation. The model uses closed bars and enters no earlier than the
following bar's open.

Use `--fee` for the round-trip fee per contract and `--slippage-ticks` for
slippage on each side. Defaults are illustrative. The simulator uses the
same internal loss and profit pauses, one-contract limit and trailing-floor
buffer in both profiles. Sandbox limits are proposed research settings.

## Input format

Supply one-minute **closed** candles with columns
`timestamp,open,high,low,close,volume`. Timestamps must include a timezone
offset and be strictly increasing. The model requires 80 labeled examples
and contiguous recent candles. It trains on past observations only, excludes
unchanged next closes, and abstains between its 0.40 and 0.60 thresholds.
Stops and targets are research estimates based on recent true range.

`--at` selects a historical point in time. Without it, the preview uses the
current UTC time and blocks eligibility for candles older than 90 seconds.
Historical evaluation measures directional prediction and Brier score against
a training-frequency baseline with periodic walk-forward retraining.
It does not simulate fills or establish profitability.

The report also includes long/short call counts, call coverage, a last-move
baseline and score calibration buckets. The prediction metrics exclude flat
next-bar outcomes. Directional accuracy covers only thresholded calls, while
Brier scores cover all scored observations. Small buckets are unreliable.
Negative Brier skill means the model scored worse than the training-frequency
baseline. These metrics are descriptive and do not enable trading.

Compare the fixed logistic, 10/30 moving-average and flat strategies on the
last 30% of covered sessions with the same simulated costs and risk rules.
At least two sessions and 80 prior labeled examples are required.

```bash
python compare_futures.py authorized_mnq.csv --calendar verified_calendar.json --output work/comparison.json
python compare_futures.py authorized_mnq.csv --calendar verified_calendar.json --slippage-ticks 2
```

The model may retrain on past observations during the holdout. Reserve a fresh
period after any tuning. A short holdout or zero trades cannot establish an edge.

The simulator discards signals from closed sessions and news-blocked intervals.
It requires a valid session at both ends of the signal candle before carrying
a signal to the next open.

The optional context JSON contains an `account` snapshot and a `calendar`.
The sample generator shows the schema. The account must be flat, its snapshot
at most 90 seconds old, and its peak, session start, lock flags and realized
daily P&L must be complete. Calendar coverage must span the decision time
plus five minutes on either side. Supply verified session windows and
scheduled events with `currency`, `impact` and timezone-aware `time`.
High-impact USD events block new entries within the five-minute research
buffer. Session windows end five minutes early in the preview. Missing
context blocks eligibility. These checks cannot verify the truth or
completeness of a manually supplied snapshot.

## Scope and remaining work

The preview describes a single hypothetical entry. The local simulator
approximates fills and equity using OHLC bars. It cannot verify calendar
accuracy, real fees, broker positions or tick-by-tick drawdown. More realistic
testing requires event-level data, position reconciliation and persistent
breach state. Validate on out-of-sample intraday data before any TradeSea
integration. No automatic execution is implemented.

## References

- [LucidDaily evaluation](https://support.lucidtrading.com/en/articles/15996664-luciddaily-evaluation)
- [Customization](https://support.lucidtrading.com/en/articles/16033858-luciddaily-customization)
- [Intraday drawdown](https://support.lucidtrading.com/en/articles/15998425-luciddaily-drawdown)
- [Daily loss limit](https://support.lucidtrading.com/en/articles/16085900-luciddaily-daily-loss-limit)
- [Consistency](https://support.lucidtrading.com/en/articles/15998336-luciddaily-consistency)
- [Trading activities and automation](https://support.lucidtrading.com/en/articles/11404728-other-trading-activities)
- [Funded-account news restrictions](https://support.lucidtrading.com/en/articles/15997244-luciddaily-funded-account)
- [CME MNQ specifications](https://www.cmegroup.com/markets/equities/nasdaq/micro-e-mini-nasdaq-100/specs)

Lucid permits compliant automated strategies and prohibits HFT and
microscalping that exploits simulated fills. Confirm evaluation-specific
news and session rules with Lucid before using any connected system.
