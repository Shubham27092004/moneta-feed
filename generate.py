"""Publish daily public stock quotes for Moneta. Run from this directory."""
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import time
import urllib.request

from provider import quote, details, valid_symbol
from catalog import publish_catalog
from exchange import publish_exchange
from funds import publish_funds


def previous_quotes(url):
    if not url:
        return {}
    try:
        with urllib.request.urlopen(url, timeout=20) as response:
            data = json.load(response)
        if data.get("version") != 1:
            return {}
        return {row["yahooSymbol"]: row["quote"] for row in data.get("stocks", [])
                if row.get("quote") and row["quote"].get("symbol") == row.get("yahooSymbol")}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def main():
    symbols = json.loads(Path("symbols.json").read_text(encoding="utf-8"))
    if not isinstance(symbols, list) or not symbols:
        raise ValueError("symbols.json must contain at least one stock.")
    previous = previous_quotes(os.environ.get("PREVIOUS_FEED_URL"))
    stocks = []
    seen = set()
    for item in symbols:
        name = item["name"].strip()
        symbol = item["symbol"].strip().upper()
        exchange = item["exchange"].strip().upper()
        if exchange not in ("NSE", "BSE") or not name:
            raise ValueError("Each stock needs a name and NSE or BSE exchange.")
        yahoo = symbol + (".NS" if exchange == "NSE" else ".BO")
        if not valid_symbol(yahoo) or yahoo in seen:
            raise ValueError("Invalid or duplicate symbol: " + yahoo)
        seen.add(yahoo)
        row = dict(name=name, symbol=symbol, exchange=exchange, yahooSymbol=yahoo)
        try:
            row["quote"] = quote(yahoo)
            row["error"] = None
        except Exception as exc:
            row["quote"] = previous.get(yahoo)
            row["error"] = "Yahoo update unavailable; previous quote retained if available."
            print(yahoo, "update failed:", type(exc).__name__)
        try:
            row["details"] = details(yahoo)
        except Exception as exc:
            row["details"] = None
            print(yahoo, "details unavailable:", type(exc).__name__)
        stocks.append(row)
        time.sleep(0.5)
    feed = dict(version=1, generatedAt=datetime.now(timezone.utc).isoformat(), stocks=stocks)
    out = Path("site")
    out.mkdir(exist_ok=True)
    previous_url = os.environ.get("PREVIOUS_FEED_URL")
    catalog_url = previous_url.rsplit("/", 1)[0] + "/catalog.json" if previous_url else None
    publish_catalog(out, catalog_url)
    exchange_url = previous_url.rsplit("/", 1)[0] + "/exchange.json" if previous_url else None
    publish_exchange(out, exchange_url)
    funds_url = previous_url.rsplit("/", 1)[0] + "/funds.json" if previous_url else None
    publish_funds(out, funds_url)
    for filename, data in [
        ("feed.json", feed),
        ("stocks.json", [{k: r[k] for k in ("name", "symbol", "exchange", "yahooSymbol")} for r in stocks]),
        ("prices.json", {r["yahooSymbol"]: r["quote"] for r in stocks if r["quote"]}),
    ]:
        (out / filename).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "index.html").write_text('<!doctype html><meta charset="utf-8"><title>Moneta feed</title><h1>Moneta market feed</h1><a href="feed.json">feed.json</a>', encoding="utf-8")
    print("Published", sum(bool(r["quote"]) for r in stocks), "quotes for", len(stocks), "symbols.")


if __name__ == "__main__":
    main()
