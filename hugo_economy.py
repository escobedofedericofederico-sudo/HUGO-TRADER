"""HUGO economic engine: auditable sales ledger and capital allocation.

Records manual business activity and protects capital. It does not create
sales, access payment accounts, place trades, or promise profits.
"""
from __future__ import annotations
import argparse, json, os, tempfile
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

ZERO = Decimal("0")
DEFAULT_STATE = {
    "version": 1, "currency": "ARS", "available": "0.00",
    "reserve": "0.00", "business_growth": "0.00", "trading": "0.00",
    "contributed_capital": "0.00", "unallocated_profit": "0.00",
    "cumulative_net_profit": "0.00", "loss_carryforward": "0.00", "reserve_target": "0.00", "events": [],
}

def money(value: Any) -> Decimal:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError("Amount must be a valid number") from exc
    if not amount.is_finite() or amount < ZERO:
        raise ValueError("Amount must be finite and non-negative")
    return amount.quantize(Decimal("0.01"))

def signed_money(value: Any) -> Decimal:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError("Amount must be a valid number") from exc
    if not amount.is_finite():
        raise ValueError("Amount must be finite")
    return amount.quantize(Decimal("0.01"))

def fmt(value: Decimal) -> str:
    return str(value.quantize(Decimal("0.01")))

def _read(path: str | Path) -> dict:
    target = Path(path)
    if not target.exists():
        state = json.loads(json.dumps(DEFAULT_STATE))
        _write(target, state)
        return state
    with target.open(encoding="utf-8") as handle:
        state = json.load(handle)
    for key in DEFAULT_STATE:
        if key not in state:
            if key == "loss_carryforward":
                state[key] = "0.00"
            else:
                raise ValueError(f"Ledger is missing required field: {key}")
    if state["version"] != 1:
        raise ValueError("Unsupported ledger version")
    return state

def _write(path: str | Path, state: dict) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=target.name, dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(state, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        os.replace(temp_name, target)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)

def _event(state: dict, kind: str, **fields: Any) -> None:
    state["events"].append({"at": datetime.now(timezone.utc).isoformat(),
                            "type": kind, **fields})

def set_reserve_target(path: str | Path, target: Any) -> dict:
    state = _read(path)
    state["reserve_target"] = fmt(money(target))
    _event(state, "reserve_target_set", target=state["reserve_target"])
    _write(path, state)
    return state

def contribute(path: str | Path, amount: Any, note: str = "") -> dict:
    value = money(amount)
    if value <= ZERO:
        raise ValueError("Contribution must be greater than zero")
    state = _read(path)
    state["available"] = fmt(money(state["available"]) + value)
    state["contributed_capital"] = fmt(money(state["contributed_capital"]) + value)
    _event(state, "capital_contribution", amount=fmt(value), note=note)
    _write(path, state)
    return state

def record_sale(path: str | Path, revenue: Any, cost_of_goods: Any = 0,
                fees: Any = 0, note: str = "") -> dict:
    gross, cost, charges = money(revenue), money(cost_of_goods), money(fees)
    if gross <= ZERO:
        raise ValueError("Sale revenue must be greater than zero")
    net = gross - cost - charges
    state = _read(path)
    available = money(state["available"])
    if net < ZERO and -net > available:
        raise ValueError("Sale loss exceeds available cash; record funding first")
    state["available"] = fmt(available + net)
    carry = money(state["loss_carryforward"])
    unallocated = money(state["unallocated_profit"])
    if net < ZERO:
        loss = -net
        used_profit = min(unallocated, loss)
        state["unallocated_profit"] = fmt(unallocated - used_profit)
        state["loss_carryforward"] = fmt(carry + loss - used_profit)
    else:
        recovered = min(carry, net)
        state["loss_carryforward"] = fmt(carry - recovered)
        state["unallocated_profit"] = fmt(unallocated + net - recovered)
    state["cumulative_net_profit"] = fmt(signed_money(state["cumulative_net_profit"]) + net)
    _event(state, "sale", revenue=fmt(gross), cost_of_goods=fmt(cost),
           fees=fmt(charges), net_profit=fmt(net), note=note)
    _write(path, state)
    return state

def record_expense(path: str | Path, amount: Any, note: str = "") -> dict:
    value = money(amount)
    if value <= ZERO:
        raise ValueError("Expense must be greater than zero")
    state = _read(path)
    available = money(state["available"])
    if value > available:
        raise ValueError("Insufficient available cash; protected buckets cannot be spent")
    state["available"] = fmt(available - value)
    unallocated = money(state["unallocated_profit"])
    used_profit = min(unallocated, value)
    state["unallocated_profit"] = fmt(unallocated - used_profit)
    state["loss_carryforward"] = fmt(money(state["loss_carryforward"]) + value - used_profit)
    state["cumulative_net_profit"] = fmt(signed_money(state["cumulative_net_profit"]) - value)
    _event(state, "operating_expense", amount=fmt(value), note=note)
    _write(path, state)
    return state

