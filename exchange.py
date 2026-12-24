"""Publish daily exchange closing prices and trading data for catalog equities."""
import csv
import io
import json
import math
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path


def number(value):
    try:
        value = float(value)
        return value if math.isfinite(value) and value > 0 else None
    except (ValueError, TypeError):
        return None


def parse_bhavcopy(content, exchange, day, allowed):
    if exchange == "NSE":
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            files = [n for n in archive.namelist() if n.lower().endswith(".csv")]
            if len(files) != 1:
                raise ValueError("Unexpected NSE archive.")
            content = archive.read(files[0])
    rows = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
    result = {}
    for row in rows:
        if row.get("TradDt") != day or row.get("Src") != exchange or row.get("FinInstrmTp") != "STK":
            continue
        # NSE ticker symbols and BSE numeric security codes match the catalog.
        base = row.get("TckrSymb", "") if exchange == "NSE" else row.get("FinInstrmId", "")
        symbol = base + (".NS" if exchange == "NSE" else ".BO")
        close = number(row.get("ClsPric"))
        if symbol not in allowed or close is None:
            continue
        result[symbol] = [close, number(row.get("OpnPric")), number(row.get("HghPric")),
                          number(row.get("LwPric")), number(row.get("TtlTradgVol")),
                          number(row.get("PrvsClsgPric"))]
    return result


def fetch_day(exchange, day, allowed):
    compact = day.strftime("%Y%m%d")
    url = (f"https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{compact}_F_0000.csv.zip"
           if exchange == "NSE" else
           f"https://www.bseindia.com/download/BhavCopy/Equity/BhavCopy_BSE_CM_0_0_0_{compact}_F_0000.CSV")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=45) as response:
        return parse_bhavcopy(response.read(), exchange, day.isoformat(), allowed)


def publish_exchange(out, previous_url=None):
    out = Path(out)
    catalog = json.loads((out / "catalog.json").read_text(encoding="utf-8"))
    allowed = {s["yahooSymbol"] for s in catalog["stocks"]}
    previous = {}
    if previous_url:
        try:
            with urllib.request.urlopen(previous_url, timeout=30) as response:
                previous = json.load(response)
        except (OSError, ValueError):
            pass
    today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    exchanges = {}
    for exchange in ("NSE", "BSE"):
        old = previous.get("exchanges", {}).get(exchange)
        latest = old
        for offset in range(10):
            day = today - timedelta(days=offset)
            # Rebuild the same session too. The catalog may have gained ETFs
            # since the previous publication, even when the market is closed.
            if old and day.isoformat() < old["date"]:
                break
            if day.weekday() >= 5:
                continue
            try:
                prices = fetch_day(exchange, day, allowed)
                if len(prices) < 100:
                    continue
                latest = {"date": day.isoformat(), "prices": prices}
                break
            except (OSError, ValueError, zipfile.BadZipFile) as exc:
                print(exchange, day, "not available:", type(exc).__name__)
        if latest:
            exchanges[exchange] = latest
            print(exchange, "closing data:", latest["date"], len(latest["prices"]))
        else:
            print(exchange, "no closing data available")
    data = {"version": 1, "generatedAt": datetime.now(timezone.utc).isoformat(), "exchanges": exchanges}
    (out / "exchange.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
