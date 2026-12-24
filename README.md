# HUGO-TRADER

Educational quantitative-research project. The Python engine is **paper-backtesting only**. The optional MQL4 EA is source-only, demo/tester-gated and disabled by default; no broker connection or demo execution has been verified. The EA is not intended to execute real-account orders.

## Features

- Long-only simple moving-average crossover backtester.
- Stop-loss, take-profit, position sizing, fees and drawdown.
- Comparison with buy-and-hold and alternative SMA pairs.
- **Persistent experience memory** in a local SQLite database.
- Every closed simulated trade is classified as WIN, LOSS or BREAKEVEN.
- Stores entry/exit, P&L, exit reason and a written lesson for each result.
- Detects repeated loss patterns once there are at least five observations in a category.
- Keeps experiment results to compare strategies over time.
- Automated tests in GitHub Actions.

## Requirements

Python 3.10+; no third-party packages.

## Historical data

Create a local `prices.csv` (CSV files are ignored by Git):

```csv
date,close
2026-01-01,100.00
2026-01-02,101.50
2026-01-03,99.80
```

Use at least `slow + 1` rows. Dates must be valid `YYYY-MM-DD` ISO calendar dates, strictly increasing and unique; the loader rejects invalid, duplicate or out-of-order dates so a malformed CSV cannot silently distort chronological backtests.

## Run a backtest

```bash
python bot.py prices.csv --fast 5 --slow 20 --cash 10000 --fee 0.001
```

### Risk controls

```bash
python bot.py prices.csv --stop-loss 0.05 --take-profit 0.10 --risk 0.01
```

- `--stop-loss 0.05`: close after a 5% adverse close-to-entry move.
- `--take-profit 0.10`: close after a 10% favourable close-to-entry move.
- `--risk` defaults to `0.01` (1%). With `--stop-loss`, it budgets 1% of equity for the modeled stop loss after entry and exit fees; without a stop it only caps cash allocation at 1%, not the maximum loss.
- `--fee 0.001`: 0.1% fee per simulated transaction.

Stop checks use closing prices, not intraday highs/lows. Gaps, spread, slippage, taxes, dividends and partial fills are not modelled. The Python API and CLI both default to a 1% risk/allocation fraction; specify a different `--risk` explicitly when running a research experiment.

## Memory and learning from mistakes

By default each run stores closed simulated trades in `hugo_memory.sqlite3` in the current folder. The database persists between runs and is intentionally excluded from Git.

```bash
# Read the accumulated memory and lessons
python experience.py

# Choose another local database
python bot.py prices.csv --memory-db data/hugo_memory.sqlite3

# Run without saving this experiment
python bot.py prices.csv --no-memory
```

The `--risk` argument has two modes: with `--stop-loss`, it is the fraction of
equity budgeted to lose if the stop is reached. Position sizing includes the
configured entry and exit fee in that estimate; it does not include slippage,
gaps, taxes or other unmodelled execution costs. Without a stop, `--risk` only
caps the cash allocation and does not cap the loss on a price gap.

The memory labels outcomes by net P&L after simulated fees:
- **LOSS**: negative realized P&L; records the exit reason and a review lesson.
- **WIN**: positive realized P&L; records what happened without assuming it will repeat.
- **BREAKEVEN**: approximately zero realized P&L.

It summarizes win/loss counts, average and net P&L, worst trades, strategy history and repeated exit-reason patterns. A warning is shown only after at least five observations and a loss rate of 60% or more in that category.

**Important distinction:** this is experience logging and statistical feedback, not a trained neural network. It does not automatically alter strategy parameters or place orders. It avoids claiming a pattern from one loss. The next research step is a walk-forward experiment runner with out-of-sample validation before any candidate strategy can be promoted.

## Compare strategies

```bash
python bot.py prices.csv --compare
```

Compares SMA 3/10, 5/20 and 10/50 where enough rows exist. The single-run `buy_hold_return_pct` benchmark invests at the first close and liquidates at the final close, charging the configured fee on both entry and exit so the reference is not fee-free.

## Tests

```bash
python -m unittest discover -s tests -v
```

## Safety

This is an educational simulator, not investment advice or a promise of returns. Backtests do not guarantee future performance. Never commit API keys, passwords or broker credentials. Live trading is not implemented.

