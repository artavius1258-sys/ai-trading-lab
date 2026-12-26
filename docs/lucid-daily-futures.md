# LucidDaily futures research prototype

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
python -m unittest discover -s tests -t . -v
```

The generated prices, calendar and account are fictional. The example does
not represent a real market session or account. Use a different directory
if sample files already exist.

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

Preview eligibility describes a single hypothetical entry. The prototype
does not manage open positions, simulate fills, track equity continuously,
or enforce exits before news and session boundaries. A production-quality
paper simulator needs event-by-event equity, actual commissions, realistic
fills, position reconciliation, persistent breach state and a verified
economic calendar. Validate on out-of-sample intraday data before any
TradeSea integration. No automatic execution is implemented.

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
