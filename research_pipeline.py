"""Run public-data, walk-forward paper research and HUGO survival gate."""
from __future__ import annotations
import argparse, json
from datetime import datetime, timezone
from pathlib import Path
from bot import load_bars
from experiment_lab import run_experiments
from survival import evaluate_report
from market_data import download_daily
def run(output="reports/latest_research.json", csv_path="data/btc_usd_daily.csv"):
    source = download_daily(output=csv_path); bars = load_bars(csv_path)
    experiment = run_experiments(bars, train_size=180, test_size=60, step_size=60,
                                 initial_cash=10000.0, fee_rate=0.002, min_trades=2)
    gate = evaluate_report(experiment, min_folds=5, min_positive_fraction=0.60,
                           min_average_return_pct=0.0, max_drawdown_pct=20.0)
    report = {"created_at": datetime.now(timezone.utc).isoformat(), "market_data": source,
              "bars_used": len(bars), "fees_per_side": 0.002, "experiment": experiment,
              "survival_gate": gate, "cash_profit_realized": False,
              "live_trading_authorized": False, "orders_placed": False,
              "interpretation": "Historical public data and simulated fills only; not realized profit."}
    target = Path(output); target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report
def main():
    parser = argparse.ArgumentParser(description="HUGO automated paper research pipeline")
    parser.add_argument("--output", default="reports/latest_research.json")
    parser.add_argument("--csv", default="data/btc_usd_daily.csv")
    args = parser.parse_args(); report = run(args.output, args.csv)
    print(json.dumps({"data": report["market_data"], "valid_folds": report["experiment"]["valid_folds"],
        "positive_folds": report["experiment"]["positive_oos_folds"],
        "average_oos_return_pct": report["experiment"]["average_oos_return_pct"],
        "worst_oos_drawdown_pct": report["experiment"]["worst_oos_drawdown_pct"],
        "survival_status": report["survival_gate"]["status"],
        "realized_cash_profit": False, "live_trading_authorized": False}, indent=2, ensure_ascii=False))
if __name__ == "__main__": main()
