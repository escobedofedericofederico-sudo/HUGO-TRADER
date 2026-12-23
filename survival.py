"""Evidence-based survival gate for HUGO-TRADER research reports.

This module only evaluates out-of-sample PAPER results. It never places orders,
moves funds, or authorizes live deployment.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any


def evaluate_report(
    report: dict[str, Any],
    *,
    min_folds: int = 5,
    min_positive_fraction: float = 0.60,
    min_average_return_pct: float = 0.0,
    max_drawdown_pct: float = 20.0,
) -> dict[str, Any]:
    """Evaluate an experiment_lab report without treating paper P&L as cash."""
    if min_folds < 1:
        raise ValueError("min_folds must be at least 1")
    if not 0 < min_positive_fraction <= 1:
        raise ValueError("min_positive_fraction must be in (0, 1]")
    if not math.isfinite(min_average_return_pct):
        raise ValueError("min_average_return_pct must be finite")
    if not math.isfinite(max_drawdown_pct) or max_drawdown_pct <= 0:
        raise ValueError("max_drawdown_pct must be finite and positive")

    try:
        folds = int(report["valid_folds"])
        positive = int(report["positive_oos_folds"])
        average = float(report["average_oos_return_pct"])
        worst_drawdown = float(report["worst_oos_drawdown_pct"])
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Report is missing valid out-of-sample metrics") from exc

    if folds < 0 or positive < 0 or positive > folds:
        raise ValueError("Invalid fold counts in report")
    if not all(math.isfinite(x) for x in (average, worst_drawdown)):
        raise ValueError("Report metrics must be finite")
    if folds == 0:
        positive_fraction = 0.0
    else:
        positive_fraction = positive / folds

    checks = {
        "enough_out_of_sample_folds": folds >= min_folds,
        "enough_positive_folds": positive_fraction >= min_positive_fraction,
        "positive_average_return": average > min_average_return_pct,
        "drawdown_within_limit": worst_drawdown >= -max_drawdown_pct,
    }
    passed = all(checks.values())
    return {
        "status": "SURVIVES_PAPER_GATE" if passed else "REJECTED_PAPER_GATE",
        "checks": checks,
        "valid_folds": folds,
        "positive_oos_folds": positive,
        "positive_fraction": positive_fraction,
        "average_oos_return_pct": average,
        "worst_oos_drawdown_pct": worst_drawdown,
        "profit_is_simulated": True,
        "realized_cash_profit": False,
        "live_trading_authorized": False,
        "next_step": (
            "Continue paper validation; this result is not permission to trade live."
            if passed
            else "Do not promote this strategy; collect more data or improve it, then retest."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evalúa un JSON de experiment_lab; solo investigación en papel."
    )
    parser.add_argument("report_json", type=Path)
    parser.add_argument("--min-folds", type=int, default=5)
    parser.add_argument("--min-positive-fraction", type=float, default=0.60)
    parser.add_argument("--max-drawdown", type=float, default=20.0)
    args = parser.parse_args()
    with args.report_json.open(encoding="utf-8") as handle:
        report = json.load(handle)
    result = evaluate_report(
        report,
        min_folds=args.min_folds,
        min_positive_fraction=args.min_positive_fraction,
        max_drawdown_pct=args.max_drawdown,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
