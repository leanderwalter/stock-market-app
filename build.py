"""Build the self-contained PWA dashboard (docs/index.html) + icons + manifest + sw.js."""
import datetime
import json
import math
import os
import struct
import sys
import zlib

from collect.quotes import CATALOG

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
DOCS = os.path.join(ROOT, "docs")


def _seg_dist(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    wx, wy = px - ax, py - ay
    c1 = vx * wx + vy * wy
    if c1 <= 0:
        return math.hypot(px - ax, py - ay)
    c2 = vx * vx + vy * vy
    if c2 <= c1:
        return math.hypot(px - bx, py - by)
    t = c1 / c2
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))


def make_modern_icon_png(size):
    """Render an anti-aliased modern obsidian + luminous emerald ascending market-curve PNG."""
    # Polyline representing a sleek rising market curve (normalized 0..1)
    pts = [
        (0.16, 0.72),
        (0.32, 0.56),
        (0.45, 0.63),
        (0.64, 0.38),
        (0.73, 0.43),
        (0.84, 0.25),
    ]
    segs = [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    dot_x, dot_y = pts[-1]
    stroke_r = 0.036
    dot_r = 0.056

    def sample(nx, ny):
        # Rich obsidian background with subtle top-right emerald radial glow
        gdist = math.hypot((nx - 0.82) * 1.1, (ny - 0.24) * 1.1)
        glow = max(0.0, 1.0 - gdist / 0.72) ** 2.2
        r = 12 + glow * 16
        g = 13 + glow * 54
        b = 16 + glow * 32

        # Subtle horizontal hairline baseline at y=0.78
        if abs(ny - 0.78) < 0.004 and 0.16 <= nx <= 0.84:
            r, g, b = r * 0.7 + 70 * 0.3, g * 0.7 + 74 * 0.3, b * 0.7 + 82 * 0.3

        # Soft area gradient beneath the curve
        if 0.16 <= nx <= 0.84:
            for (x0, y0), (x1, y1) in segs:
                if x0 <= nx <= x1:
                    cy = y0 + (y1 - y0) * ((nx - x0) / (x1 - x0))
                    if cy < ny <= 0.78:
                        fade = max(0.0, 1.0 - (ny - cy) / (0.78 - cy + 1e-6)) ** 1.6
                        a = 0.24 * fade
                        r = r * (1 - a) + 52 * a
                        g = g * (1 - a) + 211 * a
                        b = b * (1 - a) + 105 * a
                    break

        # Anti-aliased smooth ascending line (white -> emerald toward peak)
        md = min(_seg_dist(nx, ny, a[0], a[1], c[0], c[1]) for a, c in segs)
        if md < stroke_r + 0.012:
            cov = max(0.0, min(1.0, (stroke_r + 0.006 - md) / 0.012))
            t = max(0.0, min(1.0, (nx - 0.16) / (0.84 - 0.16)))
            lr = 245 * (1 - t) + 52 * t
            lg = 247 * (1 - t) + 211 * t
            lb = 250 * (1 - t) + 105 * t
            r = r * (1 - cov) + lr * cov
            g = g * (1 - cov) + lg * cov
            b = b * (1 - cov) + lb * cov

        # Crisp luminous peak dot
        dd = math.hypot(nx - dot_x, ny - dot_y)
        if dd < dot_r + 0.012:
            cov = max(0.0, min(1.0, (dot_r + 0.006 - dd) / 0.012))
            r = r * (1 - cov) + 52 * cov
            g = g * (1 - cov) + 211 * cov
            b = b * (1 - cov) + 105 * cov

        return r, g, b

    # 2x2 supersampling for silky smooth edges
    rows = []
    inv = 1.0 / size
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            r1, g1, b1 = sample((x + 0.25) * inv, (y + 0.25) * inv)
            r2, g2, b2 = sample((x + 0.75) * inv, (y + 0.25) * inv)
            r3, g3, b3 = sample((x + 0.25) * inv, (y + 0.75) * inv)
            r4, g4, b4 = sample((x + 0.75) * inv, (y + 0.75) * inv)
            row.extend((
                int((r1 + r2 + r3 + r4) * 0.25 + 0.5),
                int((g1 + g2 + g3 + g4) * 0.25 + 0.5),
                int((b1 + b2 + b3 + b4) * 0.25 + 0.5),
                255,
            ))
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


ICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
  <defs>
    <radialGradient id="g" cx="82%" cy="24%" r="72%">
      <stop offset="0%" stop-color="#1c452c"/>
      <stop offset="100%" stop-color="#0c0d10"/>
    </radialGradient>
    <linearGradient id="line" x1="16%" y1="72%" x2="84%" y2="25%">
      <stop offset="0%" stop-color="#f5f7fa"/>
      <stop offset="100%" stop-color="#34d369"/>
    </linearGradient>
    <linearGradient id="area" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#34d369" stop-opacity="0.28"/>
      <stop offset="100%" stop-color="#34d369" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <rect width="128" height="128" rx="28" fill="url(#g)"/>
  <line x1="20" y1="100" x2="108" y2="100" stroke="#ffffff" stroke-opacity="0.16" stroke-width="1.5"/>
  <path d="M20 92 L41 72 L58 81 L82 49 L93 55 L108 32 L108 100 L20 100 Z" fill="url(#area)"/>
  <path d="M20 92 L41 72 L58 81 L82 49 L93 55 L108 32" fill="none" stroke="url(#line)" stroke-width="7.5" stroke-linecap="round" stroke-linejoin="round"/>
  <circle cx="108" cy="32" r="7.5" fill="#34d369"/>
</svg>
"""


def write_pwa_assets():
    os.makedirs(DOCS, exist_ok=True)
    with open(os.path.join(DOCS, "icon.svg"), "w", encoding="utf-8") as f:
        f.write(ICON_SVG)
    for name, sz in [
        ("app-icon-192.png", 192),
        ("app-icon-512.png", 512),
        ("app-touch-icon.png", 180),
        ("icon-192.png", 192),
        ("icon-512.png", 512),
        ("apple-touch-icon.png", 180),
    ]:
        p = os.path.join(DOCS, name)
        if not os.path.exists(p):
            with open(p, "wb") as f:
                f.write(make_modern_icon_png(sz))

    manifest = {
        "name": "Market Tracker",
        "short_name": "Market Tracker",
        "description": "Live stock market tracker in USD and EUR: Mag 7, Neoclouds, Top 10 Semiconductors, Indexes, Crypto, AI & Consumer.",
        "start_url": "./",
        "scope": "./",
        "display": "standalone",
        "background_color": "#ffffff",
        "theme_color": "#ffffff",
        "icons": [
            {"src": "app-icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any maskable"},
            {"src": "app-icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"},
        ],
    }
    with open(os.path.join(DOCS, "manifest.webmanifest"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    sw = """// Network first so live quotes and fresh builds load immediately; cached copy when offline.
const C = 'mkt-tracker-v10';
const FILES = ['./', './index.html', './manifest.webmanifest', './icon.svg', './app-icon-192.png', './app-icon-512.png', './app-touch-icon.png'];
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
