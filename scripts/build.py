#!/usr/bin/env python3
"""Snapshot a Federated Wiki site (default http://citizen.fish) as a static site.

Builds a publishable site from a classic FedWiki directory (default ./wiki), offline.
Use scripts/snapshot.py to refresh that directory from the live wiki.

Writes into the output directory (default ./site):
  <slug>.html          readable static page for every page in the sitemap
  index.html           redirect to the home page (welcome-visitors.html)
  index-of-pages.html  list of all pages
  <slug>.json          raw page JSON, so Federated Wiki clients can still fork
  system/sitemap.json  raw sitemap
  assets/...           assets linked from pages (images, frames)
  favicon.png
Standard library only. Set SOURCE to mirror another wiki.
"""
import argparse
import html
import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

SOURCE = os.environ.get("SOURCE", "http://citizen.fish").rstrip("/")
SOURCE_HOST = urllib.parse.urlparse(SOURCE).netloc
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("out", nargs="?", default="site", help="output directory (default: site)")
parser.add_argument("--mode", choices=["prerendered", "json-shell"], default="prerendered",
                    help="prerendered HTML (default), or a thin shell that renders the JSON in the browser")
parser.add_argument("--content", default=None, help="Markdown export directory (default: content beside a 'site' output)")
parser.add_argument("--base-url", default=None, help="root URL serving the JSON, used in Markdown front matter")
parser.add_argument("--wiki", default=os.path.join(ROOT, "wiki"), help="classic FedWiki source directory")
ARGS = parser.parse_args()
OUT = ARGS.out
sys.path.insert(0, HERE)
import export_markdown
HOME = os.environ.get("HOME_SLUG", "welcome-visitors")
UA = {"User-Agent": "citizen-fish-static-mirror/1.0"}


parser_wiki = ARGS.wiki
WIKI = os.path.abspath(parser_wiki)


def fetch(path):
    """Read a public source file from the classic FedWiki directory."""
    path = urllib.parse.unquote(path)
    if path == "/system/sitemap.json":
        if os.path.exists(os.path.join(WIKI, "status", "sitemap.json")):
            rel = "status/sitemap.json"
        else:
            raise FileNotFoundError(path)
    elif path == "/system/site-index.json":
        rel = "status/site-index.json"
    elif path == "/favicon.png":
        rel = "status/favicon.png"
    elif path.startswith("/assets/"):
        rel = path.lstrip("/")
    else:
        raise FileNotFoundError(path)
    full = os.path.abspath(os.path.join(WIKI, rel))
    if not full.startswith(WIKI + os.sep):
        raise ValueError("Path outside wiki directory")
    with open(full, "rb") as f:
        return f.read()


