"""Blog builder (owner, 2026-12-06). Run from the repo root: python3 build_blog.py
Each post lives in blog/<slug>/body.html and starts with a header comment:
<!--
title: Post title
description: One-sentence summary under 160 characters
date: YYYY-MM-DD
-->
The script wraps each body in this site's header and footer (taken from index.html),
and rebuilds blog/index.html, feed.xml (RSS), sitemap.xml and robots.txt.
Posts that only have an index.html (older hand-written ones) are listed but left untouched."""
import html, pathlib, re, subprocess
from email.utils import format_datetime
from datetime import datetime, timezone

ROOT = pathlib.Path(".")
BASE = "https://" + (ROOT / "CNAME").read_text().strip()
home = (ROOT / "index.html").read_text(encoding="utf-8")
top, rest = home.split("<main>", 1)
bottom = rest.split("</main>", 1)[1]
SITE = re.search(r"<title>.*?\|\s*([^<]+)</title>", home).group(1).strip() if "|" in re.search(r"<title>([^<]*)</title>", home).group(1) else "Pro Booking Desk"

def page(title, desc, url, body):
    head = re.sub(r"<title>[^<]*</title>", f"<title>{html.escape(title)} | {SITE}</title>", top, count=1)
    head = re.sub(r'<meta name="description" content="[^"]*">', "", head)
    head = head.replace("</head>", f'<meta name="description" content="{html.escape(desc)}"><link rel="canonical" href="{url}">'
                        f'<link rel="alternate" type="application/rss+xml" title="{SITE} blog" href="{BASE}/feed.xml"></head>', 1)
    return head + "<main>" + body + "</main>" + bottom

def meta(text, key):
    m = re.search(rf"^{key}:\s*(.+)$", text, re.M)
    return m.group(1).strip() if m else ""

posts = []
for d in sorted((ROOT / "blog").glob("*/")):
    body_f, index_f = d / "body.html", d / "index.html"
    url = f"{BASE}/blog/{d.name}/"
    if body_f.exists():
        raw = body_f.read_text(encoding="utf-8")
        head, body = raw.split("-->", 1)
        p = dict(title=meta(head, "title"), desc=meta(head, "description"), date=meta(head, "date"), url=url, slug=d.name)
        article = (f'<section class="office-section"><div class="wrap" style="max-width:760px"><p class="desk-label">'
                   f'<a href="/blog/">Blog</a> · <time datetime="{p["date"]}">{p["date"]}</time></p>'
                   f'<h1>{html.escape(p["title"])}</h1><article>{body.strip()}</article>'
                   f'<p><a class="desk-btn" href="/book/">Book a 15-minute pilot call</a></p></div></section>')
        index_f.write_text(page(p["title"], p["desc"], url, article), encoding="utf-8")
    elif index_f.exists():
        s = index_f.read_text(encoding="utf-8")
        t = re.search(r"<title>([^<|]*)", s); ds = re.search(r'<meta name="description" content="([^"]*)"', s)
        dt = re.search(r'<meta name="date" content="([^"]*)"', s)
        p = dict(title=html.unescape(t.group(1).strip()) if t else d.name, desc=html.unescape(ds.group(1)) if ds else "",
                 date=dt.group(1) if dt else "2026-11-27", url=url, slug=d.name)
    else:
        continue
    posts.append(p)
posts.sort(key=lambda p: p["date"], reverse=True)

cards = "".join(f'<article class="card"><p class="desk-label">{p["date"]}</p><h3><a href="/blog/{p["slug"]}/">{html.escape(p["title"])}</a></h3>'
                f'<p>{html.escape(p["desc"])}</p></article>' for p in posts)
listing = (f'<section class="office-section"><div class="wrap"><p class="desk-label">Blog</p><h1>Notes on turning ad spend into booked customers.</h1>'
           f'<p><a href="/feed.xml">RSS feed</a></p><div class="grid grid-3">{cards or "<p>First post coming soon.</p>"}</div></div></section>')
(ROOT / "blog").mkdir(exist_ok=True)
(ROOT / "blog/index.html").write_text(page("Blog", f"Articles from {SITE}.", f"{BASE}/blog/", listing), encoding="utf-8")

def rfc(d): return format_datetime(datetime.fromisoformat(d).replace(hour=12, tzinfo=timezone.utc))
items = "".join(f"<item><title>{html.escape(p['title'])}</title><link>{p['url']}</link><guid>{p['url']}</guid>"
                f"<pubDate>{rfc(p['date'])}</pubDate><description>{html.escape(p['desc'])}</description></item>" for p in posts[:50])
(ROOT / "feed.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>{SITE} blog</title>'
                               f"<link>{BASE}/blog/</link><description>Articles from {SITE}.</description>{items}</channel></rss>\n", encoding="utf-8")

pages = subprocess.run(["git", "ls-files", "*index.html"], capture_output=True, text=True).stdout.split()
pages = sorted(set(pages) | {f"blog/{p['slug']}/index.html" for p in posts} | {"blog/index.html"})
skip = ("content/", "templates/", "assets/")
pages = [f for f in pages if not f.startswith(skip) and "noindex" not in (ROOT / f).read_text(encoding="utf-8")]
urls = "".join(f"<url><loc>{BASE}/{f[:-len('index.html')]}</loc></url>" for f in pages)
(ROOT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n', encoding="utf-8")
(ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n")
print(f"{len(posts)} posts, {urls.count('<url>')} sitemap URLs")
