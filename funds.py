"""Publish AMFI's latest scheme NAV report alongside the exchange catalog."""
import json
import re
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

URL = "https://portal.amfiindia.com/spages/NAVAll.txt"


def parse_nav(text):
    funds = {}
    category = ""
    amc = ""
    for line in text.splitlines():
        parts = [p.strip() for p in line.split(";")]
        if len(parts) == 1:
            label = parts[0]
            if "Ended Schemes" in label or "Ended Scheme" in label:
                category = label
            elif label and ("Mutual Fund" in label or "Fund" in label):
                amc = label
            continue
        if len(parts) < 8 or not re.fullmatch(r"\d{5,8}", parts[0]):
            continue
        code, _, _, name, plan, option, nav, date = parts[:8]
        try:
            value = Decimal(nav)
            day = datetime.strptime(date, "%d-%b-%Y").date().isoformat()
            if not value.is_finite() or value <= 0 or not name:
                continue
        except (InvalidOperation, ValueError):
            continue
        title = " · ".join(p for p in (amc, name, plan, option) if p and p != "-")
        funds[code] = {"name": title, "symbol": code, "exchange": "AMFI", "yahooSymbol": "AMFI:" + code,
                       "nav": format(value, "f"), "date": day, "amc": amc, "category": category}
    return funds


def publish_funds(out, previous_url=None):
    out = Path(out)
    funds = {}
    try:
        request = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=60) as response:
            funds = parse_nav(response.read().decode("utf-8-sig"))
        if len(funds) < 100:
            raise ValueError("Unexpectedly small NAV report.")
    except Exception as exc:
        funds = {}
        print("AMFI NAV unavailable:", type(exc).__name__)
        if previous_url:
            try:
                with urllib.request.urlopen(previous_url, timeout=30) as response:
                    funds = json.load(response).get("funds", {})
            except (OSError, ValueError):
                pass
    data = {"version": 1, "generatedAt": datetime.now(timezone.utc).isoformat(), "funds": funds}
    (out / "funds.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    catalog_path = out / "catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    catalog["stocks"].extend({k: f[k] for k in ("name", "symbol", "exchange", "yahooSymbol")} for f in funds.values())
    catalog_path.write_text(json.dumps(catalog, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("AMFI schemes:", len(funds))