def save(rel, data):
    p = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    with open(p, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8"))


def as_slug(name):
    s = re.sub(r"\s", "-", name.strip().lower())
    return re.sub(r"[^a-z0-9-]", "", s)


esc = html.escape
SLUGS = set()
TITLES = {}


def wiki_link(m):
    inner = html.unescape(m.group(1))
    target, label = inner, inner
    if "|" in inner:
        target, label = [x.strip() for x in inner.split("|", 1)]
    site = None
    if "/" in target and "." in target.split("/", 1)[0]:
        site, target = target.split("/", 1)
    slug = as_slug(target)
    text = esc(label)
    if site:
        return f'<a class="external" href="https://{esc(site)}/{esc(slug)}.html">{text}</a>'
    if slug in SLUGS:
        return f'<a class="internal" href="{esc(slug)}.html">{text}</a>'
    return f'<a class="internal missing" href="{esc(slug)}.html" title="Not in this snapshot">{text}</a>'


def inline(text):
    text = esc(text)
    placeholders = []

    def keep(s):
        placeholders.append(s)
        return f"\x00{len(placeholders) - 1}\x00"

    text = re.sub(r"`([^`]+)`", lambda m: keep(f"<code>{m.group(1)}</code>"), text)
    text = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)",
                  lambda m: keep(f'<img src="{m.group(2)}" alt="{m.group(1)}">'), text)
    text = re.sub(r"(?<!!)\[([^\]]+)\]\(([^)\s]+)\)",
                  lambda m: keep(f'<a href="{m.group(2)}">{m.group(1)}</a>'), text)
    text = re.sub(r"\[(https?://[^\s\]]+)\s+([^\]]+)\]",
                  lambda m: keep(f'<a class="external" href="{m.group(1)}">{m.group(2)}</a>'), text)
    text = re.sub(r"\[(https?://[^\s\]]+)\]",
                  lambda m: keep(f'<a class="external" href="{m.group(1)}">{m.group(1)}</a>'), text)
    text = re.sub(r"\[\[([^\]]+)\]\]", lambda m: keep(wiki_link(m)), text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", text)
    text = re.sub(r"(?<![\w/\"'=])(https?://[^\s<]+[^\s<.,;:)])", r'<a class="external" href="\1">\1</a>', text)
    text = re.sub(r"\x00(\d+)\x00", lambda m: placeholders[int(m.group(1))], text)
    return text


def render_markdown(text):
    lines = (text or "").replace("\r\n", "\n").split("\n")
    out, para, quote, table = [], [], [], []
    lst = None
    code = None

    def flush_para():
        if para:
            out.append("<p>" + "<br>\n".join(inline(l) for l in para) + "</p>")
            para.clear()

    def flush_list():
        nonlocal lst
        if lst:
            out.append(f"<{lst[0]}>" + "".join(f"<li>{inline(x)}</li>" for x in lst[1]) + f"</{lst[0]}>")
            lst = None

    def flush_quote():
        if quote:
            out.append("<blockquote>" + "<br>\n".join(inline(l) for l in quote) + "</blockquote>")
            quote.clear()

    def flush_table():
        if table:
            rows = [[c.strip() for c in r.strip().strip("|").split("|")] for r in table]
            rows = [r for r in rows if not all(re.fullmatch(r":?-{2,}:?", c or "-") for c in r)]
            if rows:
                h = "".join(f"<th>{inline(c)}</th>" for c in rows[0])
                b = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rows[1:])
                out.append(f"<table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>")
            table.clear()

    def flush_all():
        flush_para(); flush_list(); flush_quote(); flush_table()

    for line in lines:
        if code is not None:
            if line.strip().startswith("```"):
                out.append("<pre><code>" + esc("\n".join(code)) + "</code></pre>")
                code = None
            else:
                code.append(line)
            continue
        if line.strip().startswith("```"):
            flush_all(); code = []; continue
        s = line.rstrip()
        if not s.strip():
            flush_all(); continue
        m = re.match(r"^(#{1,6})\s+(.*)$", s)
        if m:
            flush_all()
            n = min(len(m.group(1)) + 1, 6)
            out.append(f"<h{n}>{inline(m.group(2).strip())}</h{n}>")
            continue
        if re.fullmatch(r"\s*(-{3,}|\*{3,}|_{3,})\s*", s):
            flush_all(); out.append("<hr>"); continue
        if s.lstrip().startswith("|"):
            flush_para(); flush_list(); flush_quote(); table.append(s); continue
        flush_table()
        m = re.match(r"^\s*[-*+]\s+(.*)$", s)
        if m:
            flush_para(); flush_quote()
            if not lst or lst[0] != "ul":
                flush_list(); lst = ["ul", []]
            lst[1].append(m.group(1)); continue
        m = re.match(r"^\s*\d+[.)]\s+(.*)$", s)
        if m:
            flush_para(); flush_quote()
            if not lst or lst[0] != "ol":
                flush_list(); lst = ["ol", []]
            lst[1].append(m.group(1)); continue
        if s.lstrip().startswith(">"):
            flush_para(); flush_list(); quote.append(s.lstrip()[1:].strip()); continue
        flush_list(); flush_quote()
        para.append(s.strip())
    if code is not None:
        out.append("<pre><code>" + esc("\n".join(code)) + "</code></pre>")
    flush_all()
    return "\n".join(out)


