"""Collect baseline market snapshot (USD + EUR equities, indexes, crypto, FX, KRW refs).

Uses only public, keyless endpoints:
- CNBC restQuote (US, XETRA/Frankfurt/Euronext, Indexes)
- CoinGecko + Kraken fallback (BTC, ETH in USD & EUR)
- Frankfurter (ECB FX rates: USD->EUR, KRW->EUR, KRW->USD)
- Yahoo Finance v8 chart (Korea Exchange KRW reference for SK Hynix & Samsung)
"""
import concurrent.futures
import datetime
import json
import os
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

# Master catalog of all tracked instruments.
# Each item has an id, display name, group, and USD + EUR listing specs.
CATALOG = [
    # 1. Mag 7
    {"id": "AAPL", "name": "Apple", "group": "mag7",
     "usd": {"sym": "AAPL", "disp": "AAPL", "exch": "NASDAQ"},
     "eur": {"sym": "APC-DE", "disp": "APC", "exch": "XETRA"}},
    {"id": "MSFT", "name": "Microsoft", "group": "mag7",
     "usd": {"sym": "MSFT", "disp": "MSFT", "exch": "NASDAQ"},
     "eur": {"sym": "MSF-DE", "disp": "MSF", "exch": "XETRA"}},
    {"id": "GOOGL", "name": "Alphabet", "group": "mag7",
     "usd": {"sym": "GOOGL", "disp": "GOOGL", "exch": "NASDAQ"},
     "eur": {"sym": "ABEA-DE", "disp": "ABEA", "exch": "XETRA"}},
    {"id": "AMZN", "name": "Amazon", "group": "mag7",
     "usd": {"sym": "AMZN", "disp": "AMZN", "exch": "NASDAQ"},
     "eur": {"sym": "AMZ-DE", "disp": "AMZ", "exch": "XETRA"}},
    {"id": "NVDA", "name": "NVIDIA", "group": "mag7",
     "usd": {"sym": "NVDA", "disp": "NVDA", "exch": "NASDAQ"},
     "eur": {"sym": "NVD-DE", "disp": "NVD", "exch": "XETRA"}},
    {"id": "META", "name": "Meta Platforms", "group": "mag7",
     "usd": {"sym": "META", "disp": "META", "exch": "NASDAQ"},
     "eur": {"sym": "FB2A-DE", "disp": "FB2A", "exch": "XETRA"}},
    {"id": "TSLA", "name": "Tesla", "group": "mag7",
     "usd": {"sym": "TSLA", "disp": "TSLA", "exch": "NASDAQ"},
     "eur": {"sym": "TL0-DE", "disp": "TL0", "exch": "XETRA"}},

    # 2. Neoclouds
    {"id": "NBIS", "name": "Nebius Group", "group": "neoclouds",
     "usd": {"sym": "NBIS", "disp": "NBIS", "exch": "NASDAQ"},
     "eur": {"sym": "YDX-DE", "disp": "YDX", "exch": "XETRA"}},
    {"id": "CRWV", "name": "CoreWeave", "group": "neoclouds",
     "usd": {"sym": "CRWV", "disp": "CRWV", "exch": "NASDAQ"},
     "eur": {"sym": "I1V-DE", "disp": "I1V", "exch": "XETRA"}},
    {"id": "IREN", "name": "IREN", "group": "neoclouds",
     "usd": {"sym": "IREN", "disp": "IREN", "exch": "NASDAQ"},
     "eur": {"sym": "F8P-FF", "disp": "F8P", "exch": "Frankfurt"}},
    {"id": "CIFR", "name": "Cipher Mining", "group": "neoclouds",
     "usd": {"sym": "CIFR", "disp": "CIFR", "exch": "NASDAQ"},
     "eur": {"sym": "3A9-DE", "disp": "3A9", "exch": "XETRA"}},

    # 3. Top 10 Semiconductor Stocks (ranked dynamically by market cap)
    {"id": "SEMI_NVDA", "name": "NVIDIA", "group": "semis",
     "usd": {"sym": "NVDA", "disp": "NVDA", "exch": "NASDAQ"},
     "eur": {"sym": "NVD-DE", "disp": "NVD", "exch": "XETRA"}},
    {"id": "AVGO", "name": "Broadcom", "group": "semis",
     "usd": {"sym": "AVGO", "disp": "AVGO", "exch": "NASDAQ"},
     "eur": {"sym": "1YD-DE", "disp": "1YD", "exch": "XETRA"}},
    {"id": "TSM", "name": "TSMC", "group": "semis",
     "usd": {"sym": "TSM", "disp": "TSM", "exch": "NYSE ADR"},
     "eur": {"sym": "TSFA-FF", "disp": "TSFA", "exch": "Frankfurt"}},
    {"id": "MU", "name": "Micron Technology", "group": "semis",
     "usd": {"sym": "MU", "disp": "MU", "exch": "NASDAQ"},
     "eur": {"sym": "MTE-DE", "disp": "MTE", "exch": "XETRA"}},
    {"id": "SKHY", "name": "SK Hynix", "group": "semis",
     "usd": {"sym": "SKHY", "disp": "SKHY", "exch": "NASDAQ ADR"},
     "eur": {"sym": "HY9H-FF", "disp": "HY9H", "exch": "Frankfurt (KRX ref)", "krx": "000660.KS"}},
    {"id": "SMSN", "name": "Samsung Electronics", "group": "semis",
     "usd": {"sym": "SMSN-GB", "disp": "SMSN", "exch": "LSE USD GDR", "mcap_mult": 265760000},
     "eur": {"sym": "SSU-FF", "disp": "SSU", "exch": "Frankfurt", "krx": "005930.KS"}},
    {"id": "AMD", "name": "AMD", "group": "semis",
     "usd": {"sym": "AMD", "disp": "AMD", "exch": "NASDAQ"},
     "eur": {"sym": "AMD-DE", "disp": "AMD", "exch": "XETRA"}},
    {"id": "ASML", "name": "ASML Holding", "group": "semis",
     "usd": {"sym": "ASML", "disp": "ASML", "exch": "NASDAQ"},
     "eur": {"sym": "ASML-NL", "disp": "ASML", "exch": "Euronext AMS"}},
    {"id": "INTC", "name": "Intel", "group": "semis",
     "usd": {"sym": "INTC", "disp": "INTC", "exch": "NASDAQ"},
     "eur": {"sym": "INL-DE", "disp": "INL", "exch": "XETRA"}},
    {"id": "TXN", "name": "Texas Instruments", "group": "semis",
     "usd": {"sym": "TXN", "disp": "TXN", "exch": "NASDAQ"},
     "eur": {"sym": "TII-DE", "disp": "TII", "exch": "XETRA"}},

    # 4. Indexes + Crypto
    {"id": "NDX", "name": "Nasdaq 100", "group": "indexes", "kind": "index",
     "usd": {"sym": ".NDX", "disp": "NDX", "exch": "Index", "unit": "pts"},
     "eur": {"sym": "EXXT-DE", "disp": "EXXT", "exch": "XETRA · iShares ETF"}},
    {"id": "SPX", "name": "S&P 500", "group": "indexes", "kind": "index",
     "usd": {"sym": ".SPX", "disp": "SPX", "exch": "Index", "unit": "pts"},
     "eur": {"sym": "SXR8-DE", "disp": "SXR8", "exch": "XETRA · iShares ETF"}},
    {"id": "MSCIW", "name": "MSCI World", "group": "indexes", "kind": "index",
     "usd": {"sym": ".MSCIWO", "disp": "MSCIW", "exch": "Index", "unit": "pts"},
     "eur": {"sym": "EUNL-DE", "disp": "EUNL", "exch": "XETRA · iShares ETF"}},
    {"id": "DAX", "name": "DAX", "group": "indexes", "kind": "index",
     "usd": {"sym": ".GDAXI", "disp": "DAX", "exch": "XETRA Index", "unit": "pts"},
     "eur": {"sym": ".GDAXI", "disp": "DAX", "exch": "XETRA Index", "unit": "pts"}},
    {"id": "BTC", "name": "Bitcoin", "group": "indexes", "kind": "crypto", "cg": "bitcoin",
     "usd": {"sym": "BTC-USD", "disp": "BTC", "exch": "Crypto · USD"},
     "eur": {"sym": "BTC-EUR", "disp": "BTC", "exch": "Crypto · EUR"}},
    {"id": "ETH", "name": "Ethereum", "group": "indexes", "kind": "crypto", "cg": "ethereum",
     "usd": {"sym": "ETH-USD", "disp": "ETH", "exch": "Crypto · USD"},
     "eur": {"sym": "ETH-EUR", "disp": "ETH", "exch": "Crypto · EUR"}},

    # 5. Other AI Stocks
    {"id": "ANT", "name": "Anthropic", "group": "other_ai",
     "usd": {"sym": "ANT", "disp": "ANT", "exch": "NASDAQ"},
     "eur": {"sym": "1ANT-DE", "disp": "1ANT", "exch": "XETRA"}},
    {"id": "BE", "name": "Bloom Energy", "group": "other_ai",
     "usd": {"sym": "BE", "disp": "BE", "exch": "NYSE"},
     "eur": {"sym": "1ZB-DE", "disp": "1ZB", "exch": "XETRA"}},

    # 6. Consumer Basket
    {"id": "KO", "name": "Coca-Cola", "group": "consumer",
     "usd": {"sym": "KO", "disp": "KO", "exch": "NYSE"},
     "eur": {"sym": "CCC3-DE", "disp": "CCC3", "exch": "XETRA"}},
    {"id": "COST", "name": "Costco", "group": "consumer",
     "usd": {"sym": "COST", "disp": "COST", "exch": "NASDAQ"},
     "eur": {"sym": "CTO-DE", "disp": "CTO", "exch": "XETRA"}},
    {"id": "WMT", "name": "Walmart", "group": "consumer",
     "usd": {"sym": "WMT", "disp": "WMT", "exch": "NASDAQ"},
     "eur": {"sym": "WMT-DE", "disp": "WMT", "exch": "XETRA"}},
    {"id": "V", "name": "Visa", "group": "consumer",
     "usd": {"sym": "V", "disp": "V", "exch": "NYSE"},
     "eur": {"sym": "3V64-DE", "disp": "3V64", "exch": "XETRA"}},
    {"id": "MA", "name": "Mastercard", "group": "consumer",
     "usd": {"sym": "MA", "disp": "MA", "exch": "NYSE"},
     "eur": {"sym": "M4I-DE", "disp": "M4I", "exch": "XETRA"}},
]


