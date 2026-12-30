// Shared client-side renderer: every page shell loads its own <slug>.json.
(function () {
  'use strict';
  const main = document.querySelector('main[data-slug]');
  if (!main) return;
  const slug = main.dataset.slug;
  const sourceHost = main.dataset.source;
  const slugs = new Set();
  const abs = p => new URL(p, document.baseURI).href;

  function esc(v) {
    return String(v == null ? '' : v).replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#x27;');
  }
  function unescapeHTML(v) {
    const el = document.createElement('textarea');
    el.innerHTML = v;
    return el.value;
  }
  function asSlug(name) {
    return name.trim().toLowerCase().replace(/\s/g, '-').replace(/[^a-z0-9-]/g, '');
  }
  function safe(url) {
    const u = unescapeHTML(url).replace(/[\u0000-\u0020\u007f]/g, '');
    if (/^[a-z][a-z0-9+.-]*:/i.test(u) && !/^(https?:|mailto:)/i.test(u)) return '#';
    return url;
  }
  function localAsset(url) {
    if (!url) return '';
    const m = String(url).match(/^https?:\/\/([^/]+)(\/.*)$/);
    if (m && m[1] === sourceHost) url = m[2];
    return url.charAt(0) === '/' && url.charAt(1) !== '/' ? url.slice(1) : url;
  }
  function wikiLink(inner) {
    inner = unescapeHTML(inner);
    let target = inner, label = inner, site = null;
    if (inner.includes('|')) {
      const i = inner.indexOf('|');
      target = inner.slice(0, i).trim();
      label = inner.slice(i + 1).trim();
    }
    if (target.includes('/') && target.split('/')[0].includes('.')) {
      const i = target.indexOf('/');
      site = target.slice(0, i);
      target = target.slice(i + 1);
    }
    const s = asSlug(target);
    const text = esc(label);
    if (site) return '<a class="external" href="' + safe(esc('https://' + site + '/' + s + '.html')) + '">' + text + '</a>';
    if (slugs.has(s)) return '<a class="internal" href="' + esc(s) + '.html">' + text + '</a>';
    return '<a class="internal missing" href="' + esc(s) + '.html" title="Not in this snapshot">' + text + '</a>';
  }

  function inline(text) {
    const ph = [];
    const keep = s => { ph.push(s); return '\u0000' + (ph.length - 1) + '\u0000'; };
    let t = esc(text);
    t = t.replace(/\x60([^\x60]+)\x60/g, (_, c) => keep('<code>' + c + '</code>'));
    t = t.replace(/!\[([^\]]*)\]\(([^)\s]+)\)/g, (_, a, u) => keep('<img src="' + safe(localAsset(u)) + '" alt="' + a + '">'));
    t = t.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, a, u) => keep('<a href="' + safe(u) + '">' + a + '</a>'));
    t = t.replace(/\[(https?:\/\/[^\s\]]+)\s+([^\]]+)\]/g, (_, u, a) => keep('<a class="external" href="' + safe(u) + '">' + a + '</a>'));
    t = t.replace(/\[(https?:\/\/[^\s\]]+)\]/g, (_, u) => keep('<a class="external" href="' + safe(u) + '">' + u + '</a>'));
    t = t.replace(/\[\[([^\]]+)\]\]/g, (_, w) => keep(wikiLink(w)));
    t = t.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    t = t.replace(/\*([^*\n]+)\*/g, '<em>$1</em>');
    t = t.replace(/(^|[\s(])(https?:\/\/[^\s<]*[^\s<.,;:)])/g, '$1<a class="external" href="$2">$2</a>');
    return t.replace(/\u0000(\d+)\u0000/g, (_, i) => ph[Number(i)]);
  }

  const fence = '\x60\x60\x60';
  function markdown(text) {
    const lines = String(text || '').replace(/\r\n/g, '\n').split('\n');
    const out = [];
    let para = [], lst = null, quote = [], table = [], code = null;
    const flushPara = () => { if (para.length) { out.push('<p>' + para.map(inline).join('<br>\n') + '</p>'); para = []; } };
    const flushList = () => { if (lst) { out.push('<' + lst.tag + '>' + lst.items.map(x => '<li>' + inline(x) + '</li>').join('') + '</' + lst.tag + '>'); lst = null; } };
    const flushQuote = () => { if (quote.length) { out.push('<blockquote>' + quote.map(inline).join('<br>\n') + '</blockquote>'); quote = []; } };
    const flushTable = () => {
      if (!table.length) return;
      const rows = table.map(r => r.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map(c => c.trim()))
        .filter(r => !r.every(c => /^:?-{2,}:?$/.test(c)));
      if (rows.length) {
        out.push('<table><thead><tr>' + rows[0].map(c => '<th>' + inline(c) + '</th>').join('') + '</tr></thead><tbody>' +
          rows.slice(1).map(r => '<tr>' + r.map(c => '<td>' + inline(c) + '</td>').join('') + '</tr>').join('') + '</tbody></table>');
      }
      table = [];
    };
    const flush = () => { flushPara(); flushList(); flushQuote(); flushTable(); };
    const addList = (tag, item) => {
      flushPara(); flushQuote();
      if (!lst || lst.tag !== tag) { flushList(); lst = {tag, items: []}; }
      lst.items.push(item);
    };
    for (const line of lines) {
      if (code !== null) {
        if (line.trim().startsWith(fence)) { out.push('<pre><code>' + esc(code.join('\n')) + '</code></pre>'); code = null; }
        else code.push(line);
        continue;
      }
      if (line.trim().startsWith(fence)) { flush(); code = []; continue; }
      const s = line.trimEnd();
      let m;
      if (!s.trim()) { flush(); continue; }
      if ((m = s.match(/^(#{1,6})\s+(.*)$/))) {
        flush();
        const n = Math.min(m[1].length + 1, 6);
        out.push('<h' + n + '>' + inline(m[2].trim()) + '</h' + n + '>');
        continue;
      }
      if (/^\s*(-{3,}|\*{3,}|_{3,})\s*$/.test(s)) { flush(); out.push('<hr>'); continue; }
      if (s.trimStart().startsWith('|')) { flushPara(); flushList(); flushQuote(); table.push(s); continue; }
      flushTable();
      if ((m = s.match(/^\s*[-*+]\s+(.*)$/))) { addList('ul', m[1]); continue; }
      if ((m = s.match(/^\s*\d+[.)]\s+(.*)$/))) { addList('ol', m[1]); continue; }
      if (s.trimStart().startsWith('>')) { flushPara(); flushList(); quote.push(s.trimStart().slice(1).trim()); continue; }
      flushList(); flushQuote();
      para.push(s.trim());
    }
    if (code !== null) out.push('<pre><code>' + esc(code.join('\n')) + '</code></pre>');
    flush();
    return out.join('\n');
  }

  // Keep ordinary HTML items, while removing executable content.
  function setHTML(container, value) {
    const tpl = document.createElement('template');
    tpl.innerHTML = value;
    tpl.content.querySelectorAll('script, object, embed, base, meta, link').forEach(el => el.remove());
    tpl.content.querySelectorAll('*').forEach(el => {
      for (const attr of Array.from(el.attributes)) {
        const name = attr.name.toLowerCase();
        if (name.startsWith('on')) el.removeAttribute(attr.name);
        if (['href', 'src', 'action', 'xlink:href'].includes(name)) {
          const v = attr.value.replace(/[\u0000-\u0020\u007f]/g, '');
          if (/^[a-z][a-z0-9+.-]*:/i.test(v) && !/^(https?:|mailto:)$/i.test(v.split(':')[0] + ':')) el.removeAttribute(attr.name);
        }
      }
    });
    container.appendChild(tpl.content);
  }

  function renderItem(it) {
    const t = it.type || '';
    const text = typeof it.text === 'string' ? it.text : (it.text == null ? '' : String(it.text));
    if (t === 'paragraph') {
      const body = text.split('\n').filter(l => l.trim()).map(inline).join('<br>\n');
      return body ? '<p>' + body + '</p>' : '';
    }
    if (t === 'markdown') return markdown(text);
    if (t === 'html') {
      const d = document.createElement('div');
      setHTML(d, text);
      return '<div class="html-item">' + d.innerHTML + '</div>';
    }
    if (t === 'image') {
      const src = localAsset(it.url || it.source || '');
      const alt = text.trim() ? text.split('\n')[0].replace(/[\[\]]/g, '') : '';
      const cap = text.trim() ? '<figcaption>' + markdown(text) + '</figcaption>' : '';
      return '<figure class="image"><img src="' + safe(esc(src)) + '" alt="' + esc(alt) + '" loading="lazy">' + cap + '</figure>';
    }
    if (t === 'frame') {
      const lines = text.split('\n');
      const src = localAsset(lines[0].trim());
      let height = 400;
      lines.slice(1).forEach(l => { const m = l.match(/^\s*HEIGHT\s+(\d+)/); if (m) height = Number(m[1]); });
      const rest = lines.slice(1).filter(l => !/^\s*HEIGHT\s+\d+/.test(l)).join('\n');
      const cap = rest.trim() ? markdown(rest) : '';
      const u = safe(esc(src));
      return '<div class="frame"><iframe src="' + u + '" height="' + height + '" loading="lazy" title="Embedded frame"></iframe>' + cap +
        '<p class="small"><a href="' + u + '">Open embedded page</a></p></div>';
    }
    if (t === 'reference') {
      const site = it.site || '', s = it.slug || '', title = it.title || s;
      const external = site && site !== sourceHost;
      const href = external ? 'https://' + site + '/' + s + '.html' : s + '.html';
      let body = text;
      if (text.includes('—')) body = text.slice(text.indexOf('—') + 1).trim();
      return '<div class="reference"><a class="' + (external ? 'external' : 'internal') + '" href="' + safe(esc(href)) + '">' + esc(title) +
        '</a> <span class="site">' + esc(site) + '</span>' + (body ? '<p>' + inline(body) + '</p>' : '') + '</div>';
    }
    if (t === 'video') {
      const lines = text.split('\n');
      const m = lines[0].match(/^\s*YOUTUBE\s+([\w-]+)/);
      if (m) {
        const cap = lines.length > 1 ? markdown(lines.slice(1).join('\n')) : '';
        return '<div class="video"><iframe src="https://www.youtube-nocookie.com/embed/' + esc(m[1]) +
          '" height="360" loading="lazy" allowfullscreen title="YouTube video"></iframe>' + cap + '</div>';
      }
    }
    if (t === 'pagefold') return '<hr class="pagefold">';
    if (t === 'assets') {
      const folder = text.trim();
      return '<p class="assets"><span class="type">assets</span> Folder: <a href="' +
        safe(esc('http://' + sourceHost + '/assets/' + encodeURIComponent(folder) + '/')) + '"><code>assets/' + esc(folder) + '/</code></a></p>';
    }
    if (!text.trim()) return '';
    return '<div class="item other"><span class="type">' + esc(t) + '</span><pre>' + esc(text) + '</pre></div>';
  }

  function getJSON(url) {
    return fetch(url).then(r => {
      if (!r.ok) throw new Error(r.status + ' ' + r.statusText);
      return r.json();
    });
  }


  const sitemap = getJSON(abs('system/sitemap.json')).then(list => {
    list.forEach(p => slugs.add(p.slug));
  }).catch(() => {});
  Promise.all([getJSON(abs(slug + '.json')), sitemap]).then(function (results) {
    const page = results[0];
    const title = page.title || slug;
    document.title = title + ' · Citizen Fish (static)';
    main.querySelector('.title').textContent = title;
    const story = main.querySelector('.story');
    const items = page.story || [];
    story.textContent = '';
    for (const it of items) {
      const h = renderItem(it);
      if (!h) continue;
      const section = document.createElement('section');
      section.className = 'item-' + (it.type || 'unknown');
      if (it.id) section.id = 'item-' + it.id;
      section.innerHTML = h;
      story.appendChild(section);
    }
    main.dataset.rendered = 'true';

  }).catch(function (err) {
    const story = main.querySelector('.story');
    story.innerHTML = '<p>Could not load this page. <a href="' + esc(slug) + '.json">Open the page JSON</a>.</p>';
    console.error(err);
  });
})();