def local_asset(url):
    """Map an asset URL on the source site to a path relative to the site root."""
    if not url:
        return url
    m = re.match(r"https?://" + re.escape(SOURCE_HOST) + r"(/.*)$", url)
    if m:
        url = m.group(1)
    return url.lstrip("/") if url.startswith("/") else url


ASSETS = set()


def render_item(it):
    t = it.get("type", "")
    text = it.get("text", "") or ""
    if t == "paragraph":
        body = "<br>\n".join(inline(l) for l in text.split("\n") if l.strip())
        return f"<p>{body}</p>" if body else ""
    if t == "markdown":
        return render_markdown(text)
    if t == "html":
        return f'<div class="html-item">{text}</div>'
    if t == "image":
        src = local_asset(it.get("url") or it.get("source") or "")
        if src and not src.startswith("http"):
            ASSETS.add(src)
        cap = render_markdown(text) if text.strip() else ""
        alt = esc(text.splitlines()[0].replace("[", "").replace("]", "")) if text.strip() else ""
        fig = f'<figcaption>{cap}</figcaption>' if cap else ""
        return f'<figure class="image"><img src="{esc(src)}" alt="{alt}" loading="lazy">{fig}</figure>'
    if t == "frame":
        lines = text.split("\n")
        url = lines[0].strip() if lines else ""
        height = 400
        for l in lines[1:]:
            m = re.match(r"\s*HEIGHT\s+(\d+)", l)
            if m:
                height = int(m.group(1))
        rest = "\n".join(l for l in lines[1:] if not re.match(r"\s*HEIGHT\s+\d+", l))
        src = local_asset(url)
        if src and not src.startswith("http"):
            ASSETS.add(src)
        cap = render_markdown(rest) if rest.strip() else ""
        return (f'<div class="frame"><iframe src="{esc(src)}" height="{height}" loading="lazy" '
                f'title="Embedded frame"></iframe>{cap}<p class="small"><a href="{esc(src)}">Open embedded page</a></p></div>')
    if t == "reference":
        site = it.get("site", "") or ""
        slug = it.get("slug", "") or ""
        title = it.get("title") or slug
        if site and site != SOURCE_HOST:
            href, cls = f"https://{site}/{slug}.html", "external"
        else:
            href, cls = f"{slug}.html", "internal"
        body = text.split("—", 1)[1].strip() if "—" in text else ""
        desc = f"<p>{inline(body)}</p>" if body else ""
        return (f'<div class="reference"><a class="{cls}" href="{esc(href)}">{esc(title)}</a> '
                f'<span class="site">{esc(site)}</span>{desc}</div>')
    if t == "video":
        lines = text.split("\n")
        m = re.match(r"\s*YOUTUBE\s+([\w-]+)", lines[0] if lines else "")
        cap = render_markdown("\n".join(lines[1:])) if len(lines) > 1 else ""
        if m:
            vid = m.group(1)
            return (f'<div class="video"><iframe src="https://www.youtube-nocookie.com/embed/{esc(vid)}" height="360" '
                    f'loading="lazy" allowfullscreen title="YouTube video"></iframe>{cap}</div>')
    if t == "pagefold":
        return '<hr class="pagefold">'
    if t == "assets":
        return f'<p class="assets"><span class="type">assets</span> Folder: <code>assets/{esc(text.strip())}/</code></p>'
    if not text.strip():
        return f'<p class="item other"><span class="type">{esc(t)}</span></p>' if t else ""
    return f'<div class="item other"><span class="type">{esc(t)}</span><pre>{esc(text)}</pre></div>'


