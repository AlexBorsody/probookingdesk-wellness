"""Blog builder (owner, 2026-12-06). Run from the repo root: python3 build_blog.py
Each post lives in blog/<slug>/body.html and starts with a header comment:
<!--
title: Post title
description: One-sentence summary under 160 characters
date: YYYY-MM-DD
-->
For a copyable takeaway, add a figure.copy-note with a figcaption and a .copy-body (paragraphs or an ordered list).
The script wraps each body in this site's header and footer (taken from index.html),
and rebuilds blog/index.html, feed.xml (full-text RSS), sitemap.xml and robots.txt. It also adds link-preview tags and BlogPosting JSON-LD.
Posts that only have an index.html (older hand-written ones) are listed but left untouched."""
import html, json, pathlib, re, subprocess
from email.utils import format_datetime
from datetime import datetime, timezone

ROOT = pathlib.Path(".")
BASE = "https://" + (ROOT / "CNAME").read_text().strip()
home = (ROOT / "index.html").read_text(encoding="utf-8")
top, rest = home.split("<main>", 1)
bottom = rest.split("</main>", 1)[1]
SITE = re.search(r"<title>.*?\|\s*([^<]+)</title>", home).group(1).strip() if "|" in re.search(r"<title>([^<]*)</title>", home).group(1) else "Pro Booking Desk"

# SEO (owner, 2026-12-08): every blog page gets Open Graph and Twitter tags for link previews, and each post gets
# schema.org BlogPosting JSON-LD so search engines and AI tools can read it. Author is the company: no personal name on the sites.
IMG = BASE + "/icon-512.png"
def page(title, desc, url, body, extra="", img=IMG):
    head = re.sub(r"<title>[^<]*</title>", f"<title>{html.escape(title)} | {SITE}</title>", top, count=1)
    head = re.sub(r'<meta name="description" content="[^"]*">', "", head)
    head = head.replace("</head>", f'<meta name="description" content="{html.escape(desc)}"><link rel="canonical" href="{url}">'
                        f'<meta property="og:site_name" content="{SITE}"><meta property="og:title" content="{html.escape(title)}">'
                        f'<meta property="og:description" content="{html.escape(desc)}"><meta property="og:url" content="{url}">'
                        f'<meta property="og:image" content="{img}"><meta name="twitter:card" content="{"summary" if img == IMG else "summary_large_image"}">{extra}</head>', 1)
    return head + "<main>" + body + "</main>" + bottom

def meta(text, key):
    m = re.search(rf"^{key}:\s*(.+)$", text, re.M)
    return m.group(1).strip() if m else ""

def category_id(label):
    return re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")

posts = []
for d in sorted((ROOT / "blog").glob("*/")):
    body_f, index_f = d / "body.html", d / "index.html"
    url = f"{BASE}/blog/{d.name}/"
    if body_f.exists():
        raw = body_f.read_text(encoding="utf-8")
        head, body = raw.split("-->", 1)
        p = dict(title=meta(head, "title"), desc=meta(head, "description"), date=meta(head, "date"), url=url, slug=d.name, body=body.strip())
        p["category"] = meta(head, "category") or "Articles"
        p["tags"] = [tag.strip() for tag in meta(head, "tags").split(",") if tag.strip()]
        # Cover image (owner, 2026-12-08): a post with blog/<slug>/cover.png uses it for link previews and schema; others use the site icon.
        img = url + "cover.png" if (d / "cover.png").exists() else IMG
        org = {"@type": "Organization", "name": SITE, "url": BASE + "/", "logo": {"@type": "ImageObject", "url": IMG}}
        ld = json.dumps({"@context": "https://schema.org", "@type": "BlogPosting", "headline": p["title"], "description": p["desc"],
                         "datePublished": p["date"], "dateModified": p["date"], "mainEntityOfPage": url, "image": img,
                         "author": org, "publisher": org, "articleSection": p["category"], "keywords": p["tags"]}).replace("</", "<\\/")
        extra = (f'<meta property="og:type" content="article"><meta property="article:published_time" content="{p["date"]}">'
                 f'<script type="application/ld+json">{ld}</script>')
        if '<figure class="copy-note">' in body:
            extra += '<link rel="stylesheet" href="/blog/copy-note.css"><script defer src="/blog/copy-note.js"></script>'
        article = (f'<section class="office-section"><div class="wrap" style="max-width:760px"><p class="desk-label">'
                   f'<a href="/blog/">Blog</a> · <a href="/blog/#{category_id(p["category"])}">{html.escape(p["category"])}</a> · <time datetime="{p["date"]}">{p["date"]}</time></p>'
                   f'<h1>{html.escape(p["title"])}</h1><article>{body.strip()}</article>'
                   f'<p><a class="desk-btn" href="/book/">Book a 15-minute pilot call</a></p></div></section>')
        index_f.write_text(page(p["title"], p["desc"], url, article, extra, img), encoding="utf-8")
    elif index_f.exists():
        s = index_f.read_text(encoding="utf-8")
        t = re.search(r"<title>([^<|]*)", s); ds = re.search(r'<meta name="description" content="([^"]*)"', s)
        dt = re.search(r'<meta name="date" content="([^"]*)"', s)
        p = dict(title=html.unescape(t.group(1).strip()) if t else d.name, desc=html.unescape(ds.group(1)) if ds else "",
                 date=dt.group(1) if dt else "2026-11-27", url=url, slug=d.name)
        def legacy_meta(name):
            match = re.search(rf'<meta name="{name}" content="([^"]*)"', s)
            return html.unescape(match[1]) if match else ""
        p["category"] = legacy_meta("category") or "Articles"
        p["tags"] = [tag.strip() for tag in legacy_meta("keywords").split(",") if tag.strip()]
    else:
        continue
    posts.append(p)