def get_json(url, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def parse_num(v):
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).replace(",", "").replace("%", "").replace("+", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def parse_mcap(s):
    if not s:
        return None
    s = str(s).replace(",", "").strip().upper()
    mult = 1.0
    if s.endswith("T"):
        mult = 1e12; s = s[:-1]
    elif s.endswith("B"):
        mult = 1e9; s = s[:-1]
    elif s.endswith("M"):
        mult = 1e6; s = s[:-1]
    try:
        return float(s) * mult
    except ValueError:
        return None


def fetch_cnbc(symbols):
    out = {}
    uniq = list(dict.fromkeys(symbols))
    for i in range(0, len(uniq), 30):
        batch = uniq[i:i + 30]
        url = "https://quote.cnbc.com/quote-html-webservice/restQuote/symbolType/symbol?" + urllib.parse.urlencode({
            "symbols": "|".join(batch), "requestMethod": "itv", "noform": "1",
            "partnerId": "2", "fund": "1", "exthrs": "1", "output": "json", "events": "1"
        })
        data = get_json(url)
        quotes = data.get("FormattedQuoteResult", {}).get("FormattedQuote", [])
        if isinstance(quotes, dict):
            quotes = [quotes]
        for q in quotes:
            sym = q.get("symbol")
            if not sym or q.get("last") is None:
                continue
            ext = q.get("ExtendedMktQuote") or {}
            out[sym] = {
                "price": parse_num(q.get("last")),
                "chg": parse_num(q.get("change")),
                "chg_pct": parse_num(q.get("change_pct")),
                "prev": parse_num(q.get("previous_day_closing")),
                "mcap": parse_mcap(q.get("mktcapView")),
                "vol": parse_num(q.get("volume")),
                "hi52": parse_num(q.get("yrhiprice")),
                "lo52": parse_num(q.get("yrloprice")),
                "status": q.get("curmktstatus"),
                "time": q.get("last_time"),
                "src": q.get("source"),
                "ext_price": parse_num(ext.get("last")),
                "ext_chg": parse_num(ext.get("change")),
                "ext_pct": parse_num(ext.get("change_pct")),
                "ext_type": ext.get("type"),
                "ext_time": ext.get("last_timedate") or ext.get("last_time"),
                "ext_vol": parse_num(ext.get("volume")),
                "ext_src": ext.get("source"),
                "ccy": q.get("currencyCode"),
                "exch": q.get("exchange"),
            }
    return out


def fetch_crypto():
    out = {}
    try:
        d = get_json("https://api.coingecko.com/api/v3/simple/price?ids=bitcoin,ethereum&vs_currencies=usd,eur&include_24hr_change=true&include_market_cap=true")
        for cg_id, prefix in [("bitcoin", "BTC"), ("ethereum", "ETH")]:
            row = d.get(cg_id, {})
            for ccy in ("usd", "eur"):
                p = row.get(ccy)
                if p is not None:
                    out[f"{prefix}-{ccy.upper()}"] = {
                        "price": float(p),
                        "chg_pct": row.get(f"{ccy}_24h_change"),
                        "mcap": row.get(f"{ccy}_market_cap"),
                        "ccy": ccy.upper(),
                        "status": "24/7",
                    }
        return out
    except Exception as e:
        print("CoinGecko failed, trying Kraken:", e)
    d = get_json("https://api.kraken.com/0/public/Ticker?pair=XXBTZUSD,XXBTZEUR,XETHZUSD,XETHZEUR")
    mapping = {"XXBTZUSD": "BTC-USD", "XXBTZEUR": "BTC-EUR", "XETHZUSD": "ETH-USD", "XETHZEUR": "ETH-EUR"}
    for k, sym in mapping.items():
        v = d.get("result", {}).get(k)
        if not v:
            continue
        last = float(v["c"][0])
        openp = float(v["o"])
        out[sym] = {
            "price": last,
            "chg_pct": (last - openp) / openp * 100 if openp else None,
            "mcap": None,
            "ccy": sym.split("-")[1],
            "status": "24/7",
        }
    return out


def fetch_fx():
    try:
        d = get_json("https://api.frankfurter.dev/v1/latest?base=USD&symbols=EUR,KRW")
        rates = d.get("rates", {})
        usd_eur = rates.get("EUR")
        usd_krw = rates.get("KRW")
        return {
            "date": d.get("date"),
            "USD_EUR": usd_eur,
            "EUR_USD": round(1 / usd_eur, 5) if usd_eur else None,
            "KRW_EUR": (usd_eur / usd_krw) if (usd_eur and usd_krw) else None,
            "KRW_USD": (1 / usd_krw) if usd_krw else None,
        }
    except Exception as e:
        print("FX fetch failed:", e)
        return {"USD_EUR": 0.934, "EUR_USD": 1.07, "KRW_EUR": 0.000694, "KRW_USD": 0.000743}


def fetch_krx_refs(prev_krx=None):
    out = dict(prev_krx or {})
    for sym in ("000660.KS", "005930.KS"):
        for host in ("query2.finance.yahoo.com", "query1.finance.yahoo.com"):
            try:
                url = f"https://{host}/v8/finance/chart/{urllib.parse.quote(sym)}?interval=1d&range=5d"
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=10) as r:
                    meta = json.loads(r.read().decode("utf-8"))["chart"]["result"][0]["meta"]
                p = meta.get("regularMarketPrice")
                prev = meta.get("chartPreviousClose")
                if p:
                    out[sym] = {
                        "price_krw": p,
                        "prev_krw": prev,
                        "chg_pct": ((p - prev) / prev * 100) if (p and prev) else None,
                        "ccy": "KRW",
                        "exch": "KRX",
                    }
                    break
            except Exception as e:
                print(f"KRX ref {sym} ({host}) failed:", e)
    return out


