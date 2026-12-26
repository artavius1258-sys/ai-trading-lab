"""Build a local, offline paper-research dashboard from closed MNQ candles."""
import argparse
import datetime as dt
import html
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from trading_lab.futures_model import load_candles, signal
from trading_lab.structure import timeframe_view


def build_view(bars, at):
    bars = [b for b in bars if b.time <= at]
    if not bars:
        raise ValueError("no closed candles at requested time")
    age = (at - bars[-1].time).total_seconds()
    log = []
    for end in range(max(0, len(bars) - 12), len(bars)):
        try:
            s = signal(bars, end)
            log.append({k: s[k] for k in ("timestamp", "side", "up_score", "stop_points", "target_points")})
        except ValueError:
            continue
    latest = log[-1] if log and log[-1]["timestamp"] == bars[-1].time.isoformat() else None
    return {"as_of": at.isoformat(), "age_seconds": age, "fresh": 0 <= age <= 90,
            "latest": latest, "log": list(reversed(log)),
            "timeframes": timeframe_view(bars), "closes": [b.close for b in bars[-120:]]}


def render(view):
    esc = lambda x: html.escape(str(x), quote=True)
    prices = view["closes"]
    lo, hi = min(prices), max(prices)
    points = " ".join(f"{10 + i * 780 / max(1, len(prices)-1):.1f},{150 - (p-lo)*130/max(hi-lo, 0.01):.1f}"
                      for i, p in enumerate(prices))
    latest = view["latest"]
    side = latest["side"] if latest and view["fresh"] else "NO_TRADE"
    score = f'{latest["up_score"]:.3f}' if latest else "Unavailable"
    frames = "".join(f'<tr><td>{esc(k)}</td><td>{esc(v["bias"])}</td><td>{esc(", ".join(v["events"]) or v["reason"])}</td></tr>'
                     for k, v in view["timeframes"].items())
    rows = "".join(f'<tr><td>{esc(r["timestamp"])}</td><td>{esc(r["side"])}</td><td>{r["up_score"]:.3f}</td>'
                   f'<td>{r["stop_points"]:.2f} / {r["target_points"]:.2f}</td></tr>' for r in view["log"])
    return f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MNQ paper research</title><style>
body{{background:#101827;color:#e5edf8;font:16px system-ui;margin:0}}main{{max-width:1000px;margin:auto;padding:24px}}
section{{background:#192538;border:1px solid #30415a;border-radius:12px;padding:18px;margin:16px 0}}
h1,h2{{margin:0 0 12px}}small,p{{color:#b5c5db}}table{{width:100%;border-collapse:collapse}}td,th{{text-align:left;padding:9px;border-bottom:1px solid #30415a}}svg{{width:100%}}.badge{{color:#66e0bd;font-size:24px;font-weight:700}}.scroll{{overflow:auto}}
</style><main><h1>MNQ paper research</h1><small>Offline snapshot · {esc(view["as_of"])}</small>
<section><h2>Signal</h2><div class="badge">{esc(side)}</div><p>Up score {score} · data age {view["age_seconds"]:.0f}s · {"fresh" if view["fresh"] else "stale"}</p>
<p>Research score is uncalibrated. No order is placed. Account and calendar risk gates must be checked separately.</p>
<svg viewBox="0 0 800 170" role="img" aria-label="Recent closing prices"><polyline fill="none" stroke="#66e0bd" stroke-width="2" points="{points}"/></svg><small>Recent closes · {lo:.2f}–{hi:.2f}</small></section>
<section><h2>Timeframe structure</h2><div class="scroll"><table><tr><th>Timeframe</th><th>Bias</th><th>Observed pattern</th></tr>{frames}</table></div>
<p>Patterns use completed UTC-aligned bars and confirmed pivots. They do not identify institutional orders.</p></section>
<section><h2>Recent signal log</h2><div class="scroll"><table><tr><th>Closed at</th><th>Side</th><th>Up score</th><th>Stop / target points</th></tr>{rows}</table></div></section>
</main></html>'''


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--at", help="ISO timestamp with offset; defaults to now")
    args = p.parse_args()
    try:
        at = dt.datetime.fromisoformat(args.at.replace("Z", "+00:00")) if args.at else dt.datetime.now(dt.timezone.utc)
        if at.tzinfo is None:
            raise ValueError("--at requires a timezone offset")
        view = build_view(load_candles(args.csv), at)
        with args.output.open("x", encoding="utf-8") as f:
            f.write(render(view))
        print(f"Dashboard written to {args.output}")
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
