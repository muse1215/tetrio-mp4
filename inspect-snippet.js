/* tetrio-mp4 inspect: #downloadreplay_results click / network / download logger
   Paste into DevTools console on tetr.io page, then press the download button.
   Copy log: button in panel, or __dlInspectCopy() in console. */
(() => {
  if (window.__dlInspectInstalled) { console.log('[dl-inspect] already installed'); return; }
  window.__dlInspectInstalled = true;
  const logs = window.__dlInspectLog = [];
  const t0 = performance.now();
  const panel = document.createElement('div');
  panel.id = '__dl_inspect_panel';
  panel.style.cssText = 'position:fixed;right:12px;bottom:12px;z-index:2147483647;width:min(560px,92vw);max-height:55vh;display:flex;flex-direction:column;background:#111;color:#eee;border:1px solid #555;border-radius:8px;font:12px/1.5 monospace;box-shadow:0 4px 24px rgba(0,0,0,.6)';
  panel.innerHTML = '<div style="display:flex;gap:8px;align-items:center;padding:8px 10px;border-bottom:1px solid #444"><b style="flex:1">downloadreplay inspect</b><button id="__dl_copy">ログをコピー</button><button id="__dl_clear">消去</button><button id="__dl_close">閉じる</button></div><pre id="__dl_log" style="margin:0;padding:8px 10px;overflow:auto;white-space:pre-wrap;word-break:break-all"></pre>';
  document.body.appendChild(panel);
  const pre = panel.querySelector('#__dl_log');
  function log(kind, msg) {
    const line = `[+${((performance.now() - t0) / 1000).toFixed(3)}s] ${kind}: ${msg}`;
    logs.push(line);
    pre.textContent = logs.join('\n');
    pre.scrollTop = pre.scrollHeight;
    console.log('[dl-inspect]', line);
  }
  window.__dlInspectCopy = async () => {
    const text = logs.join('\n');
    try { await navigator.clipboard.writeText(text); log('copy', 'clipboard OK (' + text.length + ' chars)'); }
    catch (e) { console.log(text); log('copy', 'clipboard failed, printed to console: ' + e.message); }
    return text;
  };
  panel.querySelector('#__dl_copy').onclick = () => window.__dlInspectCopy();
  panel.querySelector('#__dl_clear').onclick = () => { logs.length = 0; pre.textContent = ''; };
  panel.querySelector('#__dl_close').onclick = () => { panel.remove(); };

  const desc = el => {
    if (!el || !el.tagName) return String(el);
    let s = el.tagName.toLowerCase();
    if (el.id) s += '#' + el.id;
    if (el.className && typeof el.className === 'string') s += '.' + el.className.trim().split(/\s+/).join('.');
    const txt = (el.textContent || '').trim().slice(0, 40);
    if (txt) s += ' "' + txt + '"';
    return s;
  };

  // click on target (capture, non-destructive: never preventDefault)
  document.addEventListener('click', e => {
    const hit = e.target.closest && e.target.closest('#downloadreplay_results');
    if (hit) log('click', '#downloadreplay_results pressed; target=' + desc(e.target) + ' button=' + e.button);
    const a = e.target.closest && e.target.closest('a');
    if (a) log('anchor-click', 'href=' + a.href + ' download=' + JSON.stringify(a.getAttribute('download')));
  }, true);

  // fetch
  const origFetch = window.fetch;
  window.fetch = async function (...args) {
    const req = args[0];
    const url = typeof req === 'string' ? req : req.url;
    const method = (args[1] && args[1].method) || (req && req.method) || 'GET';
    log('fetch', method + ' ' + url);
    try {
      const res = await origFetch.apply(this, args);
      log('fetch-res', res.status + ' ' + url + ' type=' + (res.headers.get('content-type') || '') + ' len=' + (res.headers.get('content-length') || '?'));
      return res;
    } catch (err) { log('fetch-err', url + ' ' + err.message); throw err; }
  };

  // XHR
  const XO = XMLHttpRequest.prototype.open, XS = XMLHttpRequest.prototype.send;
  XMLHttpRequest.prototype.open = function (method, url, ...rest) { this.__dl = method + ' ' + url; return XO.call(this, method, url, ...rest); };
  XMLHttpRequest.prototype.send = function (...args) {
    log('xhr', this.__dl || '(unknown)');
    this.addEventListener('loadend', () => log('xhr-res', this.status + ' ' + (this.__dl || '') + ' responseType=' + this.responseType + ' size=' + (this.response && this.response.size !== undefined ? this.response.size : (typeof this.responseText === 'string' ? this.responseText.length : '?'))));
    return XS.apply(this, args);
  };

  // Blob / object URL (download creation)
  const origCreate = URL.createObjectURL.bind(URL);
  URL.createObjectURL = function (obj) {
    const url = origCreate(obj);
    log('blob-url', url + ' type=' + (obj && obj.type) + ' size=' + (obj && obj.size));
    return url;
  };
  const origRevoke = URL.revokeObjectURL.bind(URL);
  URL.revokeObjectURL = function (url) { log('blob-revoke', url); return origRevoke(url); };

  // a[download] added to DOM
  new MutationObserver(muts => {
    for (const m of muts) for (const n of m.addedNodes) {
      if (n.nodeType !== 1) continue;
      const anchors = n.tagName === 'A' ? [n] : [...n.querySelectorAll('a')];
      for (const a of anchors) if (a.hasAttribute('download') || String(a.href).startsWith('blob:'))
        log('anchor-added', 'href=' + a.href + ' download=' + JSON.stringify(a.getAttribute('download')));
    }
  }).observe(document.documentElement, { childList: true, subtree: true });

  // sendBeacon
  if (navigator.sendBeacon) {
    const origBeacon = navigator.sendBeacon.bind(navigator);
    navigator.sendBeacon = (url, data) => { log('beacon', url + ' size=' + (data && data.size)); return origBeacon(url, data); };
  }

  const el = document.querySelector('#downloadreplay_results');
  log('ready', 'installed. #downloadreplay_results ' + (el ? 'found: ' + desc(el) : 'NOT found yet (will still log when pressed)'));
  log('ready', 'press the download button, then copy log with panel button or __dlInspectCopy()');
})();
