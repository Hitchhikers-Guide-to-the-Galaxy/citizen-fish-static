# citizen-fish-static

A static mirror of the Federated Wiki site [citizen.fish](http://citizen.fish/), for testing static hosting.

## What is in `site/`

- `<slug>.html`: one readable static page per wiki page. Internal `[[links]]` are resolved to the matching page; paragraph, markdown, image and html items are rendered simply, and other item types are shown as text.
- `index.html`: redirects to `welcome-visitors.html`, as the live site does.
- `index-of-pages.html`: a list of every page.
- `<slug>.json` and `system/sitemap.json`: the raw Federated Wiki JSON, so Federated Wiki clients can still fork pages from this mirror.
- `assets/`: images and embedded pages linked from the wiki pages, plus `favicon.png`.

All links are relative, so the site works both at a domain root and under a sub-path such as `/citizen-fish-static/`.

## Updating

```sh
python3 scripts/snapshot.py site
```

The script uses only the Python standard library. Set `SOURCE` to mirror a different wiki.

`.github/workflows/mirror.yml` runs the script daily and on demand (Actions → Mirror citizen.fish and deploy to GitHub Pages → Run workflow). If the wiki changed, it commits the new snapshot to `main`, then deploys `site/` to GitHub Pages.
