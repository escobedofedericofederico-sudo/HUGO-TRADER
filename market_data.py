"""Fetch public Kraken daily OHLC data; no API key or private account access."""
from __future__ import annotations
import argparse, csv, json
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import URLError, HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
API = "https://api.kraken.com/0/public/OHLC"
def download_daily(pair="XBTUSD", output="data/btc_usd_daily.csv"):
    request = Request(API + "?" + urlencode({"pair": pair, "interval": 1440}),
                      headers={"User-Agent": "HUGO-TRADER-research/1.0"})
    try:
        with urlopen(request, timeout=25) as response: payload = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"No se pudo descargar OHLC público de Kraken: {exc}") from exc
    if payload.get("error"): raise RuntimeError("Kraken API error: " + "; ".join(payload["error"]))
    result = payload.get("result", {}); keys = [key for key in result if key != "last"]
    if len(keys) != 1: raise RuntimeError("Respuesta Kraken inesperada: no se pudo identificar el par")
    rows = result[keys[0]]
    if len(rows) < 241: raise RuntimeError(f"Historial insuficiente: {len(rows)} velas; se necesitan al menos 241")
    completed = rows[:-1]
    output_path = Path(output); output_path.parent.mkdir(parents=True, exist_ok=True)
    seen = set()
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle); writer.writerow(["date", "close"])
        for row in completed:
            day = datetime.fromtimestamp(int(row[0]), tz=timezone.utc).date().isoformat()
            if day in seen: continue
            seen.add(day); close = float(row[4])
            if close <= 0: raise RuntimeError("Kraken devolvió un cierre no positivo")
            writer.writerow([day, f"{close:.10f}"])
    if len(seen) < 241: raise RuntimeError(f"Solo quedaron {len(seen)} fechas diarias válidas")
    return {"pair": pair, "interval_minutes": 1440, "completed_candles": len(seen),
            "first_date": min(seen), "last_date": max(seen), "file": str(output_path),
            "source": "Kraken public OHLC API", "private_credentials_used": False}
def main():
    parser = argparse.ArgumentParser(description="Descarga OHLC diario público de Kraken")
    parser.add_argument("--pair", default="XBTUSD"); parser.add_argument("--output", default="data/btc_usd_daily.csv")
    args = parser.parse_args(); print(json.dumps(download_daily(args.pair, args.output), indent=2))
if __name__ == "__main__": main()