CSS = """
:root{--fg:#1d1d1f;--muted:#666;--link:#0b5cad;--bg:#fafafa;--paper:#fff;--line:#e3e3e3}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:19px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif}
header.site{background:#103d3d;color:#fff;padding:.6rem 1.2rem;display:flex;gap:1rem;align-items:center;flex-wrap:wrap}
header.site a{color:#fff;text-decoration:none}
header.site img{height:32px;vertical-align:middle}
header.site .name{font-weight:700;font-size:1.1rem}
header.site nav{margin-left:auto;font-size:.9rem;display:flex;gap:1rem}
main{max-width:52rem;margin:1.5rem auto;background:var(--paper);padding:1.5rem 2.2rem 2.5rem;border:1px solid var(--line);border-radius:8px}
h1{font-size:2.1rem;line-height:1.2;margin:.2rem 0 1rem}
h2{font-size:1.55rem;margin:1.6rem 0 .6rem}h3{font-size:1.25rem}
a{color:var(--link)}a.missing{color:#9a4b00;border-bottom:1px dotted #9a4b00;text-decoration:none}
img{max-width:100%;height:auto}
figure.image{margin:1rem 0}figcaption{color:var(--muted);font-size:.92rem}
iframe{width:100%;border:1px solid var(--line);border-radius:6px;background:#fff}
.reference{border-left:4px solid #c9dede;padding:.2rem .9rem;margin:.8rem 0;background:#f5faf9}
.reference .site{color:var(--muted);font-size:.85rem}
.reference p{margin:.2rem 0}
.item.other pre{white-space:pre-wrap;font:inherit;color:#444;margin:.2rem 0}
.type{display:inline-block;font-size:.72rem;text-transform:uppercase;letter-spacing:.06em;color:#fff;background:#8a8a8a;border-radius:3px;padding:0 .4rem;margin-right:.4rem;vertical-align:middle}
blockquote{border-left:4px solid #ddd;margin:1rem 0;padding:.2rem 1rem;color:#444}
table{border-collapse:collapse;margin:1rem 0}td,th{border:1px solid var(--line);padding:.35rem .6rem;text-align:left}
hr.pagefold{border:0;border-top:2px dashed #ccc;margin:1.5rem 0}
.small{font-size:.85rem}
footer.page{max-width:52rem;margin:0 auto 2rem;color:var(--muted);font-size:.85rem;padding:0 1rem}
footer.page a{color:var(--muted)}
ul.index{columns:3;padding-left:1.2rem}ul.index li{break-inside:avoid}
@media (max-width:700px){main{margin:.5rem;padding:1rem 1.1rem}body{font-size:17px}ul.index{columns:1}}
"""


