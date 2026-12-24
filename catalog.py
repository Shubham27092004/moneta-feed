"""Build a searchable public NSE/BSE equity catalog."""
import csv
import io
import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

NSE_URL = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
BSE_URL = "https://images.dhan.co/api-data/api-scrip-master.csv"


def rows_from(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=90) as response:
        for row in csv.DictReader(io.TextIOWrapper(response, encoding="utf-8-sig")):
            yield {k.strip(): (v or "").strip() for k, v in row.items() if k}


def entry(name, symbol, exchange):
    symbol = symbol.upper().strip()
    if not name or not re.fullmatch(r"[A-Z0-9][A-Z0-9&._-]{0,60}", symbol):
        return None
    return dict(name=name, symbol=symbol, exchange=exchange,
                yahooSymbol=symbol + (".NS" if exchange == "NSE" else ".BO"))


def nse_catalog():
    result = {}
    for row in rows_from(NSE_URL):
        if row.get("SERIES") not in ("EQ", "BE", "BZ", "SM", "ST"):
            continue
        item = entry(row.get("NAME OF COMPANY", ""), row.get("SYMBOL", ""), "NSE")
        if item:
            result[item["yahooSymbol"]] = item
    # The exchange equity list omits many listed ETFs. The public scrip master
    # also includes NSE cash-market symbols, including ETFs and listed funds.
    try:
        for row in rows_from(BSE_URL):
            if (row.get("SEM_EXM_EXCH_ID"), row.get("SEM_SEGMENT"), row.get("SEM_INSTRUMENT_NAME")) != ("NSE", "E", "EQUITY"):
                continue
            if row.get("SEM_SERIES") not in ("EQ", "BE", "BZ", "SM", "ST", "MF", "IV"):
                continue
            symbol = row.get("SEM_TRADING_SYMBOL", "")
            item = entry(row.get("SEM_CUSTOM_SYMBOL") or row.get("SM_SYMBOL_NAME", ""), symbol, "NSE")
            if item:
                result.setdefault(item["yahooSymbol"], item)
    except (OSError, ValueError) as exc:
        print("NSE supplementary catalog unavailable:", type(exc).__name__)
    return result


def bse_catalog():
    result = {}
    for row in rows_from(BSE_URL):
        if (row.get("SEM_EXM_EXCH_ID"), row.get("SEM_SEGMENT"), row.get("SEM_INSTRUMENT_NAME")) != ("BSE", "E", "EQUITY"):
            continue
        code = row.get("SEM_SMST_SECURITY_ID", "")
        if not re.fullmatch(r"\d{6}", code):
            continue
        name = row.get("SM_SYMBOL_NAME") or row.get("SEM_CUSTOM_SYMBOL", "")
        if "ETF" in row.get("SEM_CUSTOM_SYMBOL", "").upper():
            name = row["SEM_CUSTOM_SYMBOL"]
        item = entry(name, code, "BSE")
        if item:
            result[item["yahooSymbol"]] = item
    return result


def publish_catalog(out, previous_url=None):
    previous = {}
    if previous_url:
        try:
            with urllib.request.urlopen(previous_url, timeout=30) as response:
                previous = json.load(response)
        except (OSError, ValueError):
            pass
    stocks = []
    for exchange, fetch in (("NSE", nse_catalog), ("BSE", bse_catalog)):
        try:
            entries = list(fetch().values())
            if len(entries) < 100:
                raise ValueError("Unexpectedly small catalog")
        except Exception as exc:
            entries = [s for s in previous.get("stocks", []) if s.get("exchange") == exchange]
            print(exchange, "catalog unavailable:", type(exc).__name__, "retained", len(entries))
            if not entries:
                raise RuntimeError(exchange + " catalog unavailable") from exc
        stocks.extend(entries)
        print(exchange, "catalog entries:", len(entries))
    data = dict(version=1, generatedAt=datetime.now(timezone.utc).isoformat(), stocks=stocks)
    (Path(out) / "catalog.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