def fetch_period_bases_one(sym, is_crypto=False):
    """Return (ytd_base, wtd_base) from daily bars.
    - ytd_base: last daily close <= Jan 1 UTC of current year (None if IPO'd >14d after Jan 1).
    - wtd_base: last daily close < Monday 00:00 UTC of current ISO week (previous week's close).
    """
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    jan1_ms = int(datetime.datetime(now_utc.year, 1, 1, tzinfo=datetime.timezone.utc).timestamp() * 1000)
    mon_dt = datetime.datetime(now_utc.year, now_utc.month, now_utc.day, tzinfo=datetime.timezone.utc) - datetime.timedelta(days=now_utc.weekday())
    mon_ms = int(mon_dt.timestamp() * 1000)
    max_gap_ms = 14 * 86400 * 1000
    try:
        if is_crypto:
            pair_map = {"BTC-USD": "XXBTZUSD", "BTC-EUR": "XXBTZEUR", "ETH-USD": "XETHZUSD", "ETH-EUR": "XETHZEUR"}
            pair = pair_map.get(sym)
            if not pair:
                return None, None
            d = get_json(f"https://api.kraken.com/0/public/OHLC?pair={pair}&interval=1440", timeout=10)
            rows = d.get("result", {}).get(pair, [])
            pts = sorted((int(r[0]) * 1000, float(r[4])) for r in rows if r[4] is not None)
        else:
            url = f"https://ts-api.cnbc.com/harmony/app/charts/1Y.json?symbol={urllib.parse.quote(sym)}"
            d = get_json(url, timeout=10)
            bars = d.get("barData", {}).get("priceBars", [])
            pts = sorted(
                (int(b["tradeTimeinMills"]), float(b["close"]))
                for b in bars
                if b.get("tradeTimeinMills") and b.get("close") is not None
            )
        if len(pts) < 2:
            return None, None

        ytd_base = None
        if pts[0][0] <= jan1_ms + max_gap_ms:
            ytd_base = pts[0][1]
            for ts, val in pts:
                if ts <= jan1_ms:
                    ytd_base = val
                else:
                    break

        wtd_base = None
        for ts, val in pts:
            if ts < mon_ms:
                wtd_base = val
            else:
                break

        return ytd_base, wtd_base
    except Exception:
        return None, None