def layout(title, body, slug=None, description=""):
    jsonlink = f'<a href="{esc(slug)}.json">JSON</a>' if slug else ""
    main_attrs = ""
    scripts = '<script src="fedwiki-flag.js" defer></script>' if slug else ""
    if slug and ARGS.mode == "json-shell":
        main_attrs = f' data-slug="{esc(slug)}" data-source="{esc(SOURCE_HOST)}"'
        scripts += '<script src="renderer.js" defer></script>'
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · Citizen Fish (static)</title>
<meta name="description" content="{esc(description or 'Static snapshot of ' + SOURCE_HOST + '.')}">
<link rel="icon" href="favicon.png" type="image/png">
<style>{CSS}</style>
</head>
<body>
<header class="site"><a href="index.html"><img src="favicon.png" alt=""></a><a class="name" href="{HOME}.html">Citizen Fish</a><nav><a href="index-of-pages.html">All pages</a><a href="system/sitemap.json">Sitemap</a>{jsonlink}</nav></header>
<main{main_attrs}>
{body}
</main>
<footer class="page">Static snapshot of <a href="{SOURCE}/">{esc(SOURCE_HOST)}</a>, mirrored daily. <a href="system/sitemap.json">system/sitemap.json</a></footer>
{scripts}
</body>
</html>
"""


def main():
    global OUT
    final = OUT
    resolved = os.path.abspath(final)
    if resolved == os.path.abspath(ROOT) or resolved == WIKI or WIKI.startswith(resolved + os.sep) or resolved.startswith(WIKI + os.sep):
        raise SystemExit("Output directory must be separate from the wiki source and repository root.")
    OUT = final.rstrip("/") + ".tmp"
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    try:
        build()
    except BaseException:
        shutil.rmtree(OUT, ignore_errors=True)
        raise
    if os.path.isdir(final):
        shutil.rmtree(final)
    os.rename(OUT, final)
    OUT = final
    content = ARGS.content
    if content is None and os.path.normpath(final) == "site":
        content = os.path.join(ROOT, "content")
    if content:
        export_markdown.export(final, content, ARGS.base_url)


def build():
    page_dir = os.path.join(WIKI, "pages")
    disk_slugs = sorted(f for f in os.listdir(page_dir)
                        if os.path.isfile(os.path.join(page_dir, f)) and not f.startswith("."))
    try:
        sitemap_raw = fetch("/system/sitemap.json")
        sitemap = json.loads(sitemap_raw)
    except FileNotFoundError:
        sitemap_raw = b""
        sitemap = []
    disk = {}
    for slug in disk_slugs:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", slug):
            raise ValueError("Unsupported page filename: " + slug)
        with open(os.path.join(page_dir, slug), "rb") as f:
            disk[slug] = f.read()
    if sorted(p["slug"] for p in sitemap) != sorted(disk) or any(
        p.get("title") != json.loads(disk[p["slug"]]).get("title", p.get("title")) for p in sitemap
    ):
        old = {p["slug"]: p for p in sitemap}
        dates = {p["slug"]: p.get("date", int(os.path.getmtime(os.path.join(page_dir, slug)) * 1000)) for slug, p in old.items()}
        sitemap = []
        for slug, raw in disk.items():
            page = json.loads(raw)
            entry = dict(old.get(slug, {}))
            text = next((it.get("text", "") for it in page.get("story", []) if isinstance(it.get("text"), str) and it.get("text")), "")
            links = {}
            for it in page.get("story", []):
                t = it.get("text", "")
                if isinstance(t, str):
                    for name in re.findall(r"\[\[([^\]]+)\]\]", t):
                        links[as_slug(name.split("|", 1)[0])] = it.get("id", "")
            entry.update({"slug": slug, "title": page.get("title") or slug,
                          "date": dates.get(slug, int(os.path.getmtime(os.path.join(page_dir, slug)) * 1000)),
                          "synopsis": re.sub(r"\s+", " ", text)[:500], "links": links})
            sitemap.append(entry)
        sitemap_raw = json.dumps(sitemap, ensure_ascii=False).encode("utf-8")
    save("system/sitemap.json", sitemap_raw)
    try:
        save("system/site-index.json", fetch("/system/site-index.json"))
    except FileNotFoundError:
        pass
    for p in sitemap:
        SLUGS.add(p["slug"])
        TITLES[p["slug"]] = p.get("title") or p["slug"]

    pages = {}
    for p in sitemap:
        slug = p["slug"]
        raw = disk[slug]
        save(f"{slug}.json", raw)
        pages[slug] = json.loads(raw)

    for slug, page in pages.items():
        title = page.get("title") or TITLES.get(slug) or slug
        items = [render_item(it) for it in page.get("story", [])]
        with open(os.path.join(ROOT, "snippets", "fedwiki-flag.html"), encoding="utf-8") as f:
            heading = f.read().strip()
        heading = (heading.replace("{{json_url}}", esc(slug + ".json"))
                   .replace("{{slug}}", esc(slug))
                   .replace("{{favicon_url}}", "favicon.png")
                   .replace("{{title}}", esc(title)))
        desc = re.sub(r"\s+", " ", re.sub(r"[\[\]#*]", "", next(p for p in sitemap if p["slug"] == slug).get("synopsis") or "")).strip()[:160]
        if ARGS.mode == "json-shell":
            body = (heading + "\n" + '<div class="story"></div><noscript><p>This page needs JavaScript. '
                    f'<a href="{esc(slug)}.json">Read the page JSON</a>.</p></noscript>')
        else:
            body = heading + "\n" + "\n".join(x for x in items if x)
        save(f"{slug}.html", layout(title, body, slug, desc))

    lis = "".join(f'<li><a href="{esc(s)}.html">{esc(TITLES[s])}</a></li>'
                  for s in sorted(SLUGS, key=lambda s: TITLES[s].lower()))
    save("index-of-pages.html", layout("All pages", f'<h1>All pages ({len(SLUGS)})</h1><ul class="index">{lis}</ul>'))

    save("index.html", f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Citizen Fish</title>
<link rel="icon" href="favicon.png" type="image/png">
<meta http-equiv="refresh" content="0; url={HOME}.html">
<link rel="canonical" href="{HOME}.html"></head>
<body><p><a href="{HOME}.html">Citizen Fish: Welcome Visitors</a></p></body></html>
""")

    for page in pages.values():
        blob = json.dumps(page.get("story", []))
        pat = r"(?:https?://" + re.escape(SOURCE_HOST) + r")?/assets/[A-Za-z0-9_./%-]+"
        for u in re.findall(pat, blob):
            ASSETS.add(local_asset(u))
    fetched = set()
    queue = sorted(ASSETS)
    while queue:
        a = queue.pop()
        if a in fetched or a.startswith("http") or ".." in a:
            continue
        fetched.add(a)
        try:
            data = fetch("/" + urllib.parse.quote(a))
        except Exception as e:
            print(f"asset missing: {a} ({e})", file=sys.stderr)
            fetched.discard(a)
            continue
        save(a, data)
        if a.endswith((".html", ".htm")):
            base = os.path.dirname(a)
            for ref in re.findall(rb"""(?:src|href)=["']([^"']+)["']""", data):
                ref = ref.decode("utf-8", "replace")
                if ref.startswith(("http:", "https:", "//", "#", "mailto:", "data:")):
                    if SOURCE_HOST + "/assets/" in ref:
                        queue.append(local_asset("http://" + ref.split("//", 1)[1]))
                    continue
                queue.append(os.path.normpath(os.path.join(base, ref.split("#")[0].split("?")[0])))
    assets_dir = os.path.join(WIKI, "assets")
    if os.path.isdir(assets_dir):
        for base, dirs, files in os.walk(assets_dir):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for name in files:
                if name == "owner.json" or name.startswith("."):
                    continue
                full = os.path.join(base, name)
                rel = os.path.relpath(full, WIKI)
                if not os.path.exists(os.path.join(OUT, rel)):
                    with open(full, "rb") as f:
                        save(rel, f.read())
                    fetched.add(rel)
    try:
        save("favicon.png", fetch("/favicon.png"))
    except Exception as e:
        print(f"favicon missing: {e}", file=sys.stderr)
    save(".nojekyll", "")
    copies = [(os.path.join(ROOT, "snippets", "fedwiki-flag.js"), "fedwiki-flag.js")]
    if ARGS.mode == "json-shell":
        copies.append((os.path.join(HERE, "renderer.js"), "renderer.js"))
    for src, dest in copies:
        with open(src, "rb") as f:
            save(dest, f.read())
    save("vercel.json", json.dumps({
        "headers": [{
            "source": "/(.*)",
            "headers": [{"key": "Access-Control-Allow-Origin", "value": "*"}]
        }]
    }, indent=2) + "\n")
    print(f"{len(pages)} pages, {len(fetched)} assets -> {OUT}")


if __name__ == "__main__":
    main()
