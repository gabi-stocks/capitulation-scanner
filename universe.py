"""S&P 500 + Nasdaq-100 stock lists.

Wikipedia first. Every good list is saved to universe.json, and that saved copy
is used when Wikipedia changes its page or can't be read. A partial list is
never scanned silently: if an index has no usable list, the run fails.
"""
import datetime
import json
import os
import re
from io import StringIO

import pandas as pd
import requests

CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "universe.json")
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
# key, name, pages to try in order, min and max plausible number of stocks
# (Wikipedia moved the Nasdaq-100 table to its own page in December 2026)
SOURCES = [
    ("sp500", "S&P 500", ["https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"], 480, 520),
    ("nasdaq100", "Nasdaq-100", ["https://en.wikipedia.org/wiki/List_of_NASDAQ-100_companies",
                                 "https://en.wikipedia.org/wiki/Nasdaq-100"], 95, 110),
]
SYMBOL = re.compile(r"[A-Z]{1,5}([.-][A-Z])?")


def extract(html, lo, hi):
    """Finds the table whose ticker/symbol column has a plausible number of stocks."""
    seen = []
    for table in pd.read_html(StringIO(html)):
        for i, col in enumerate(table.columns):
            label = " ".join(map(str, col)) if isinstance(col, tuple) else str(col)
            if not re.search(r"ticker|symbol", label, re.I):
                continue
            values = [str(v).strip().upper() for v in table.iloc[:, i].dropna()]
            good = sorted({v.replace(".", "-") for v in values if SYMBOL.fullmatch(v)})
            seen.append(f"{label}: {len(good)}")
            if lo <= len(good) <= hi and len(good) >= 0.95 * len(set(values)):
                return good
    raise ValueError(f"no table with {lo}-{hi} tickers (candidates: {seen or 'none'})")


def fetch(urls, lo, hi):
    errors = []
    for url in urls:
        try:
            resp = requests.get(url, headers=HEADERS, timeout=30)
            resp.raise_for_status()
            return extract(resp.text, lo, hi)
        except Exception as e:
            errors.append(f"{url}: {type(e).__name__}: {e}")
    raise ValueError("; ".join(errors))


def get_universe():
    try:
        with open(CACHE, encoding="utf-8") as f:
            cache = json.load(f)
    except (OSError, ValueError):
        cache = {}
    tickers, notes, changed = set(), [], False
    for key, name, urls, lo, hi in SOURCES:
        saved = cache.get(key, {})
        try:
            found = fetch(urls, lo, hi)
            print(f"{name}: {len(found)} tickers from Wikipedia")
            if found != saved.get("tickers"):
                cache[key] = {"updated": str(datetime.date.today()), "tickers": found}
                changed = True
        except Exception as e:
            print(f"WARNING: {name} not read from Wikipedia ({e})")
            found = saved.get("tickers", [])
            if len(found) < lo:
                raise RuntimeError(f"no saved {name} list either - aborting so the failure is visible")
            print(f"{name}: {len(found)} tickers from the copy saved on {saved['updated']}")
            notes.append((name, saved["updated"]))
        tickers.update(found)
    if changed:
        with open(CACHE, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=1)
    return sorted(tickers), notes