def fetch_period_bases(prev_ytd=None, prev_wtd=None):
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    yr = str(now_utc.year)
    iso = now_utc.isocalendar()
    wk = f"{iso.year}-W{iso.week:02d}"

    ytd = dict(prev_ytd or {})
    if ytd.get("_year") != yr:
        ytd = {"_year": yr}
    wtd = dict(prev_wtd or {})
    if wtd.get("_week") != wk:
        wtd = {"_week": wk}

    jobs = []
    seen = set()
    for it in CATALOG:
        is_c = it.get("kind") == "crypto"
        for tab in ("usd", "eur"):
            sym = it[tab]["sym"]
            if sym not in seen:
                seen.add(sym)
                if (sym not in ytd or ytd[sym] is None) or (sym not in wtd or wtd[sym] is None):
                    jobs.append((sym, is_c))
    if not jobs:
        return ytd, wtd

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        futs = {ex.submit(fetch_period_bases_one, sym, is_c): sym for sym, is_c in jobs}
        for f in concurrent.futures.as_completed(futs):
            sym = futs[f]
            yv, wv = f.result()
            if yv is not None:
                ytd[sym] = yv
            if wv is not None:
                wtd[sym] = wv
    return ytd, wtd


def _ms_to_date(ms):
    return datetime.datetime.fromtimestamp(ms / 1000, tz=datetime.timezone.utc).strftime("%Y-%m-%d")