posts.sort(key=lambda p: p["date"], reverse=True)

def cards(posts):
    return "".join(f'<article class="card"><p class="desk-label">{p["date"]}</p><h3><a href="/blog/{p["slug"]}/">{html.escape(p["title"])}</a></h3>'
                f'<p>{html.escape(p["desc"])}</p></article>' for p in posts)
categories = list(dict.fromkeys(p["category"] for p in posts))
navigation = " · ".join(f'<a href="#{category_id(c)}">{html.escape(c)}</a>' for c in categories)
groups = "".join(f'<section id="{category_id(c)}"><h2>{html.escape(c)}</h2><div class="grid grid-3">{cards(p for p in posts if p["category"] == c)}</div></section>' for c in categories)
listing = (f'<section class="office-section"><div class="wrap"><p class="desk-label">Blog</p><h1>Notes on turning ad spend into booked customers.</h1>'
           f'<p><a href="/feed.xml">RSS feed</a></p><nav aria-label="Article categories">{navigation}</nav>{groups}</div></section>')
(ROOT / "blog").mkdir(exist_ok=True)
(ROOT / "blog/index.html").write_text(page("Blog", f"Articles from {SITE}.", f"{BASE}/blog/", listing), encoding="utf-8")

def rfc(d): return format_datetime(datetime.fromisoformat(d).replace(hour=12, tzinfo=timezone.utc))
items = "".join(f"<item><title>{html.escape(p['title'])}</title><link>{p['url']}</link><guid>{p['url']}</guid>"
                f"<pubDate>{rfc(p['date'])}</pubDate><description>{html.escape(p['desc'])}</description>"
                + "".join(f"<category>{html.escape(label)}</category>" for label in [p["category"], *p["tags"]])
                + (f"<content:encoded><![CDATA[{p['body']}]]></content:encoded>" if p.get("body") else "") + "</item>" for p in posts[:50])
(ROOT / "feed.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel>'
                               f'<atom:link href="{BASE}/feed.xml" rel="self" type="application/rss+xml"/><language>en-us</language><title>{SITE} blog</title>'
                               f"<link>{BASE}/blog/</link><description>Articles from {SITE}.</description>{items}</channel></rss>\n", encoding="utf-8")

pages = subprocess.run(["git", "ls-files", "*index.html"], capture_output=True, text=True).stdout.split()
pages = sorted(set(pages) | {f"blog/{p['slug']}/index.html" for p in posts} | {"blog/index.html"})
skip = ("content/", "templates/", "assets/")
pages = [f for f in pages if not f.startswith(skip) and "noindex" not in (ROOT / f).read_text(encoding="utf-8")]
dates = {f"blog/{p['slug']}/index.html": p["date"] for p in posts}  # lastmod tells crawlers which posts are new
urls = "".join(f"<url><loc>{BASE}/{f[:-len('index.html')]}</loc>" + (f"<lastmod>{dates[f]}</lastmod>" if f in dates else "") + "</url>" for f in pages)
(ROOT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n', encoding="utf-8")
(ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n")
print(f"{len(posts)} posts, {urls.count('<url>')} sitemap URLs")
