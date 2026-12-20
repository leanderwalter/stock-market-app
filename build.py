"""Build the self-contained PWA dashboard (docs/index.html) + icons + manifest + sw.js."""
import datetime
import json
import os
import struct
import sys
import zlib

from collect.quotes import CATALOG

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
DOCS = os.path.join(ROOT, "docs")


def make_png(size, draw_fn):
    """Minimal stdlib PNG encoder (RGBA) for crisp monochrome PWA icons."""
    rows = []
    for y in range(size):
        row = bytearray([0])  # filter type 0
        for x in range(size):
            r, g, b, a = draw_fn(x, y, size)
            row.extend((r, g, b, a))
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


def icon_pixel(x, y, s):
    """Clean black-on-white editorial candlestick / ascending bar mark inside a border."""
    nx, ny = x / s, y / s
    # White background with thin black frame
    if 0.08 <= nx <= 0.92 and 0.08 <= ny <= 0.92:
        if nx < 0.115 or nx > 0.885 or ny < 0.115 or ny > 0.885:
            return (0, 0, 0, 255)
    # 4 rising monochrome bars (stock market motif)
    bars = [
        (0.20, 0.31, 0.62, 0.80),
        (0.36, 0.47, 0.50, 0.80),
        (0.52, 0.63, 0.36, 0.80),
        (0.68, 0.79, 0.22, 0.80),
    ]
    for x0, x1, y0, y1 in bars:
        if x0 <= nx <= x1 and y0 <= ny <= y1:
            return (0, 0, 0, 255)
    return (255, 255, 255, 255)


def write_pwa_assets():
    os.makedirs(DOCS, exist_ok=True)
    for name, sz in [("icon-192.png", 192), ("icon-512.png", 512), ("apple-touch-icon.png", 180)]:
        p = os.path.join(DOCS, name)
        if not os.path.exists(p):
            with open(p, "wb") as f:
                f.write(make_png(sz, icon_pixel))

    manifest = {
        "name": "Market Tape",
        "short_name": "Market Tape",
        "description": "Live stock market monitor in USD and EUR: Mag 7, Neoclouds, Top 10 Semiconductors, Indexes, Crypto, AI & Consumer.",
        "start_url": "./",
        "scope": "./",
        "display": "standalone",
        "background_color": "#ffffff",
        "theme_color": "#ffffff",
        "icons": [
            {"src": "icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any maskable"},
            {"src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"},
        ],
    }
    with open(os.path.join(DOCS, "manifest.webmanifest"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    sw = """// Network first so live quotes and fresh builds load immediately; cached copy when offline.
const C = 'mkt-tape-v6';
const FILES = ['./', './index.html', './manifest.webmanifest', './icon-192.png', './icon-512.png', './apple-touch-icon.png'];
self.addEventListener('install', e => { e.waitUntil(caches.open(C).then(c => c.addAll(FILES))); self.skipWaiting(); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x !== C).map(x => caches.delete(x))))); self.clients.claim(); });
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  const u = new URL(e.request.url);
  if (u.origin !== location.origin) return;
  e.respondWith(
    fetch(e.request).then(r => { const copy = r.clone(); caches.open(C).then(c => c.put(e.request, copy)); return r; })
      .catch(() => caches.match(e.request).then(r => r || caches.match('./index.html')))
  );
});
"""
    with open(os.path.join(DOCS, "sw.js"), "w", encoding="utf-8") as f:
        f.write(sw)


def main():
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else os.path.join(DOCS, "index.html")
    snap_path = os.path.join(DATA, "snapshot.json")
    snap = json.load(open(snap_path, encoding="utf-8")) if os.path.exists(snap_path) else {"quotes": {}, "fx": {}, "krx": {}}

    payload = {
        "built_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "catalog": CATALOG,
        "snapshot": snap,
    }
    tpl = open(os.path.join(ROOT, "template.html"), encoding="utf-8").read()
    html = tpl.replace("/*__DATA__*/null", json.dumps(payload, separators=(",", ":")))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    write_pwa_assets()
    print(f"Built {out} ({len(html):,} bytes)")


if __name__ == "__main__":
    main()