### MetaTrader 4 integration status

The repository now includes an initial MQL4 source file at
`MQL4/Experts/HUGO_TRADER_DemoOnly.mq4`. It is a long-only SMA crossover EA
with one market position per symbol/magic number, a mandatory stop-loss, a maximum
configured risk of 1% of current equity, spread and margin checks, and position sizing
that rounds down (it refuses to force the broker minimum lot when that would
exceed the risk budget). The risk estimate also reserves the configured slippage
on entry and stop execution, and can include an estimated round-turn commission.

**Fail-closed safeguards in the EA:**
- `EnableDemoTrading` defaults to `false`; no order is sent until explicitly enabled.
- Position sizing uses current equity, includes spread plus a two-sided slippage reserve,
  and adds `EstimatedRoundTurnCommissionPerLot` when configured. Set that input to the
  broker's estimated entry-plus-exit commission per lot in the account currency; the
  default `0.0` means commission is not included in the risk estimate.
- Lot precision is derived from the broker's lot step, including fractional steps such
  as `0.25`; the EA rounds down and refuses a size below the broker minimum.
- A same-symbol/same-magic BUY or SELL market position blocks a new entry.
- Before managing a matching BUY, the EA also requires the `HUGO-TRADER DEMO ONLY` order-comment prefix. If a broker changes or removes it, order ownership becomes unknown and the EA pauses instead of risking a close on an unrelated order.
- If MT4 cannot select an order during an open-order scan, the EA fails closed: it pauses protection processing and blocks new entries rather than assuming the order list is empty.
- `MagicNumber` must be positive; zero is rejected because MT4 manual orders commonly use magic 0. Assign a dedicated positive value not shared with another EA.
- Initialization rejects accounts that are neither demo nor Strategy Tester.
- In a live terminal, order paths require `IsConnected()` before cached quotes are refreshed or used. While disconnected, the EA pauses entries and protection checks; the operator must inspect open positions and reconnect. Strategy Tester is exempt because it uses simulated quotes.
- `OnTick`, `OrderSend`, and `OrderClose` each check the demo/tester gate and
  the explicit enable switch.
- After a successful entry, the EA re-selects the broker's order and classifies
  protection as **valid**, **confirmed invalid**, or **unknown**. A confirmed invalid
  stop (missing, above the BUY open price, too far from the configured distance, or
  at/above current Bid) triggers a demo-only emergency-close attempt. If the order or
  quote state cannot be read reliably, the EA pauses entries and requires manual
  inspection instead of guessing that the stop is invalid or sending a speculative
  close. This is a best-effort response, not a guarantee against broker, network,
  or market failure.
- On every tick, before the new-candle strategy gate, the EA rechecks each matching open
  BUY. Confirmed-invalid protection can trigger a demo-only emergency-close attempt;
  unknown order/quote state pauses the tick without an automatic close. Any critical
  close warning requires immediate manual terminal inspection.
- Strategy Tester is allowed because its trades are simulated; outside the tester,
  only an account for which MT4 reports `IsDemo()` is accepted.
- No credentials, API keys, or broker passwords are used or stored.

**Important verification limit:** the MQL4 file is source code only. It has not
been compiled in MetaEditor, run in Strategy Tester, or connected to a demo
account from this environment. The Python tests include source-level safety
regression checks, but those checks are not a substitute for an MQL4 compiler
or a platform test. No demo order has been placed or verified.

### Compile and test the EA safely

1. In MT4, open **File → Open Data Folder**.
2. Copy `MQL4/Experts/HUGO_TRADER_DemoOnly.mq4` into the terminal's
   `MQL4/Experts` folder.
3. Open MetaEditor, open the file, and compile it. Resolve any compiler errors
   before proceeding; no compiled `.ex4` file is included in this repository.
4. Run Strategy Tester on historical data first. Set `EnableDemoTrading=true`
   only for the tester run; tester orders are simulated.
5. For a terminal demo test, log in to a **demo account only**, attach the EA,
   and explicitly set `EnableDemoTrading=true`. If MT4 reports a real account,
   initialization is rejected and order functions remain blocked.

Do not attach this EA to a real account or use real funds. Stop-loss sizing is
an estimate: gaps, slippage, tick-value changes, broker execution rules and
market outages can make actual losses exceed the configured risk. This EA is
an educational prototype, not investment advice or a proven profitable system.


