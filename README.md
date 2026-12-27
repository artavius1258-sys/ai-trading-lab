# AI Trading Lab

## On-screen paper signal feed

The local signal screen displays BUY, SELL, HOLD or WAIT for the existing long/flat paper model. BUY and SELL refer to simulated next-bar actions. No broker orders are sent. A fresh timestamp alone does not verify a data source. Without incoming completed one-minute bars, the screen stays at WAIT.

```bash
node live_paper_dashboard.cjs --replay path/to/history.csv --open
node live_paper_dashboard.cjs --input path/to/incoming.jsonl --history path/to/history.csv --open
```

The first command runs a clearly labeled historical replay. The second tails new JSON lines appended to an authorized local input file. Existing lines are skipped on startup. An alternative is `--stdin` for a process that writes completed bars to standard output. Each line must contain `time` as a timezone-qualified ISO bar-open timestamp and numeric `open`, `high`, `low`, `close`. Live input must be a completed one-minute bar no more than three minutes old. A missing minute clears pending decisions and restarts validation. The optional history CSV warms up the model without trading.

The server opens at http://127.0.0.1:8766/ by default. Use `--port` to choose another port. The `--open` option opens a browser on Windows. This feature does not supply a market-data provider. Keep licensed data private and obtain an authorized feed before expecting live signals.


## Excel price reader (untested)

`excel_bridge.ps1` reads a live MNQ last price from an open Excel cell and writes one-minute bars to `bars.jsonl`. It sends no orders. Start the feed first, then the reader, both from the project folder:

```bash
node live_paper_dashboard.cjs --input bars.jsonl --open
powershell -ExecutionPolicy Bypass -File .\excel_bridge.ps1 -Cell B2
```

Confirm your data provider and Lucid allow this use. Keep `bars.jsonl` private.

## FirstRate Data historical MNQ replay

