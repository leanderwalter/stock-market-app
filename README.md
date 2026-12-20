# Market Tracker

Mobile-first stock market web app / PWA showing live USD and EUR quotes across six curated groups:

1. **Mag 7** — Apple, Microsoft, Alphabet, Amazon, NVIDIA, Meta, Tesla
2. **Neoclouds** — Nebius (`NBIS`), CoreWeave (`CRWV`), IREN (`IREN`), Cipher Mining (`CIFR`)
3. **Top 10 Semiconductors (ranked by market cap)** — dynamically sorted by live market cap (NVIDIA, Broadcom, TSMC, Micron, SK Hynix, Samsung Electronics, AMD, ASML, Intel, Texas Instruments)
4. **Indexes & Crypto** — Nasdaq 100, S&P 500, MSCI World, DAX, Bitcoin, Ethereum
5. **Other AI Stocks** — Anthropic (`ANT` / `1ANT`), Bloom Energy (`BE` / `1ZB`)
6. **Consumer Basket** — Coca-Cola, Costco, Walmart, Visa, Mastercard

## Two Currency / Exchange Tabs

- **USD ($):** US primary exchanges (NASDAQ / NYSE; LSE USD GDR for Samsung; NASDAQ ADR `SKHY` for SK Hynix).
- **EUR (€):** European EUR listings (XETRA / Frankfurt / Euronext Amsterdam; Frankfurt `HY9H` for SK Hynix with Korea Exchange `000660.KS` KRW→EUR reference; iShares UCITS ETFs `EXXT` / `SXR8` / `EUNL` for US/Global indexes + `DAX`).

## Live Data Architecture

No paid API keys or backend required:
- **Live in-browser refresh** on open, on manual refresh, and every 60 seconds while visible:
  - Equities, indexes, and interactive charts (`1D`–`1Y`): CNBC public quote & chart endpoints (CORS-enabled).
  - Crypto (`BTC`, `ETH` in USD & EUR): CoinGecko with Kraken fallback (CORS-enabled).
  - FX rates (`USD/EUR`, `KRW/EUR`): Frankfurter / ECB (CORS-enabled).
- **Offline / instant-load baseline:** `collect/quotes.py` + `build.py` embed a fresh snapshot into `docs/index.html`, refreshed periodically via GitHub Actions.

## Local Build

```bash
chmod +x run.sh
./run.sh
python3 -m http.server -d docs 8080
```

## Add to Home Screen (PWA)

Open the GitHub Pages URL on your phone → iOS Safari: Share → *Add to Home Screen*; Android Chrome: Menu → *Install app*.