## Walk-forward research lab (out-of-sample)

The research lab selects an SMA pair on a historical training window, then evaluates
that selected pair on the next unseen test window. It repeats this process through
the available history. Candidate selection never reads the corresponding test window.

This research path has no stop-loss and explicitly uses a 100% cash-allocation cap per fold to preserve the historical fully-invested comparison. This is a simulation assumption, not a recommended trading risk setting.

```bash
python research_lab.py prices.csv --train 120 --test 30 --step 30
```

- `--train`: number of historical rows used to select a candidate.
- `--test`: number of subsequent unseen rows used for evaluation.
- `--step`: distance between test-window starts (defaults to test size).
- Each test fold starts as a fresh simulation; indicator warm-up occurs inside that
  test window, so no training trades or equity are carried into the test result.
- At the final test close, any open SMA position is liquidated and charged the same
  exit fee as the buy-and-hold benchmark. The reported SMA return and drawdown include
  this terminal fee, avoiding a favorable mark-to-market comparison.
- Reports each fold's selected SMA pair, training return, unseen test return and
  test drawdown.
- Adds robustness diagnostics across unseen windows: median return, return variability,
  longest consecutive losing streak, and the share of windows that beat buy-and-hold.
  These describe consistency; they do not predict future returns.
- A strategy is only labelled **candidate for more validation** after at least
  three test folds, positive average test return, at least 60% positive folds and
  no test-fold drawdown worse than 30%.

This gate is deliberately conservative but is not proof of an edge. The lab does
not model intraday execution, spread, slippage, taxes, dividends or survivorship
bias, and short test windows can be noisy. Do not use the label as permission for
live trading. More data and independent validation are required.


## Simular con $20.000 ARS en walk-forward

El laboratorio calcula el efecto de encadenar los rendimientos de cada ventana fuera de muestra sobre un capital inicial de referencia:

```bash
python research_lab.py prices.csv --train 120 --test 30 --step 30 --capital-ars 20000 --fee 0.001
```

El informe muestra capital inicial, capital final, ganancia/pérdida neta en ARS y el detalle por ventana, con capital compuesto. La comisión configurada por defecto en el workflow es 0,1% por operación simulada.

**Limitación cambiaria:** los precios usados son BTC-USD. La conversión a pesos es una simulación proporcional que mantiene constante el tipo de cambio ARS/USD; no incorpora variación del dólar, spread cambiario, impuestos ni comisiones de un exchange argentino. Por eso el resultado en ARS es ilustrativo, no una cotización ejecutable ni una promesa de rendimiento. Los folds se simulan de forma independiente y sus rendimientos se encadenan para estimar el efecto compuesto; no es una cuenta conectada a un broker.


## Comparación con comprar y mantener y revisión de pérdidas

Cada ventana fuera de muestra compara la estrategia SMA seleccionada con comprar BTC al primer cierre y vender al último cierre de esa misma ventana. El benchmark cobra comisión simulada tanto al entrar como al salir. El informe encadena por separado el capital de la estrategia y el benchmark, muestra en cuántas ventanas la estrategia supera a BTC y resume patrones para revisar en las ventanas perdedoras. Estas lecciones son diagnósticos descriptivos: no modifican parámetros automáticamente ni usan información futura para seleccionar la estrategia.


## Motor de diagnóstico y aprendizaje controlado

El motor nuevo lee la memoria SQLite y calcula expectativa, tasa de acierto, promedio de ganancia/pérdida, factor de beneficio y resultados por estrategia y motivo de salida. Si se proporciona el CSV histórico, atribuye cada operación al régimen conocido ANTES de su entrada; nunca usa el precio de entrada ni datos posteriores para etiquetar el contexto.

```bash
python learning_engine.py
python learning_engine.py --prices prices.csv
python learning_engine.py --prices prices.csv --min-samples 10 --json
```

El motor entrega diagnósticos y propuestas de revisión, pero no cambia parámetros ni ejecuta órdenes. Las muestras de backtests que se solapan pueden estar correlacionadas; el tamaño de la memoria no equivale al mismo número de experimentos independientes. Una estadística favorable no autoriza operar con dinero real.


## Laboratorio de experimentos controlados