def fetch_ath_one(sym, is_crypto=False):
    """Return {'price': float, 'date': 'YYYY-MM-DD'} for true All-Time High using bar highs."""
    best_p, best_ms = None, None
    try:
        if is_crypto:
            pair_map = {"BTC-USD": "XXBTZUSD", "BTC-EUR": "XXBTZEUR", "ETH-USD": "XETHZUSD", "ETH-EUR": "XETHZEUR"}
            pair = pair_map.get(sym)
            if not pair:
                return None
            for iv in (10080, 1440):
                d = get_json(f"https://api.kraken.com/0/public/OHLC?pair={pair}&interval={iv}", timeout=10)
                for r in d.get("result", {}).get(pair, []):
                    hi = float(r[2])
                    ts = int(r[0]) * 1000
                    if best_p is None or hi > best_p:
                        best_p, best_ms = hi, ts
        else:
            for rng in ("1Y", "5Y", "ALL"):
                try:
                    url = f"https://ts-api.cnbc.com/harmony/app/charts/{rng}.json?symbol={urllib.parse.quote(sym)}"
                    d = get_json(url, timeout=10)
                    for b in d.get("barData", {}).get("priceBars", []):
                        hi = parse_num(b.get("high")) or parse_num(b.get("close"))
                        ts = b.get("tradeTimeinMills")
                        if hi is not None and ts:
                            if best_p is None or hi > best_p:
                                best_p, best_ms = hi, int(ts)
                except Exception:
                    continue
        if best_p is not None and best_ms is not None:
            return {"price": round(best_p, 4), "date": _ms_to_date(best_ms)}
        return None
    except Exception:
        return None