def allocate_profit(path: str | Path, reserve_share: Any = "0.50",
                    growth_share: Any = "0.30", trading_share: Any = "0.20") -> dict:
    shares = [Decimal(str(x)) for x in (reserve_share, growth_share, trading_share)]
    if any(not x.is_finite() or x < ZERO for x in shares) or sum(shares) != Decimal("1"):
        raise ValueError("Allocation shares must be non-negative and sum exactly to 1")
    state = _read(path)
    available = money(state["available"])
    distributable = min(available, money(state["unallocated_profit"]))
    if distributable <= ZERO:
        raise ValueError("No realized, unallocated profit is available to distribute")
    target, current_reserve = money(state["reserve_target"]), money(state["reserve"])
    needed = max(ZERO, target - current_reserve)
    if needed > ZERO:
        reserve = min(distributable, needed)
        remainder = distributable - reserve
        growth = (remainder * shares[1] / (shares[1] + shares[2])).quantize(Decimal("0.01")) if remainder else ZERO
        trading = remainder - growth
    else:
        reserve, growth = (distributable * x for x in shares[:2])
        reserve, growth = reserve.quantize(Decimal("0.01")), growth.quantize(Decimal("0.01"))
        trading = distributable - reserve - growth
    state["available"] = fmt(available - distributable)
    state["reserve"] = fmt(current_reserve + reserve)
    state["business_growth"] = fmt(money(state["business_growth"]) + growth)
    state["trading"] = fmt(money(state["trading"]) + trading)
    state["unallocated_profit"] = fmt(money(state["unallocated_profit"]) - distributable)
    _event(state, "profit_allocated", total=fmt(distributable), reserve=fmt(reserve),
           business_growth=fmt(growth), trading=fmt(trading))
    _write(path, state)
    return state

def trading_readiness(path: str | Path, min_trading_capital: Any = "10000",
                      max_drawdown_pct: Any = "10", observed_drawdown_pct: Any = "0") -> dict:
    state = _read(path)
    minimum = money(min_trading_capital)
    max_dd, observed = Decimal(str(max_drawdown_pct)), Decimal(str(observed_drawdown_pct))
    if not max_dd.is_finite() or max_dd <= ZERO or not observed.is_finite():
        raise ValueError("Drawdown values must be finite and maximum must be positive")
    reserve_ok = money(state["reserve"]) >= money(state["reserve_target"])
    capital_ok = money(state["trading"]) >= minimum
    drawdown_ok = observed > -max_dd
    ready = reserve_ok and capital_ok and drawdown_ok
    equity = sum(money(state[k]) for k in ("available", "reserve", "business_growth", "trading"))
    return {
        "status": "PAPER_RESEARCH_ONLY" if ready else "NOT_READY",
        "reserve_funded": reserve_ok, "minimum_trading_capital_met": capital_ok,
        "drawdown_within_limit": drawdown_ok, "trading_capital": state["trading"],
        "total_recorded_cash": fmt(equity),
        "max_risk_budget_per_trade": fmt(money(state["trading"]) * Decimal("0.005")),
        "live_trading_authorized": False, "orders_placed": False,
        "note": "Readiness only. No exchange connection or orders are implemented.",
    }

def report(path: str | Path) -> dict:
    state = _read(path)
    keys = ("available", "reserve", "business_growth", "trading",
            "contributed_capital", "unallocated_profit", "cumulative_net_profit",
            "loss_carryforward", "reserve_target")
    return {**{key: state[key] for key in keys}, "event_count": len(state["events"]),
            "currency": state["currency"], "live_trading_authorized": False}

def main() -> None:
    parser = argparse.ArgumentParser(description="HUGO economic ledger (no automatic payments/trading)")
    parser.add_argument("--ledger", default="state/hugo_economy.json")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("reserve-target"); p.add_argument("amount")
    p = sub.add_parser("contribute"); p.add_argument("amount"); p.add_argument("--note", default="")
    p = sub.add_parser("sale"); p.add_argument("revenue"); p.add_argument("--cost", default="0")
    p.add_argument("--fees", default="0"); p.add_argument("--note", default="")
    p = sub.add_parser("expense"); p.add_argument("amount"); p.add_argument("--note", default="")
    sub.add_parser("allocate"); sub.add_parser("report")
    p = sub.add_parser("trading-check"); p.add_argument("--minimum", default="10000")
    p.add_argument("--drawdown", default="0")
    args = parser.parse_args()
    if args.command == "reserve-target": result = set_reserve_target(args.ledger, args.amount)
    elif args.command == "contribute": result = contribute(args.ledger, args.amount, args.note)
    elif args.command == "sale": result = record_sale(args.ledger, args.revenue, args.cost, args.fees, args.note)
    elif args.command == "expense": result = record_expense(args.ledger, args.amount, args.note)
    elif args.command == "allocate": result = allocate_profit(args.ledger)
    elif args.command == "report": result = report(args.ledger)
    else: result = trading_readiness(args.ledger, args.minimum, observed_drawdown_pct=args.drawdown)
    print(json.dumps(result, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
