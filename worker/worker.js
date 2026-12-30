// Serves the classic FedWiki directory published on GitHub Pages.
const BASE = "https://hitchhikers-guide-to-the-galaxy.github.io/citizen-fish-static";

export default {
  async fetch(request) {
    const url = new URL(request.url);
    const cors = {
      "Access-Control-Allow-Origin": "*",
      "Access-Control-Allow-Methods": "GET, HEAD, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type, If-None-Match, If-Modified-Since",
    };
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
    if (request.method !== "GET" && request.method !== "HEAD") {
      return new Response("This wiki mirror is read-only.", { status: 405, headers: { ...cors, Allow: "GET, HEAD, OPTIONS" } });
    }

    let path;
    try { path = decodeURIComponent(url.pathname); }
    catch { return new Response("Bad request", { status: 400, headers: cors }); }

    const segments = path.split("/").filter(Boolean);
    if (segments.some(s => s === ".." || s === "." || s === "owner.json" || s.startsWith("."))) {
      return new Response("Not found", { status: 404, headers: cors });
    }

    if (path === "/") {
      return new Response(null, { status: 302, headers: { ...cors, Location: "/view/welcome-visitors" + url.search } });
    }

    let target = path;
    let type = null;
    let m;
    if (path === "/favicon.png" || path === "/favicon.ico") target = "/status/favicon.png";
    else if (path === "/system/sitemap.json") target = "/status/sitemap.json";
    else if (path === "/system/site-index.json") target = "/status/site-index.json";
    else if (path === "/system/factories.json") {
      return new Response(request.method === "HEAD" ? null : "[]", {
        headers: { ...cors, "Content-Type": "application/json; charset=utf-8" },
      });
    }
    else if (path === "/theme/style.css") target = "/theme/style.css";
    else if (path === "/dialog" || path === "/dialog/") target = "/dialog/index.html";
    else if ((m = path.match(/^\/([A-Za-z0-9_-]+)\.json$/))) {
      target = "/pages/" + m[1];
      type = "application/json; charset=utf-8";
    }
    else if (path === "/vercel.json") return new Response("Not found", { status: 404, headers: cors });
    else if ((m = path.match(/^\/([A-Za-z0-9_-]+)\.html$/))) {
      if (m[1] !== "index" && m[1] !== "index-of-pages") {
        const exists = await fetch(BASE + "/pages/" + m[1], { method: "HEAD" });
        if (exists.status === 404) return new Response("Page not found", { status: 404, headers: cors });
      }
      if (m[1] !== "index-of-pages") target = "/index.html";
    }
    else if (segments.length >= 2 && segments.length % 2 === 0 &&
             !["pages", "status", "assets", "plugins", "js", "style", "images"].includes(segments[0])) {
      target = "/index.html";
      if (segments[0] === "static") {
        // Optional pre-rendered pages: ? isn't needed; /static/ preserves the last segment.
        const last = segments[segments.length - 1].replace(/\.html$/, "");
        target = "/static/" + last + ".html";
      }
    }

    if (target.startsWith("/pages/") || target.startsWith("/status/") && target.endsWith(".json")) {
      type = "application/json; charset=utf-8";
    }

    const headers = new Headers();
    for (const h of ["accept", "accept-language", "range", "if-none-match", "if-modified-since"]) {
      if (request.headers.has(h)) headers.set(h, request.headers.get(h));
    }
    const upstream = BASE + target.split("/").map(encodeURIComponent).join("/") + url.search;
    const res = await fetch(upstream, { method: request.method, headers, redirect: "manual", cf: { cacheTtl: 60 } });
    const out = new Headers(res.headers);
    const loc = out.get("location");
    if (loc && loc.startsWith(BASE)) out.set("location", url.origin + loc.slice(BASE.length));
    out.delete("content-security-policy");
    for (const [k, v] of Object.entries(cors)) out.set(k, v);
    if (type && (res.ok || res.status === 304)) out.set("Content-Type", type);
    out.set("X-Content-Type-Options", "nosniff");
    return new Response(request.method === "HEAD" ? null : res.body, {
      status: res.status, statusText: res.statusText, headers: out,
    });
  },
};
