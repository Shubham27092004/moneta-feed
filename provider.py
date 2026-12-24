"""Yahoo market data adapter. Only ticker symbols and search terms leave the device."""
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
import math
import re

SYMBOL = re.compile(r"^[A-Z0-9][A-Z0-9&._-]{0,60}\.(NS|BO)$")


def valid_symbol(symbol):
    return isinstance(symbol, str) and bool(SYMBOL.fullmatch(symbol))


def exchange_for(symbol):
    return "NSE" if symbol.endswith(".NS") else "BSE"


def rounded_price(value):
    number = Decimal(str(value))
    if not number.is_finite() or number <= 0:
        raise ValueError("No valid price available.")
    return format(number.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


def search(query):
    import yfinance as yf
    quotes = yf.Search(query, max_results=20, news_count=0, lists_count=0, timeout=12).quotes
    result = []
    for quote in quotes:
        symbol = str(quote.get("symbol", "")).upper()
        if not valid_symbol(symbol) or quote.get("quoteType") != "EQUITY":
            continue
        name = quote.get("longname") or quote.get("shortname") or symbol.split(".")[0]
        result.append({"name": name, "symbol": symbol.rsplit(".", 1)[0],
                       "yahooSymbol": symbol, "exchange": exchange_for(symbol)})
    return result


def quote(symbol):
    import yfinance as yf
    ticker = yf.Ticker(symbol)
    history = ticker.history(period="5d", interval="1d", auto_adjust=False, actions=False, timeout=15)
    closes = history["Close"].dropna() if not history.empty and "Close" in history else []
    if len(closes) == 0:
        raise ValueError("Yahoo returned no closing price.")
    currency = ticker.history_metadata.get("currency")
    if currency != "INR":
        raise ValueError("The quote is not denominated in INR.")
    return {"symbol": symbol, "price": rounded_price(closes.iloc[-1]),
            "date": closes.index[-1].date().isoformat(), "currency": currency,
            "updatedAt": datetime.now(timezone.utc).isoformat()}


def details(symbol):
    import yfinance as yf
    ticker = yf.Ticker(symbol)
    info = ticker.info or {}
    history = ticker.history(period="1mo", interval="1d", auto_adjust=False, actions=True, timeout=15)
    if info.get("currency") not in (None, "INR"):
        raise ValueError("The quote is not denominated in INR.")

    def number(value):
        try:
            value = float(value)
            return value if math.isfinite(value) else None
        except (TypeError, ValueError):
            return None

    rows = []
    for index, row in history.iterrows():
        rows.append({"date": index.date().isoformat(), "open": number(row.get("Open")),
                     "high": number(row.get("High")), "low": number(row.get("Low")),
                     "close": number(row.get("Close")), "volume": number(row.get("Volume")),
                     "dividends": number(row.get("Dividends")), "split": number(row.get("Stock Splits"))})
    metrics = {"sector": info.get("sector"), "industry": info.get("industry"),
               "marketCap": number(info.get("marketCap")), "trailingPE": number(info.get("trailingPE")),
               "fiftyTwoWeekHigh": number(info.get("fiftyTwoWeekHigh")),
               "fiftyTwoWeekLow": number(info.get("fiftyTwoWeekLow")),
               "previousClose": number(info.get("previousClose"))}
    if not rows and not any(v is not None for v in metrics.values()):
        raise ValueError("Yahoo returned no company data.")
    return {"symbol": symbol, "metrics": metrics, "history": rows,
            "updatedAt": datetime.now(timezone.utc).isoformat()}
