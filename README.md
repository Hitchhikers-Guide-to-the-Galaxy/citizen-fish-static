# citizen-fish-static

A read-only mirror of [citizen.fish](http://citizen.fish/).

- Test A: https://cf-pages.skillz.monster/ — Cloudflare Worker in front of GitHub Pages.
- Test B: https://citizen-fish-static.vercel.app/ — Vercel rewrites.

## Source

The committed source is a classic Federated Wiki directory:

~~~text
wiki/
  pages/<slug>          page JSON, without a file extension
  status/favicon.png
  status/sitemap.json
  status/site-index.json
  assets/               images and other page assets
~~~

You can copy this directory into or out of a classic FedWiki installation.
Do not put private files such as status/owner.json in this public repository.
The publishing workflow rejects owner.json.

client/ contains the pinned FedWiki client (wiki-client 0.33.1, MIT licence)
and the plugins used by this wiki.

## Publishing

~~~sh
python3 scripts/snapshot.py --wiki wiki   # refresh source from citizen.fish
python3 scripts/publish.py site           # copy wiki/ and client/ into an artifact
~~~

GitHub Pages stores the same layout. Routing happens at request time:
/fish.json reads /pages/fish; /system/sitemap.json reads /status/sitemap.json;
/favicon.png reads /status/favicon.png; / redirects to /view/welcome-visitors;
/fish.html and /view/... serve the FedWiki client. JSON responses allow CORS.

The Worker is worker/worker.js; Vercel's rules are in vercel.json.
The Action refreshes wiki/ daily and when run manually, commits source changes,
and publishes to GitHub Pages. A normal push to main publishes the committed
wiki/ directory without refreshing it. Vercel is a direct deployment.

## Optional static HTML

~~~sh
python3 scripts/build.py site --mode=prerendered   # default: complete static HTML
python3 scripts/build.py site --mode=json-shell    # thin shell; renderer.js reads <slug>.json
python3 scripts/build.py site --wiki /path/to/another/wiki
~~~

Both modes include the draggable page flag and raw <slug>.json files.
Use different output directories to keep both builds.

## Markdown for other static site generators

~~~sh
python3 scripts/build.py /tmp/citizen-fish --content content \
  --base-url https://citizen-fish-static.vercel.app
# or export separately:
python3 scripts/export_markdown.py /tmp/citizen-fish content
~~~

Building into the default site directory also exports Markdown to content/.
Each Markdown file has front matter for title, slug, json_url, site and the
original story. The complete original page, including its journal, is in
content/_fedwiki/<slug>.json.

### Flag snippet

snippets/fedwiki-flag.html is a template for a heading with a flag.
snippets/fedwiki-flag.js turns this element into a drag handle on any page:

~~~html
<a class="fedwiki-flag" draggable="true" data-json="https://example.org/fish.json">
  <img src="/favicon.png" alt="" height="32" draggable="false">
</a>
<script src="/fedwiki-flag.js" defer><\/script>
~~~

The first text/uri-list entry is the FedWiki lineup URL recognised by
fedwiki/wiki-client. The following entries are the JSON and HTML URLs.
FedWiki fetches JSON from the root of the host in that URL, so serve JSON
at the root with CORS.

### Hugo

Copy the Markdown files into content/, omitting _fedwiki/.
Copy snippets/fedwiki-flag.js to static/fedwiki-flag.js.
Create layouts/partials/fedwiki-flag.html:

~~~html
<h1><a class="fedwiki-flag" draggable="true" data-json="{{ .Params.json_url }}" data-slug="{{ .Params.slug }}"><img src="/favicon.png" height="32" alt="" draggable="false"></a> {{ .Title }}</h1>
~~~

Use the partial "fedwiki-flag.html" instead of the title in the single-page
layout (layouts/_default/single.html, or layouts/page/single.html in newer Hugo),
render the page content, and load /fedwiki-flag.js.
Hugo hides raw HTML by default; enable markup.goldmark.renderer.unsafe only
for trusted content if embedded frames or HTML items are needed.

### Astro Starlight

Copy Markdown files into src/content/docs/ and fedwiki-flag.js into public/.
Extend the docs schema with json_url and slug strings.
Create a PageTitle override component:

~~~astro
---
const { entry } = Astro.locals.starlightRoute;
---
<h1 id="_top">
  <a class="fedwiki-flag" draggable="true" data-json={entry.data.json_url} data-slug={entry.data.slug}>
    <img src={new URL('favicon.png', entry.data.json_url).href} height="32" alt="" draggable="false" />
  </a> {entry.data.title}
</h1>
<script is:inline src="/fedwiki-flag.js" defer><\/script>
---
~~~

Register it under starlight.components.PageTitle.

### Eleventy

Put the Markdown files into Eleventy's input directory, excluding _fedwiki/.
Copy the script into public/ with passthrough copying.
Create _includes/fedwiki-flag.njk:

~~~njk
<h1><a class="fedwiki-flag" draggable="true" data-json="{{ json_url }}" data-slug="{{ slug }}"><img src="/favicon.png" height="32" alt="" draggable="false"></a> {{ title }}</h1>
~~~

Include it in your layout and load /fedwiki-flag.js.
