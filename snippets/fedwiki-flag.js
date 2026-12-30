// Add a draggable Federated Wiki flag to any page.
// Markup: <a class="fedwiki-flag" draggable="true" data-json="https://host/slug.json"><img src="favicon.png"></a>
// Optional attributes: data-slug, data-html (URL to open when clicked).
(function () {
  'use strict';
  var style = document.createElement('style');
  style.textContent = '.fedwiki-flag{cursor:grab;text-decoration:none;margin-right:.15em;display:inline-block;line-height:0;vertical-align:middle}' +
    '.fedwiki-flag:active{cursor:grabbing}.fedwiki-flag img{height:32px;width:auto;vertical-align:middle}' +
    '.fedwiki-heading .title{vertical-align:middle}';
  document.head.appendChild(style);

  function setup(flag) {
    if (flag.dataset.fedwikiReady) return;
    var json = new URL(flag.getAttribute('data-json'), document.baseURI);
    var dir = json.pathname.slice(0, json.pathname.lastIndexOf('/') + 1);
    var slug = flag.getAttribute('data-slug') || decodeURIComponent(json.pathname.slice(dir.length).replace(/\.json$/, ''));
    var html = flag.getAttribute('data-html')
      ? new URL(flag.getAttribute('data-html'), document.baseURI).href
      : new URL(encodeURIComponent(slug) + '.html', json).href;
    // The same lineup URL used by fedwiki/wiki-client (lib/page.js, siteLineup).
    var path = slug === 'welcome-visitors' ? 'view/welcome-visitors' : 'view/welcome-visitors/view/' + slug;
    // FedWiki identifies a dropped page by host; it fetches /<slug>.json from that host.
    var wiki = json.origin + '/' + path;
    flag.href = wiki;
    flag.setAttribute('draggable', 'true');
    flag.dataset.site = json.host;
    flag.dataset.slug = slug;
    flag.dataset.fedwikiReady = 'true';
    flag.title = json.host + '\nDrag into a Federated Wiki to fork or reference this page';
    flag.addEventListener('dragstart', function (e) {
      var dt = e.dataTransfer;
      if (!dt) return;
      dt.effectAllowed = 'copyMove';
      // FedWiki reads only the first URI, which must be the /view/ lineup URL.
      dt.setData('text/uri-list', [wiki, json.href, html].join('\r\n'));
      dt.setData('text/plain', wiki);
    });
    flag.addEventListener('click', function (e) {
      e.preventDefault();
      window.location.href = html;
    });
  }
  function init() {
    Array.prototype.forEach.call(document.querySelectorAll('.fedwiki-flag[data-json]'), setup);
  }
  window.FedWikiFlag = { init: init };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
