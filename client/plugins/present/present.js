/* wiki-plugin-present - 1.2.2 - Sat, 14 Mar 2026 23:41:07 GMT */
(()=>{var l=t=>t.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/\*(.+?)\*/g,"<i>$1</i>"),p=t=>{let e=Math.floor(t/1e3),n=1.9,a="a minute ago";return e>n*60&&(a=`${Math.round(e/60)} minutes ago`),e>n*60*60&&(a=`${Math.round(e/3600)} hours ago`),e>n*24*60*60&&(a=`${Math.round(e/86400)} days ago`),e>n*24*60*60*7&&(a=`${Math.round(e/604800)} weeks ago`),e>n*24*60*60*30&&(a=`${Math.round(e/2592e3)} months ago`),e>n*24*60*60*365&&(a=`${Math.round(e/31536e3)} years ago`),a},f=t=>{if(!t)return"";let e=t.map(n=>n.date).filter(n=>typeof n=="number");return e.length===0?"":p(Date.now()-Math.max(...e))},w=(t,e)=>{if(t.closest(".page").hasClass("remote"))t.append(`
      <div style="background-color:#eee;padding:15px;">
        <center>
          ${l(e.text)}
          <p class=caption>Presence is only available when viewed on a page's home wiki.</p>
        <table width=100%></table>
      </div>
    `);else{t.append(`
      <div style="background-color:#eee;padding:15px;">
        <center>
          ${l(e.text)}
          <p class=caption>updating</p>
        <table width=100%></table>
      </div>
    `);let n=()=>{t.find(".caption").text(`updated ${p(Date.now()-t.start)}`)},a=o=>{let g=[],i=[80,"80","",null].includes(location.port)?"":`:${location.port}`;for(let r of o.roll){let s=wiki.neighborhood["#{row.site}#{sufix}"]?.sitemap;if(r.pages>0){let d=r.site.split(".")[0],c=`
            <img
            class=remote
            title=${r.site}${i}
            src=//${r.site}${i}/favicon.png
            data-site=${r.site}${i}
            data-slug=welcome-visitors>`;g.push(`
            <tr><td align=right>
              ${d} ${c}
            <td data-site=${r.site}${i}>
              ${r.pages} pages ${f(s)}`),wiki.neighborhoodObject.registerNeighbor(r.site+i)}}t.find("table").html(g.join(`
`)),t.find(".caption").text("just updated"),clearInterval(t.ticker),t.start=Date.now(),t.ticker=setInterval(n,6e4),$("body").on("new-neighbor-done",(r,s)=>{let d=t.find(` td[data-site="${s}"]`);if(!d.length>0)return;let c=wiki.neighborhood[s].sitemap;d.text(`${c.length} pages ${f(c)}`)})},h=o=>{t.find("p").html(o.responseJSON?.error||"server error")},u=()=>{fetch("/plugin/present/roll").then(o=>{if(!o.status)throw new Error(`HTTP error: ${o.status}`);return o.json()}).then(o=>{a(o)}).catch(o=>{h(o)})};u(),t.find(".caption").on("click",()=>u())}},b=(t,e)=>{t.dblclick(()=>{wiki.textEditor(t,e)})};typeof window<"u"&&(window.plugins.present={emit:w,bind:b});var k=typeof window>"u"?{expand:l,elapsed:p}:void 0;})();
//# sourceMappingURL=present.js.map
