"""Builds the distributable (minified) pages from the readable sources in src/.

Requires: pip install rjsmin rcssmin
Usage:    python build.py
"""
import base64
import hashlib
import json
import re
import shutil
from pathlib import Path

import rcssmin
import rjsmin

ROOT = Path(__file__).parent
BG = ROOT / "Clean dark mini.png"
ICON = ROOT / "icon.png"
ICON_SMALL = ROOT / "icon-128.png"

NOTICE = (
    "<!-- Simple Chainage (c) 2026 Bartosz Miskiewicz. Freeware for personal and "
    "commercial use. Unauthorised modification or redistribution of altered copies "
    "is not permitted. -->"
)

# (source, output, embed background, embed icon)
TARGETS = [
    ("src/desktop.html", "S Distance.html", False, False),
    ("src/desktop.html", "S_Distance.html", True, True),
    ("src/mobile.html", "S_Dist_M.html", True, True),
]


def data_uri(path):
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def minify(html):
    html = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    html = re.sub(r"(<style[^>]*>)(.*?)(</style>)",
                  lambda m: m.group(1) + rcssmin.cssmin(m.group(2)) + m.group(3), html, flags=re.S)
    html = re.sub(r"(<script[^>]*>)(.*?)(</script>)",
                  lambda m: m.group(1) + rjsmin.jsmin(m.group(2)) + m.group(3), html, flags=re.S)
    html = re.sub(r">\s+<", "><", html)
    html = re.sub(r"[ \t]*\n[ \t]*", "", html)
    return html.strip()


PWA_FILES = ["./", "index.html", "manifest.webmanifest", "icon-192.png", "icon-512.png"]
MANIFEST = {
    "name": "Simple Chainage",
    "short_name": "Chainage",
    "description": "Miles, yards, chains and metres converter",
    "start_url": "./",
    "scope": "./",
    "display": "standalone",
    "orientation": "portrait",
    "background_color": "#020a1f",
    "theme_color": "#020a1f",
    "icons": [
        {"src": "icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
        {"src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
    ],
}
SW = """const CACHE = "simple-chainage-%s";
const FILES = %s;
self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET") return;
  e.respondWith(caches.match(e.request, { ignoreSearch: true }).then(hit => hit || fetch(e.request)));
});
"""


def build_pwa():
    """Hosted app for GitHub Pages (docs/): readable page, manifest, offline service worker."""
    out = ROOT / "docs"
    out.mkdir(exist_ok=True)
    html = (ROOT / "src/mobile.html").read_text(encoding="utf-8-sig")
    html = html.replace('<link rel="icon" type="image/png" href="icon.png">',
                        '<link rel="manifest" href="manifest.webmanifest">\n'
                        '<link rel="icon" type="image/png" href="icon-192.png">')
    html = html.replace('<link rel="apple-touch-icon" href="icon.png">',
                        '<link rel="apple-touch-icon" href="icon-192.png">')
    html = html.replace("</body>", '<script>if("serviceWorker"in navigator)addEventListener("load",()=>'
                        'navigator.serviceWorker.register("sw.js"));</script>\n</body>')
    html = re.sub(r"^(<!DOCTYPE html>)", r"\1\n" + NOTICE, html, count=1, flags=re.I)
    (out / "index.html").write_text(html, encoding="utf-8")
    (out / "manifest.webmanifest").write_text(json.dumps(MANIFEST, indent=2), encoding="utf-8")
    for name in ("icon-192.png", "icon-512.png"):
        shutil.copyfile(ROOT / name, out / name)
    h = hashlib.sha256()
    for name in PWA_FILES[1:]:
        h.update((out / name).read_bytes())
    (out / "sw.js").write_text(SW % (h.hexdigest()[:12], json.dumps(PWA_FILES)), encoding="utf-8")
    print("docs/: PWA built")


def build():
    build_pwa()
    bg = data_uri(BG)
    icon = data_uri(ICON_SMALL)
    sums = []
    for src, out, embed_bg, embed_icon in TARGETS:
        html = (ROOT / src).read_text(encoding="utf-8")
        if embed_bg:
            html = html.replace('url("Clean dark mini.png")', f'url("{bg}")')
        if embed_icon:
            html = html.replace('href="icon.png"', f'href="{icon}"')
        body = minify(html)
        body = re.sub(r"^(<!DOCTYPE html>)", r"\1" + NOTICE, body, count=1, flags=re.I)
        (ROOT / out).write_text(body, encoding="utf-8-sig")
        digest = hashlib.sha256((ROOT / out).read_bytes()).hexdigest()
        sums.append((out, digest))
        print(f"{out}: {(ROOT / out).stat().st_size} bytes")

    (ROOT / "SHA256SUMS.txt").write_text(
        "".join(f"{d}  {n}\n" for n, d in sums), encoding="utf-8")

    table = "| File | SHA-256 |\n|---|---|\n" + "".join(f"| `{n}` | `{d}` |\n" for n, d in sums)
    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    block = f"<!-- hashes:start -->\n{table}<!-- hashes:end -->"
    if "<!-- hashes:start -->" in text:
        text = re.sub(r"<!-- hashes:start -->.*?<!-- hashes:end -->", lambda m: block, text, flags=re.S)
    else:
        text = text.rstrip() + "\n\n## Integrity\n\nSHA-256 of the official files (run `python build.py` to regenerate):\n\n" + block + "\n"
    readme.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    build()
