# HUGO-TRADER MQL4 EA

## Estado

`Experts/HUGO_TRADER_DemoOnly.mq4` is an educational, long-only SMA crossover Expert Advisor. It is source code only. The repository does not contain a compiled `.ex4`, and no MetaEditor compilation, Strategy Tester run, or broker demo execution has been verified by GitHub Actions.

The EA is deliberately disabled by default:

- `EnableDemoTrading=false` on a fresh attach.
- `OnInit`, `OnTick`, and every order-opening/closing function reject environments that are neither MT4 demo nor Strategy Tester.
- Strategy Tester is allowed because its orders are simulated.
- No broker credentials, passwords, API keys, or tokens are read or stored.

Do not attach it to a real account. Do not change the guards to make a real account pass.

## Entry and risk controls

- One active order maximum per symbol and magic number. Any BUY/SELL market order or BUY LIMIT/SELL LIMIT/BUY STOP/SELL STOP pending order with the same symbol/magic blocks a new entry, because a pending order can later become a market position.
- The EA does not create pending orders; this check also protects against an accidental collision with another EA or manually placed pending order using the same magic number.
- Order management requires both the configured symbol/magic pair and the `HUGO-TRADER DEMO ONLY` comment prefix. If a broker removes or rewrites that prefix, the EA treats ownership as unknown, pauses entries/protection processing, and requires manual inspection instead of closing a possibly unrelated order. The comment is a secondary marker, not a substitute for a dedicated magic number.
- `MagicNumber` must be a positive integer. Zero is rejected because MT4 manual orders commonly use magic 0; use a dedicated positive value that is not shared with another EA.
- The conflicting-order check is repeated inside the entry function immediately before sizing and sending the order.
- The open-BUY lookup uses three states: found, confirmed none, or unknown. If MT4 cannot select any order during this lookup, the current strategy tick is aborted; the EA does not interpret a failed read as an empty order pool.
- Risk percentage is limited to 1% of current account equity.
- Stop-loss is mandatory. Take-profit may be disabled with zero.
- Lot size is rounded down to the broker lot step. The EA never rounds up to the minimum lot when that would exceed the estimated risk budget.
- The maximum lot is capped and then rounded down to the lot step.
- The estimate reserves the spread and configured slippage for entry and stop execution. Set `EstimatedRoundTurnCommissionPerLot` to the broker's estimated entry-plus-exit commission per lot, in account currency. The default is zero, so commission is not included unless configured.
- Spread, broker stop-level, and free-margin checks must pass.
- A live terminal must report `IsConnected()` before cached quotes are refreshed or used for order operations. While disconnected, the EA pauses entries and position-protection checks instead of repeatedly attempting an impossible emergency close; the operator must inspect open positions and reconnect. Strategy Tester is exempt because it uses simulated quotes.
- Quotes, point size, symbol tick values, equity, calculated risk, and free-margin results must be finite and positive where required. Crossed or unavailable quotes block order operations.
- After entry, the EA classifies protective-stop state as **valid**, **confirmed invalid**, or **unknown**. A confirmed invalid stop (missing, above the BUY open price, beyond the configured stop plus slippage reserve, or at/above current Bid) triggers a demo-only emergency-close attempt. If order selection or quote validation fails, the state is **unknown**: the EA pauses entries and does not guess that the stop is invalid or send a speculative close. The operator must inspect the terminal before resuming.
- On every tick, before the new-bar strategy gate, it rechecks each matching open BUY. Confirmed-invalid protection can trigger a demo-only emergency-close attempt; unknown order/quote state pauses the tick without an automatic close. A failed emergency close is logged as critical and requires manual terminal inspection.
- The protection check also runs when `EnableDemoTrading=false`. In that safe mode it is read-only: it warns if protection is invalid or cannot be verified, but it never sends an emergency close or a new entry.
- If MT4 cannot select/read any order while scanning the open-order pool, the EA treats the account/order state as unknown: the protection monitor pauses the tick and the entry guard blocks new entries instead of assuming no position exists.
- This emergency close is best effort. Broker rejection, connection loss, market gaps, or execution outages can prevent a close.

These checks reduce known risks; they do not guarantee that actual loss cannot exceed the estimate. Tick value, spread, slippage, commission, and broker execution rules can change.

## Local validation

1. In MT4, choose **File → Open Data Folder**.
2. Copy `Experts/HUGO_TRADER_DemoOnly.mq4` into the terminal's `MQL4/Experts` folder.
3. Open MetaEditor and compile the file. Resolve every compiler error before continuing. The repository does not supply a compiled `.ex4`.
4. Run Strategy Tester on historical data. Inspect the Journal and Experts tabs, confirm the EA is identified as the demo-only build, and verify that stop-losses are present on every opened BUY.
5. Only after the tester checks, attach it to an MT4 demo account and set `EnableDemoTrading=true`. Confirm the terminal is logged into a demo account before enabling AutoTrading.
6. If any critical stop/close warning appears, stop the test and inspect the order manually. Do not move to real funds.

The Python CI test `tests/test_mql4_safety.py` checks selected source-code safeguards. It is a static regression check, not an MQL4 compiler, broker simulator, or proof of execution behavior.