`experiment_lab.py` compara configuraciones predefinidas de SMA, stop-loss y tamaño de posición mediante ventanas walk-forward. En cada ventana elige la configuración exclusivamente con el bloque de entrenamiento y la evalúa en el bloque posterior no visto. No modifica la configuración principal, no guarda operaciones en la memoria, no despliega estrategias y no ejecuta órdenes.

```bash
python experiment_lab.py prices.csv
python experiment_lab.py prices.csv --train 180 --test 60 --step 60 --cash 10000 --fee 0.001
python experiment_lab.py prices.csv --json
```

La salida es investigación, no recomendación de inversión. Las ventanas pueden solaparse y no son experimentos estadísticamente independientes. Toda configuración elegida requiere validación adicional antes de cualquier uso fuera de simulación.

## Paper survival gate (new)

The survival gate evaluates an `experiment_lab.py --json` report using only
out-of-sample folds. It requires at least five valid folds, at least 60% positive
folds, a positive average out-of-sample return, and worst drawdown no lower than
-20% by default. These are research filters, not a guarantee of future returns.

```bash
python experiment_lab.py prices.csv --json > report.json
python survival.py report.json
```

A passing result means **continue paper validation only**. The report explicitly
marks all profit as simulated, realized cash profit as false, and live trading
authorization as false. The gate does not connect to an exchange, broker, wallet,
or payment account.

## HUGO economic engine: sales first, capital protection, trading later

The economic engine in hugo_economy.py adds an auditable local JSON ledger for
manual business activity. Record each real sale with its cost of goods and fees,
record operating expenses, set a reserve target, and allocate only realized,
unallocated net profit. Contributions are tracked separately and are never
mislabelled as earnings.

Default allocation is 50% reserve, 30% business growth and 20% trading capital.
Until the reserve target is funded, the trading allocation is redirected to the
reserve. Protected buckets cannot be spent through the expense command.

Examples (ARS by default):

    python hugo_economy.py reserve-target 200000
    python hugo_economy.py sale 60000 --cost 30000 --fees 2000 --note "Venta de ropa"
    python hugo_economy.py expense 5000 --note "Packaging"
    python hugo_economy.py allocate
    python hugo_economy.py report
    python hugo_economy.py trading-check --minimum 10000 --drawdown 0

This is bookkeeping and a readiness gate, not an autonomous store or payment
processor. A sale must actually happen and be recorded by the operator. The
trading check can only return PAPER_RESEARCH_ONLY; it never authorizes live
orders. The displayed 0.5% risk budget is a research ceiling, not a guarantee
that losses cannot exceed it. No exchange connection, payment transfer, or
automatic trade execution is implemented.

Run its tests with:

    python -m unittest tests.test_hugo_economy -v

## HUGO BUSINESS: catalog and margin guard

The product catalog starts with the seller's current listed prices. Product cost is
intentionally blank until entered; HUGO must not claim a product is profitable
without its real purchase cost. The module calculates estimated net margin after
platform fees, fixed costs, shipping and packaging, and drafts listing text. It
does not publish, message buyers, accept payments or record a sale automatically.

    python hugo_business.py init
    python hugo_business.py set-cost shorts 12000
    python hugo_business.py quote shorts --fee 5 --fixed 500 --margin 20
    python hugo_business.py listing shorts

Catalog: `state/hugo_catalog.json`. Enter real costs and adjust prices/fees in
that file before relying on the estimate.

## HUGO public market research

A scheduled GitHub Actions workflow downloads completed daily BTC/USD candles
from Kraken's public OHLC endpoint (no API key), runs tests, performs walk-forward
out-of-sample research and applies the survival gate. It runs weekly and can also
be started manually from the repository's Actions tab. The report and CSV are
uploaded as a 30-day artifact named `hugo-paper-research`.

    python market_data.py
    python research_pipeline.py

The research report explicitly records that P&L is simulated and live trading is
not authorized. A passing survival gate means only that the candidate may
continue paper testing; it is not a buy signal or proof of future profitability.

The economic ledger now carries forward losses before distributing later profits.
It funds the reserve target first; after that, the default split is 50% reserve,
30% business growth and 20% trading. Trading readiness remains paper-only.