FirstRate Data offers a publicly downloadable MNQ sample. It is historical, with no live quote or order connection. The continuous series is unadjusted and may jump at contract rolls. See the [sample page](https://firstratedata.com/i/futures/MNQ) and [license](https://firstratedata.com/about/license). Keep raw data and converted CSVs private.

```bash
python firstrate_sample.py --output mnq-firstrate-historical.csv
node evaluate_replay.cjs mnq-firstrate-historical.csv
```

On Windows, install the `tzdata` Python package if the Eastern time zone is unavailable. The importer converts bar-open timestamps from Eastern to UTC. To use a downloaded ZIP, pass `--input path/to/frd_sample_futures_MNQ.zip`. The output must be a new file.

The evaluator warms up on the first 70% of bars and then runs the fixed paper strategy forward on the remainder. It reports the number of holdout bars actually processed and stops on risk limits. Costs are estimated in points per side. Bar-close stops can exceed their limits during gaps. A short holdout does not establish profitability.


## TradingAgents research notes

The dashboard can display a local Markdown report exported by TradingAgents. In TradingAgents, use `/export md` to save a report. In the dashboard, open **TradingAgents research notes** and select **Import research report**.

The report and its source references stay in the browser session. Importing a report does not change model scores, risk limits, or paper fills. Reports are cleared when the page reloads. The separate TradingAgents application may require a model provider and data access; this integration does not connect or pay for either.


## Free historical MNQ replay with MarketParquet

MarketParquet offers a free intraday sample and end-of-day data without a credit card. This is historical data, not a live feed. The free intraday sample covers one week. See https://marketparquet.com/pricing and https://marketparquet.com/license.

```bash
python -m pip install pyarrow tzdata
python marketparquet_import.py
```

The importer attempts the public sample download and writes a new `mnq-marketparquet.csv` locally. If the download is denied, download the sample through the provider's website and run `python marketparquet_import.py --input path/to/intraday_sample.zip`. Specify a different `--output` path if the file already exists. Open the dashboard and select Import CSV. Keep downloaded files and generated CSVs private. The series is continuous and ratio-adjusted at rolls.


## Streaming paper runner

The local runner accepts one completed OHLC bar per line as JSON. It emits JSON lines containing paper fills, model state and a final stopped event. It never sends orders to a broker.

```bash
node stream_paper.cjs < bars.jsonl
```

Example input line:

```json
{"time":"2026-01-05T14:30:00Z","open":20000,"high":20002,"low":19999,"close":20001}
```

Use strictly increasing timezone-qualified timestamps and positive OHLC prices. The runner stops and flattens its simulated position when input closes, becomes invalid, or a risk limit is reached. A session is limited to 100,000 bars. A separately authorized data adapter is required to supply live completed bars. No Rithmic or TradeSea connection is included.

Run `node --test tests/stream_paper.test.cjs` to test the runner.


## MNQ Command Center

A separate, local-only intraday paper simulator is available in `dashboard/`. It runs an autonomous walk-forward logistic model on replayed bars, with next-bar simulated fills, a rolling Brier validation gate, position loss and drawdown limits, and a manual flatten control. The model score is uncalibrated and does not establish a trading edge.

### Open the dashboard

Open `dashboard/index.html` in a modern browser. To create a single portable HTML file, run:

```bash
python build_mnq_desk.py mnq-command-center.html
```

Open the generated file in your browser. On Windows, a desktop shortcut can point to that file. The TradeSea button opens its website separately.

The initial data is synthetic. Select **Import CSV** for a local replay with columns `timestamp,open,high,low,close` in chronological order. `date` is also accepted in place of `timestamp`, and `close` alone can be used for simplified bars. Use timezone-qualified ISO timestamps for intraday data. Press **Start bot** to advance the replay. **Stop & flatten** closes any simulated position. Export the paper fills as CSV from the dashboard.

Prices and results are expressed in index points. The cost setting is points per side. Stops are evaluated at bar closes, so losses can exceed the configured limit. The simulator is long/flat only and does not submit broker orders. It has no live market feed, TradeSea API, or Rithmic connection. A supported, authorized market-data and paper-order integration would be needed for live paper execution.

### Windows desktop icon

```bash
powershell -ExecutionPolicy Bypass -File .\install_desktop_icon.ps1
```

Run it from the project folder. Keep the folder where it is, or run the command again after moving it.

### Test the dashboard

```bash
node --test tests/dashboard.test.cjs
```

GitHub Actions also runs these tests and builds the portable HTML. The existing daily Python research workflow remains separate.


A small, dependency-free Python project for experimenting with a walk-forward logistic-regression strategy on historical daily prices. It runs offline on a CSV and reports a long/flat paper backtest; it does not connect to a broker or place orders.

> **Research software only.** This is not financial advice, a promise of returns, or a production trading system. Backtests can be misleading and omit important market effects. Use only data you have permission to use, and do not risk real money based on these results.

## Requirements

- Python 3.10+
- No third-party packages

## Run

```bash
python legacy_trading_lab.py data/sample_prices.csv
python -m unittest discover -s tests -t . -v
```

The command above needs `date,close` columns; the package loader needs `date,open,high,low,close,volume`. The sample has all of them. Dates must be ISO-8601 (`YYYY-MM-DD`), strictly increasing, and each close must be positive. The included sample is synthetic and for demonstrating the workflow only.

## Real market data

```bash
python market_signal.py SPY
```

Downloads daily prices from Tiingo (free API token needed), runs the comparison and prints the AI model's latest signal. It never places a trade.

## Paper trading

```bash
python paper_trade.py SPY
```

Run once a day after the close. It records the AI model's choice with pretend money and never sends an order. It stays out if a file named `STOP` exists or if the paper account drops 10% from its peak (delete `data/paper/SPY.csv` to reset). Both daily scripts reject prices that do not match the latest completed US equity session before changing the journal.

### Automatic daily run

Add a repository secret named `TIINGO_API_TOKEN`. The **Daily paper trade** workflow then runs on weekdays (or on demand from the Actions tab) and saves the record in `data/paper/`.

The workflow skips US market holidays and weekends, runs the offline tests, checks the latest price date, and publishes a step-by-step summary. A failed run emits a GitHub Actions error annotation. Enable Actions failure notifications in your GitHub notification settings to receive GitHub notifications.

The calendar covers regularly scheduled US equity holidays. Exceptional exchange closures require a calendar update. Early closes are treated as complete at 4 p.m. New York time. Python needs the IANA time zone database; on Windows, install `tzdata` if it is unavailable.

### Paper buy and sell signals

The daily paper run compares the model's target with the previous recorded position. It reports **BUY** for a change from flat to long, **SELL** for a change from long to flat, **HOLD_LONG** when already long, or **HOLD_FLAT** when staying out. SELL closes a simulated long position and never opens a short.

The Actions summary shows the signal, close, model score and reason. BUY and SELL also produce an Actions notice. The per-session history is saved in `data/signals/TICKER.csv`, and the target positions remain in `data/paper/TICKER.csv`. A same-session rerun replaces that session's signal. Stale data stops the run before recording. The STOP file and drawdown limit still override the model.

Signals use daily closes and are research outputs for paper trading. A model score is not a guarantee of a price move. The workflow submits no orders. GitHub notices appear in the run; personal notifications depend on your GitHub notification settings.

### Model evaluation and entry rules

Run a reproducible offline evaluation with

```bash
python evaluate_model.py data/sample_prices.csv
```

The evaluator fits on the first 80% of closes, then scores the remaining chronological holdout with the frozen model. It reports Brier score against the training-period up-day frequency, net return, buy-and-hold return and maximum drawdown. Costs are 10 basis points per position change. The daily paper decision requires a lower holdout Brier score than the baseline and positive net holdout return before allowing a long position. The full-history model generates the latest score after the holdout check. Results are saved in `data/research/TICKER.json`.

This is a fixed research gate, with at least 30 holdout observations. Repeatedly tuning against the same holdout can overfit it. The daily rolling check can change from one session to the next. The sample prices are synthetic. No evaluation establishes future profitability. The simulation omits liquidity, taxes, market impact and real execution delays.

### Research behind the controls

- The [SEC’s Knight Capital case](https://www.sec.gov/newsroom/press-releases/2013-222) describes deployment and risk-control failures. This project uses paper-only outputs, a STOP file and a drawdown limit.
- [Bailey and coauthors’ backtest overfitting research](https://escholarship.org/uc/item/4w1110bb) describes the risks of selecting strategies on historical results. The chronological holdout and baseline comparison provide a limited check.
- The [SEC’s AI disclosure cases](https://www.sec.gov/newsroom/press-releases/2024-36) highlight misleading claims about AI capabilities. This model is a small logistic regression with documented features and an uncalibrated score.

## Compare strategies

```bash
python compare.py
```

Shows buy-and-hold, the moving average and the AI model over the same days and costs (Python 3.11+). Settings are in `configs/default.toml`. A position still open on the last day is not charged an exit cost.

## Framework starter

The repository now includes reusable modules for:

- strict OHLCV CSV ingestion;
- moving-average baseline strategies;
- paper backtesting with fees and slippage;
- performance and drawdown metrics;
- consecutive walk-forward train/test ranges;
- TOML-based default configuration.

Install it first with `pip install -e .`, then use the starter package in Python:

```python
from trading_lab.data import load_ohlcv
from trading_lab.strategy import MovingAverageCrossStrategy
from trading_lab.backtest import PaperBacktester

bars = load_ohlcv("data/sample_prices.csv")
closes = [bar.close for bar in bars]
positions = MovingAverageCrossStrategy(fast=20, slow=50).positions(closes)
result = PaperBacktester().run(bars, positions)
print(result)
```

Install the package and optional research dependencies:

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e ".[research]"
```

The legacy CLI accepts optional arguments:

```bash
python legacy_trading_lab.py data/sample_prices.csv --min-train 30 --threshold 0.55 --fee-bps 5
```

- `--min-train`: minimum number of labeled historical observations required before the model emits a position.
- `--threshold`: probability cutoff for going long; otherwise the strategy stays flat.
- `--fee-bps`: estimated transaction cost in basis points applied when exposure changes.

## Method and limitations

The model uses recent 1-, 5-, and 10-day returns plus 10-day realized volatility. At each close, it is refit only on examples whose next-day outcome is already observed; its prediction is applied to the following close-to-close return. The strategy is long-only (or flat), has no leverage, and charges the configured cost when its position changes. This simple baseline does not model intraday execution, market impact, taxes, liquidity, survivorship bias, or a risk-free rate. Results on the included synthetic data have no predictive meaning.