def fetch_all_aths(quotes, prev_ath=None):
    out = dict(prev_ath or {})
    jobs = []
    seen = set()
    for it in CATALOG:
        is_c = it.get("kind") == "crypto"
        for tab in ("usd", "eur"):
            sym = it[tab]["sym"]
            if sym not in seen:
                seen.add(sym)
                if sym not in out or not out[sym] or not out[sym].get("price"):
                    jobs.append((sym, is_c))

    if jobs:
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
            futs = {ex.submit(fetch_ath_one, sym, is_c): sym for sym, is_c in jobs}
            for f in concurrent.futures.as_completed(futs):
                sym = futs[f]
                val = f.result()
                if val is not None:
                    out[sym] = val

    # Ensure current price and 52W high never exceed stored ATH
    today_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    for sym, q in quotes.items():
        cur_best = (out.get(sym) or {}).get("price") or 0
        cand_p = q.get("price")
        cand_hi52 = q.get("hi52")
        if cand_hi52 and cand_hi52 > cur_best:
            out[sym] = {"price": round(cand_hi52, 4), "date": (out.get(sym) or {}).get("date") or today_str}
            cur_best = cand_hi52
        if cand_p and cand_p > cur_best:
            out[sym] = {"price": round(cand_p, 4), "date": today_str}
    return out


def main():
    os.makedirs(DATA, exist_ok=True)
    path = os.path.join(DATA, "snapshot.json")
    prev_snap = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}

    cnbc_syms = []
    for item in CATALOG:
        if item.get("kind") == "crypto":
            continue
        cnbc_syms.append(item["usd"]["sym"])
        cnbc_syms.append(item["eur"]["sym"])

    quotes = fetch_cnbc(cnbc_syms)
    quotes.update(fetch_crypto())
    fx = fetch_fx()
    krx = fetch_krx_refs(prev_snap.get("krx"))
    ytd_base, wtd_base = fetch_period_bases(prev_snap.get("ytd_base"), prev_snap.get("wtd_base"))
    ath = fetch_all_aths(quotes, prev_snap.get("ath"))

    # Compute Samsung Electronics market cap from LSE USD GDR if missing
    if "SMSN-GB" in quotes and not quotes["SMSN-GB"].get("mcap") and quotes["SMSN-GB"].get("price"):
        quotes["SMSN-GB"]["mcap"] = quotes["SMSN-GB"]["price"] * 265760000

    snap = {
        "fetched_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "fx": fx,
        "krx": krx,
        "ytd_base": ytd_base,
        "wtd_base": wtd_base,
        "ath": ath,
        "quotes": quotes,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(snap, f, indent=2)
    print(f"Saved {path}: {len(quotes)} quotes, {len(krx)} KRX refs, {len(ytd_base)-1} YTD, {len(wtd_base)-1} WTD, {len(ath)} ATHs")


if __name__ == "__main__":
    main()