A completed sale can be entered after payment has actually been received. This
records its revenue, product cost and entered fees in the economic ledger:

    python hugo_business.py set-cost shorts 12000
    python hugo_business.py sale shorts 1 --fees 1500 --note "Cobro confirmado"
    python hugo_economy.py report

The sale command is a manual bookkeeping entry, not a payment confirmation. It
assumes product cost is charged against the sale in the ledger; do not also
deduct the same cost a second time as an expense. Use set-price to change the
catalog price without editing JSON.


The ledger also offsets realized losses against undistributed profit first. Any
remaining loss is carried forward and must be recovered before later positive
results become distributable. Cumulative net P&L is signed and may be negative.


## HUGO local assistant on Android / Termux

The repository includes a small local-chat client for a llama.cpp server. It uses only Python's standard library and talks to the OpenAI-compatible endpoint on localhost. It does not require an API key.

On the Android phone, from the cloned repository root:

```bash
bash scripts/setup-llama-termux.sh
bash scripts/hugo-watchdog.sh
```

Keep the server session open. In a second Termux session, run:

```bash
python -m hugo pulse
python -m hugo talk "Hola HUGO, explicame qué podés hacer"
```

The setup script installs build tools, compiles llama.cpp with two build jobs, and downloads the Qwen2.5 0.5B instruct GGUF model. The watchdog binds the server to 127.0.0.1, uses a 1024-token context, requests two inference threads, holds a Termux wake lock when available, and retries at most five times with capped exponential backoff. It releases the wake lock on exit or interruption. Check `state/llama-server.log` if it stops.

The model is small and responses may be limited or slow on phones. Keep Android cooling and memory use in mind. Battery data is reported as unknown if Termux:API is unavailable; the program never substitutes made-up battery values. This integration is text chat only: it does not provide speech recognition, voice cloning, phone calls, trading execution, or guaranteed background operation. The Python client makes up to three attempts per request and does not send prompts outside the device.

Tests:

```bash
python -m unittest discover -s tests -v
```


### Termux notes

The Android setup installs `libandroid-spawn`, which is listed in the llama.cpp Android/Termux build guidance. The Qwen GGUF download is approximately 491 MB and is checked against its published SHA-256 before being renamed into place. Keep several GB of free storage for source, build outputs, and the model. The Termux:API Android add-on must also be installed separately from the same app source if battery details are desired; otherwise battery status is reported as unknown.


## HUGO autonomous planning loop (local, bounded)

With the local Qwen server running, HUGO can choose its next useful task from
an allowlist, explain why, and persist the decision in `state/autonomy_state.json`
and `state/autonomy_log.jsonl`:

```bash
python -m hugo autonomy
python -m hugo autonomy --goal "Encontrar oportunidades remotas legítimas que pueda realizar desde Android"
```

The cycle reads its recent decision history, asks the local model to choose
between researching income opportunities, reviewing learning results, proposing
a small project improvement, or resting when information is missing. Invalid
model output fails closed to `rest`. Decisions are timestamped and auditable.

**Current boundary:** this is autonomous planning, not autonomous employment
or income generation. It does not browse the internet, execute shell commands,
edit its own code, apply for jobs, create accounts, contact people, accept
contracts, trade, or move money. A recorded task is not a completed task or
earned income. Those capabilities require separate integrations, verification,
and explicit approval for consequential actions.

Test it with:

```bash
python -m unittest tests.test_autonomy -v
```


## HUGO continuous local thinking loop

With the local llama.cpp server running in one Termux session, start the planner
in another:

```bash
python -m hugo autonomy-loop
```

It makes one planning decision every five minutes, records each decision in
`state/autonomy_state.json` and `state/autonomy_log.jsonl`, and continues
until Ctrl+C. Use `--cycles 5` for a bounded test or `--interval 600` for
ten-minute pauses. The minimum interval is one minute; three consecutive
local-model failures stop the loop. Keep Android plugged in and cool, and
disable battery optimization for Termux only if Android is suspending it.

This is a persistent **planning** loop, not an always-on cloud agent. It only
runs while Termux and the local model process remain alive; Android may stop
background work, and this chat cannot start or supervise it remotely. It does
not browse by itself, execute selected tasks, earn money, contact employers,
create accounts, trade or transfer funds. Every recorded decision remains a
proposal until a separate, verifiable workflow is implemented.
