#!/usr/bin/env python3
"""Refresh the classic FedWiki source directory from a live wiki.

  wiki/pages/<slug>       extensionless page JSON
  wiki/status/            favicon.png, sitemap.json, site-index.json
  wiki/assets/            files linked from the pages
Never fetches or stores owner.json. Standard library only.
Then run: python3 scripts/build.py site
"""
import argparse
import json
import os
import posixpath
import re
import shutil
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.environ.get("SOURCE", "http://citizen.fish").rstrip("/")
HOST = urllib.parse.urlparse(SOURCE).netloc


def fetch(path):
    req = urllib.request.Request(SOURCE + path, headers={"User-Agent": "citizen-fish-static-mirror/1.0"})
    last = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError:
            raise
        except Exception as e:
            last = e
            time.sleep(2 * (attempt + 1))
    raise last


def local_asset(url):
    if not url:
        return None
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme or parsed.netloc:
        if parsed.netloc != HOST:
            return None
    path = urllib.parse.unquote(parsed.path)
    if not path.startswith("/"):
        path = "/" + path
    path = posixpath.normpath(path)
    if not path.startswith("/assets/") or posixpath.basename(path) == "owner.json":
        return None
    return path.lstrip("/")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--wiki", default=os.path.join(ROOT, "wiki"), help="destination FedWiki directory")
    args = ap.parse_args()
    dest = os.path.abspath(args.wiki)
    parent = os.path.dirname(dest)
    os.makedirs(parent, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix=".wiki-", dir=parent)
    # mkdtemp creates a private directory; make the published source readable.
    os.chmod(tmp, 0o755)

    def save(rel, data):
        full = os.path.join(tmp, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as f:
            f.write(data)

    try:
        sitemap_raw = fetch("/system/sitemap.json")
        sitemap = json.loads(sitemap_raw)
        save("status/sitemap.json", sitemap_raw)

        def get_page(entry):
            slug = entry["slug"]
            if not re.fullmatch(r"[A-Za-z0-9_-]+", slug):
                raise ValueError("Unsupported slug: " + slug)
            raw = fetch("/" + urllib.parse.quote(slug) + ".json")
            json.loads(raw)
            return slug, raw

        with ThreadPoolExecutor(max_workers=6) as pool:
            pages = dict(pool.map(get_page, sitemap))
        if not pages:
            raise RuntimeError("The source wiki returned no pages; keeping the previous snapshot.")

        queue = []
        for slug, raw in pages.items():
            save("pages/" + slug, raw)
            story = json.loads(raw).get("story", [])
            blob = json.dumps(story, ensure_ascii=False)
            for u in re.findall(r"(?:https?://" + re.escape(HOST) + r")?/assets/[A-Za-z0-9_./%-]+", blob):
                queue.append(local_asset(u))
            for it in story:
                candidates = []
                if it.get("type") == "image":
                    candidates.append(it.get("url") or "")
                elif it.get("type") == "frame":
                    candidates.append((it.get("text") or "").split("\n")[0].strip())
                for c in candidates:
                    if c and (c.startswith("/") or c.startswith("http") or c.startswith("assets/")):
                        queue.append(local_asset(c))

        seen = set()
        count = 0
        while queue:
            a = queue.pop(0)
            if not a or a in seen:
                continue
            seen.add(a)
            try:
                data = fetch("/" + urllib.parse.quote(a))
            except Exception as e:
                print(f"asset missing: {a} ({e})", file=sys.stderr)
                continue
            save(a, data)
            count += 1
            if a.endswith((".html", ".htm")):
                refs = re.findall(rb"""(?:src|href)=["']([^"']+)["']""", data)
                refs += re.findall(rb"""url\(["']?([^"')]+)["']?\)""", data)
                for ref in refs:
                    ref = ref.decode("utf-8", "replace")
                    queue.append(local_asset(urllib.parse.urljoin(SOURCE + "/" + a, ref)))

        for remote, local in [("/favicon.png", "status/favicon.png"),
                              ("/system/site-index.json", "status/site-index.json")]:
            try:
                data = fetch(remote)
                if local.endswith(".json"):
                    json.loads(data)
                save(local, data)
            except Exception as e:
                print(f"optional file missing: {remote} ({e})", file=sys.stderr)

        if os.path.exists(dest):
            shutil.rmtree(dest)
        os.rename(tmp, dest)
        print(f"{len(pages)} pages, {count} assets -> {dest}")
    finally:
        if os.path.exists(tmp):
            shutil.rmtree(tmp)


if __name__ == "__main__":
    main()
