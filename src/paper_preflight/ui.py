"""A small local web UI: `preflight ui` opens a page where you drop a PDF and see the findings.

The server only listens on 127.0.0.1 and uses the Python standard library. Files are written to a temporary
file for the duration of one check and deleted right after. Nothing is sent anywhere else, except reference
titles when the user ticks "check that every reference exists".
"""

from __future__ import annotations

import html
import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from . import __version__
from .api import run_check, venues
from .bookmarklet import DEMO_URL, RECEIVER, bookmarklet
from .loaders import LoadError

MAX_UPLOAD = 200 * 1024 * 1024  # 200 MB


class Handler(BaseHTTPRequestHandler):
    server_version = f"paper-preflight/{__version__}"

    def log_message(self, fmt, *args):  # keep the terminal quiet
        pass

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, render_page("server").encode(), "text/html; charset=utf-8")
        elif self.path == "/api/venues":
            self._json(200, venues())
        else:
            self._send(404, b"not found", "text/plain")

    def do_POST(self):
        if self.path != "/api/check":
            return self._send(404, b"not found", "text/plain")
        # Only accept requests from our own page, so other websites cannot post to this server.
        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin")
        if origin and origin not in (f"http://{host}",):
            return self._json(403, {"error": "cross-origin request refused"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0 or length > MAX_UPLOAD:
            return self._json(400, {"error": "empty or too large upload"})
        data = self.rfile.read(length)
        try:
            # Optional result files travel in front of the paper: X-Results-Length bytes of JSON, then the file.
            n = int(self.headers.get("X-Results-Length", "0") or 0)
            results = json.loads(data[:n]) if n else []
            data = data[n:]
            filename = unquote(self.headers.get("X-Filename", "paper.pdf"))
            options = json.loads(unquote(self.headers.get("X-Options", "{}")))
            options["results"] = results
            self._json(200, run_check(data, Path(filename).name, options))
        except (ValueError, KeyError, LoadError) as e:
            msg = e.args[0] if e.args else str(e)
            self._json(400, {"error": str(msg)})


def serve(port: int = 8765, open_browser: bool = True) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"paper-preflight UI running at {url}  (files stay on this computer; Ctrl+C to stop)")
    if open_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        server.server_close()


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>paper-preflight</title>
<style>
:root{--bg:#f7f7f5;--card:#fff;--fg:#1d1d1f;--muted:#6b6b70;--line:#e3e3e0;--accent:#2b59c3;--onaccent:#fff;
--err:#c4314b;--errbg:#fdecef;--warn:#a35f00;--warnbg:#fff4e0;--info:#2b59c3;--infobg:#eaf0fd;--ok:#1d7a46;--okbg:#e6f5ec}
@media (prefers-color-scheme:dark){:root{--bg:#141416;--card:#1d1d20;--fg:#ececee;--muted:#9a9aa2;--line:#2e2e33;
--accent:#7fa2ff;--onaccent:#0d1430;--err:#ff7b8d;--errbg:#3a1d23;--warn:#ffb54d;--warnbg:#382a14;--info:#7fa2ff;--infobg:#1c2440;--ok:#5fd18f;--okbg:#16301f}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
main{max-width:860px;margin:0 auto;padding:32px 16px 64px}
h1{font-size:22px;margin:0 0 4px}
.sub{color:var(--muted);margin:0 0 24px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:20px;margin-bottom:16px}
#drop{border:2px dashed var(--line);border-radius:12px;padding:36px 16px;text-align:center;cursor:pointer;transition:.15s}
#drop.hover{border-color:var(--accent);background:var(--infobg)}
#drop strong{display:block;font-size:16px;margin-bottom:4px}
#drop span{color:var(--muted);font-size:13px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:16px}
@media (max-width:600px){.grid{grid-template-columns:1fr}}
label{display:block;font-size:13px;color:var(--muted);margin-bottom:4px}
input[type=file]{padding:6px}
.check{display:flex;gap:8px;align-items:flex-start;font-size:14px;color:var(--fg)}
.check input{width:auto;margin-top:4px}
.check small{display:block;color:var(--muted);font-size:12px}
select,input{width:100%;padding:8px 10px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--fg);font:inherit}
.full{grid-column:1/-1}
.combo{position:relative}
.combo input{padding-right:34px}
.combo .clear{position:absolute;right:6px;top:27px;margin:0;padding:2px 8px;background:none;color:var(--muted);font-size:18px;line-height:1}
.combo ul{position:absolute;z-index:10;left:0;right:0;top:100%;margin:4px 0 0;padding:4px;list-style:none;max-height:340px;overflow:auto;
background:var(--card);border:1px solid var(--line);border-radius:8px;box-shadow:0 8px 24px rgba(0,0,0,.12)}
.combo li{padding:6px 8px;border-radius:6px;cursor:pointer}
.combo li[aria-selected="true"]{background:var(--infobg)}
.combo li.group{cursor:default;font-size:12px;font-weight:600;color:var(--muted);padding:8px 8px 2px}
.combo li .meta{display:block;font-size:12px;color:var(--muted)}
.combo li mark{background:none;color:var(--accent);font-weight:700}
.tag{font-size:11px;padding:1px 6px;border-radius:999px;margin-left:6px;vertical-align:1px}
#venueInfo{margin-top:6px}
button{margin-top:16px;padding:10px 18px;border:0;border-radius:8px;background:var(--accent);color:var(--onaccent);font:inherit;font-weight:600;cursor:pointer}
button:disabled{opacity:.5;cursor:default}
.summary{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:12px}
.pill{padding:3px 10px;border-radius:999px;font-size:13px;font-weight:600}
.error{color:var(--err);background:var(--errbg)}.warning{color:var(--warn);background:var(--warnbg)}
.info{color:var(--info);background:var(--infobg)}.ok{color:var(--ok);background:var(--okbg)}
.f{border-top:1px solid var(--line);padding:12px 0}
.f:first-of-type{border-top:0}
.head{display:flex;gap:8px;align-items:baseline;flex-wrap:wrap}
.rule{font-family:ui-monospace,Menlo,monospace;font-size:12px;color:var(--muted)}
.loc{font-size:12px;color:var(--muted)}
.msg{font-weight:600;word-break:break-word}
.snip{margin:6px 0 0;padding:6px 10px;border-left:3px solid var(--line);color:var(--muted);font-size:13px;word-break:break-word}
.hint{margin-top:6px;font-size:13px}
.err-box{color:var(--err)}
details.nt summary{cursor:pointer;font-weight:600}
.nt table{width:100%;border-collapse:collapse;margin-top:10px;font-size:13px}
.nt th,.nt td{text-align:left;padding:5px 8px;border-top:1px solid var(--line);vertical-align:top}
.nt th{color:var(--muted);font-weight:600}
.nt code{font-family:ui-monospace,Menlo,monospace;font-size:12px}
.nt .none{color:var(--muted)}
.nt button{margin-top:10px;padding:6px 12px;font-size:13px}
.score .scorehead{display:flex;gap:18px;align-items:center}
.score .big{font-size:44px;font-weight:800;line-height:1;padding:10px 14px;border-radius:12px;font-variant-numeric:tabular-nums}
.score .big small{font-size:14px;font-weight:600;opacity:.8}
.score .verdict{display:inline-block;font-size:18px;font-weight:700;background:none}
.score ul{margin:6px 0 0;padding-left:18px}
.score .ded{list-style:none;padding-left:0}
.score .ded li{padding:3px 0 3px 45px;text-indent:-45px}
.score .minus{display:inline-block;min-width:40px;text-indent:0;font-weight:700;color:var(--err);font-variant-numeric:tabular-nums}
.score h3{font-size:15px;margin:18px 0 2px}
.score .cov{list-style:none;padding-left:0}
.score .cov li{padding:3px 0 3px 23px;text-indent:-23px}
.score .st{display:inline-block;width:18px;text-indent:0;text-align:center;font-weight:700;background:none}
.score .st.muted{color:var(--muted)}
.score .actions{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0 6px}
.score .actions button{margin-top:0}
button.secondary{background:var(--infobg);color:var(--accent)}
.score .preview summary{cursor:pointer;color:var(--muted);font-size:13px}
.score pre{max-height:360px;overflow:auto;white-space:pre-wrap;word-break:break-word;background:var(--bg);border:1px solid var(--line);
border-radius:8px;padding:10px;font:12px/1.5 ui-monospace,Menlo,monospace}
a{color:var(--accent)}
footer{color:var(--muted);font-size:12px;text-align:center;margin-top:24px}
.bm{display:inline-block;margin:4px 0;padding:6px 12px;border-radius:8px;background:var(--infobg);border:1px dashed var(--accent);
text-decoration:none;font-weight:600;cursor:grab}
.overleaf p{margin:0 0 6px}
</style>
</head>
<body>
<main>
  <h1>paper-preflight</h1>
  <p class="sub">{{SUBTITLE}}</p>

  <div class="card">
    <div id="drop" tabindex="0" role="button" aria-label="Choose a PDF">
      <strong id="dropTitle">Drop your paper here</strong>
      <span id="dropSub">or click to choose a file: a .pdf, a single .tex or .bib, or a .zip of your LaTeX project (for notation and citation checks)</span>
      <input id="file" type="file" accept=".pdf,.tex,.zip,.bib" hidden>
    </div>
    <div class="grid">
      <div class="combo">
        <label for="venue">Venue</label>
        <input id="venue" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="venueList"
          autocomplete="off" spellcheck="false" placeholder="Type to search: iclr, acl, robotics…">
        <button type="button" class="clear" id="venueClear" aria-label="Clear venue" hidden>×</button>
        <ul id="venueList" role="listbox" aria-label="Venues" hidden></ul>
        <div id="venueInfo" class="loc"></div>
      </div>
      <div>
        <label for="maxPages">Or a custom page limit</label>
        <input id="maxPages" type="number" min="1" placeholder="e.g. 9">
      </div>
      <div class="full">
        <label for="identity">Your names, affiliations, handles (optional). The whole paper is searched for them, and the names are used to count self-citations. The author block on page 1 is checked without them.</label>
        <input id="identity" placeholder="Jane Doe, Example University, janedoe">
      </div>
      <div class="full">
        <label for="allow">Links that are not yours (comma-separated, optional)</label>
        <input id="allow" placeholder="github.com/pytorch/">
      </div>
      <div class="full">
        <label for="resultFiles">Result files for <code>\pfnum</code> numbers in a .tex (optional: JSON, JSONL, CSV, TensorBoard event files)</label>
        <input id="resultFiles" type="file" multiple>
      </div>
      <div class="full">
        <label class="check"><input id="online" type="checkbox">
          <span>Check references online: that each one exists, that none was retracted, and which related papers you may have missed
          <small>{{ONLINE_NOTE}}</small></span></label>
      </div>
    </div>
    <button id="run" disabled>Check paper</button>
  </div>

{{EXTRA}}
  <div id="status" class="loc" role="status"></div>
  <div id="results"></div>
  <footer>{{FOOTER}}</footer>
</main>
{{BACKEND}}
<script>
const $ = s => document.querySelector(s);
const store = {get(k){try{return localStorage.getItem(k)}catch(e){return null}}, set(k,v){try{localStorage.setItem(k,v)}catch(e){}}};
let file = null;

// Venue picker: a search box with a list underneath. Type part of a name, alias, full name or field.
let venues = [], venueKey = '', active = -1, shown = [];
const FIELD_NAMES = {ml: 'Machine learning', nlp: 'Natural language processing', cv: 'Computer vision', ai: 'Artificial intelligence',
  robotics: 'Robotics', speech: 'Speech and signal processing', 'data-mining': 'Data mining', ir: 'Information retrieval and the web',
  databases: 'Databases', systems: 'Systems', networking: 'Networking', security: 'Security and privacy', se: 'Software engineering',
  hci: 'Human-computer interaction', graphics: 'Graphics', theory: 'Theory', medical: 'Medical imaging'};
const norm = s => s.toLowerCase().trim().replace(/[\s_]+/g, '-').replace(/-?(19|20)\d\d(?=$|-)/g, '').replace(/^-+|-+$/g, '');

function similar(a, b) {  // share of characters in common order, like difflib's ratio
  const m = Array(b.length + 1).fill(0);
  for (const ca of a) { let prev = 0; for (let j = 1; j <= b.length; j++) { const t = m[j]; m[j] = ca === b[j - 1] ? prev + 1 : Math.max(m[j], m[j - 1]); prev = t; } }
  return 2 * m[b.length] / (a.length + b.length || 1);
}
function searchVenues(query) {
  const q = norm(query);
  if (!q) return venues.slice();
  const terms = q.split('-').filter(Boolean), phrase = terms.join(' ');
  const out = [];
  for (const v of venues) {
    const names = [v.key, ...v.aliases], words = [...names, v.name.toLowerCase(), v.full_name.toLowerCase()].join(' ');
    const hay = words + ' ' + v.fields.join(' ') + ' ' + v.fields.map(f => (FIELD_NAMES[f] || '').toLowerCase()).join(' ');
    let score = 0;
    if (names.includes(q)) score = 100;
    else if (names.some(n => n.startsWith(q)) || v.name.toLowerCase().startsWith(phrase)) score = 80;
    else if (words.includes(phrase)) score = 70;
    else if (terms.every(t => hay.includes(t))) score = terms.some(t => words.includes(t)) ? 60 : 40;
    else { const c = Math.max(...[...names, v.name.toLowerCase()].map(n => similar(q, n))); if (c >= 0.75) score = c * 30; }
    if (score) out.push([score, v]);
  }
  return out.sort((a, b) => b[0] - a[0] || a[1].name.localeCompare(b[1].name)).map(x => x[1]);
}
function highlight(text, query) {
  const t = esc(text), terms = norm(query).split('-').filter(x => x.length > 1);
  if (!terms.length) return t;
  return t.replace(new RegExp('(' + terms.map(x => x.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|') + ')', 'gi'), '<mark>$1</mark>');
}
function venueRow(v, i, q) {
  const tags = (v.verified ? '' : '<span class="tag warning">unverified</span>') + (v.review === 'double-blind' ? '' : `<span class="tag info">${esc(v.review)}</span>`);
  return `<li role="option" id="vopt${i}" data-i="${i}" aria-selected="${i === active}">${highlight(v.label, q)}${tags}
    <span class="meta">${highlight(v.full_name, q)}${v.aliases.length ? ' · also ' + highlight(v.aliases.join(', '), q) : ''}</span></li>`;
}
function renderList() {
  const q = $('#venue').value, list = $('#venueList');
  shown = searchVenues(q);
  let html = '', i = 0, lastGroup = null;
  if (!q.trim()) html += `<li class="group">${venues.length} venues · type to filter</li>`;
  for (const v of shown) {
    const group = q.trim() ? null : (FIELD_NAMES[v.fields[0]] || v.fields[0]);
    if (group !== lastGroup && group) html += `<li class="group">${esc(group)}</li>`;
    lastGroup = group; html += venueRow(v, i++, q);
  }
  if (!shown.length) html = `<li class="group">No venue matches “${esc(q)}”. Use a custom page limit instead.</li>`;
  list.innerHTML = html;
}
function sortForBrowsing() {
  const order = Object.keys(FIELD_NAMES);
  venues.sort((a, b) => order.indexOf(a.fields[0]) - order.indexOf(b.fields[0]) || a.name.localeCompare(b.name));
}
function openList() { active = -1; renderList(); $('#venueList').hidden = false; $('#venue').setAttribute('aria-expanded', 'true'); }
function closeList() { $('#venueList').hidden = true; $('#venue').setAttribute('aria-expanded', 'false'); $('#venue').removeAttribute('aria-activedescendant'); }
function setActive(i) {
  active = Math.max(-1, Math.min(i, shown.length - 1));
  for (const li of $('#venueList').querySelectorAll('li[role=option]')) li.setAttribute('aria-selected', String(+li.dataset.i === active));
  const el = document.getElementById('vopt' + active);
  if (el) { el.scrollIntoView({block: 'nearest'}); $('#venue').setAttribute('aria-activedescendant', el.id); }
}
function chooseVenue(v) {
  const changed = (v ? v.key : '') !== venueKey;
  venueKey = v ? v.key : '';
  $('#venue').value = v ? v.label : '';
  $('#venueClear').hidden = !v;
  closeList();
  showVenueInfo(v);
  store.set('pf.venue', venueKey);
  if (changed && file) check();
}
function showVenueInfo(v) {
  const box = $('#venueInfo');
  if (!v) { box.innerHTML = 'No venue picked: page limits are not checked.'; return; }
  const status = v.verified ? `checked against the <a href="${esc(v.source)}" target="_blank" rel="noopener">official call</a> on ${esc(v.checked)}`
    : `<strong>unverified</strong>; please check the <a href="${esc(v.source)}" target="_blank" rel="noopener">official call</a>`;
  const review = v.review === 'single-blind' ? 'Single-blind review: anonymity checks are skipped.' : `Review: ${esc(v.review)}.`;
  box.innerHTML = `${review} Rules ${status}.${v.notes ? '<br>' + esc(v.notes) : ''}`;
}
const venueInput = $('#venue');
venueInput.addEventListener('focus', () => { venueInput.select(); openList(); });
venueInput.addEventListener('input', () => { venueKey = ''; $('#venueClear').hidden = !venueInput.value; openList(); if (shown.length) setActive(0); });
venueInput.addEventListener('keydown', e => {
  const open = !$('#venueList').hidden;
  if (e.key === 'ArrowDown') { e.preventDefault(); if (!open) openList(); setActive(active + 1); }
  else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(active - 1); }
  else if (e.key === 'Enter' && open) { e.preventDefault(); if (shown[active]) chooseVenue(shown[active]); else if (shown.length === 1) chooseVenue(shown[0]); }
  else if (e.key === 'Escape') { closeList(); }
});
venueInput.addEventListener('blur', () => setTimeout(() => {
  closeList();
  const v = venues.find(x => x.key === venueKey);
  if (v) venueInput.value = v.label;
  else if (venueInput.value.trim()) {
    const hits = searchVenues(venueInput.value), q = norm(venueInput.value);
    chooseVenue(hits[0] && (hits.length === 1 || [hits[0].key, ...hits[0].aliases].includes(q)) ? hits[0] : null);
  }
  else chooseVenue(null);
}, 150));
$('#venueList').addEventListener('mousedown', e => {
  const li = e.target.closest('li[role=option]');
  if (li) { e.preventDefault(); chooseVenue(shown[+li.dataset.i]); }
});
$('#venueClear').addEventListener('click', () => { chooseVenue(null); venueInput.focus(); });

backend.venues().catch(e => { $('#status').textContent = e.message; return []; }).then(vs => {
  venues = vs; sortForBrowsing();
  venueInput.placeholder = `Type to search ${venues.length} venues: iclr, acl, robotics…`;
  const saved = venues.find(v => v.key === store.get('pf.venue'));
  chooseVenue(saved || null);
});
$('#identity').value = store.get('pf.identity') || '';
$('#allow').value = store.get('pf.allow') || '';
$('#online').checked = store.get('pf.online') === '1';

function pick(f) {
  if (!f) return;
  file = f;
  $('#dropTitle').textContent = f.name;
  $('#dropSub').textContent = (f.size / 1024 / 1024).toFixed(2) + ' MB · click to choose another file';
  $('#run').disabled = false;
  check();
}
const drop = $('#drop');
drop.addEventListener('click', () => $('#file').click());
drop.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') $('#file').click(); });
$('#file').addEventListener('change', e => pick(e.target.files[0]));
['dragenter','dragover'].forEach(t => drop.addEventListener(t, e => { e.preventDefault(); drop.classList.add('hover'); }));
['dragleave','drop'].forEach(t => drop.addEventListener(t, e => { e.preventDefault(); drop.classList.remove('hover'); }));
drop.addEventListener('drop', e => pick(e.dataTransfer.files[0]));
$('#run').addEventListener('click', check);

const split = s => s.split(',').map(x => x.trim()).filter(Boolean);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

async function check() {
  if (!file) return;
  store.set('pf.identity', $('#identity').value); store.set('pf.allow', $('#allow').value);
  store.set('pf.online', $('#online').checked ? '1' : '0');
  const options = {venue: venueKey, max_pages: $('#maxPages').value || null,
                   identity: split($('#identity').value), allow_urls: split($('#allow').value),
                   results: await readResults(), online: $('#online').checked};
  $('#run').disabled = true; $('#run').textContent = 'Checking…';
  if (options.online) $('#status').textContent = 'Looking up references online. This takes about a second per reference.';
  try {
    const data = await backend.check(file, options);
    render(data);
    if (options.online && backend.citations) {
      const extra = await backend.citations(file, step => {
        $('#status').textContent = step.step === 'lookup'
          ? `Looking up references online: ${step.progress[0]} of ${step.progress[1]} (${step.label})`
          : step.step === 'retractions' ? 'Checking the references for retractions…' : 'Looking for related work you may have missed…';
      });
      render(await backend.merge(data, extra));
    }
    $('#status').textContent = '';
  } catch (e) {
    $('#status').textContent = '';
    $('#results').innerHTML = `<div class="card err-box">${esc(e.message)}</div>`;
  } finally {
    $('#run').disabled = false; $('#run').textContent = 'Check again';
  }
}

async function readResults() {
  const out = [];
  for (const f of $('#resultFiles').files) {
    const bytes = new Uint8Array(await f.arrayBuffer());
    let bin = ''; for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    out.push({name: f.name, b64: btoa(bin)});
  }
  return out;
}
$('#resultFiles').addEventListener('change', () => { if (file) check(); });

function render(data) {
  const n = s => data.findings.filter(f => f.severity === s).length;
  const [e, w] = [n('error'), n('warning')];
  let html = renderScore(data) + `<div class="card"><div class="summary">`;
  if (!e && !w) html += `<span class="pill ok">No problems found</span>`;
  if (e) html += `<span class="pill error">${e} error${e > 1 ? 's' : ''}</span>`;
  if (w) html += `<span class="pill warning">${w} warning${w > 1 ? 's' : ''}</span>`;
  html += `<span class="loc">${esc(data.file)}${data.venue ? ' · ' + esc(data.venue) : ''}</span></div>`;
  for (const f of data.findings) {
    html += `<div class="f"><div class="head"><span class="pill ${f.severity}">${f.severity}</span>
      <span class="msg">${esc(f.message)}</span></div>
      <div class="head"><span class="rule">${esc(f.rule)}</span><span class="loc">${esc(f.location)}</span></div>
      ${f.snippet ? (/^https:\/\/[^\s"]+$/.test(f.snippet)
        ? `<div class="snip"><a href="${esc(f.snippet)}" target="_blank" rel="noopener">${esc(f.snippet)}</a></div>`
        : `<div class="snip">${esc(f.snippet)}</div>`) : ''}
      ${f.hint ? `<div class="hint">💡 ${esc(f.hint)}</div>` : ''}</div>`;
  }
  if (!data.venue) html += `<p class="loc">Pick a venue to also check the page limit.</p>`;
  if ((data.skipped || []).includes('anonymity')) html += `<p class="loc">${esc(data.venue_info.name)} is single-blind, so anonymity checks were skipped.</p>`;
  if (data.venue_info && !data.venue_info.verified) html += `<p class="loc">The ${esc(data.venue_info.name)} rules here are unverified. Check them against <a href="${esc(data.venue_info.source)}" target="_blank" rel="noopener">the official call</a>.</p>`;
  html += `</div>`;
  html += renderNotation(data.notation);
  $('#results').innerHTML = html;
  wireReport(data);
  const copy = $('#copyNotation');
  if (copy) copy.addEventListener('click', () => {
    navigator.clipboard.writeText(data.notation.latex).then(() => { copy.textContent = 'Copied'; });
  });
}

// The report on the page: score, verdict, every rule that cost points, what was not checked, and buttons that copy
// the whole report (findings included) as Markdown, optionally with a request in front for pasting into an AI chat.
const VERDICT_CLASS = {ready: 'ok', almost: 'info', 'needs-work': 'warning', 'not-ready': 'error'};
const STATUS = {checked: ['✓', 'ok', 'Checked'], partial: ['!', 'warning', 'Partly checked'], 'not-checked': ['–', 'muted', 'Not checked']};
function renderScore(data) {
  const rd = data.readiness;
  if (!rd) return '';
  const cls = VERDICT_CLASS[rd.verdict];
  let rows = '';
  for (const d of rd.deductions) {
    rows += `<li><span class="minus">−${d.points}</span> ${esc(d.title)} <span class="rule">${esc(d.rule)}</span>${d.count > 1 ? ` <span class="loc">×${d.count}</span>` : ''}</li>`;
  }
  const cov = (data.coverage || []).map(c => { const [icon, k, word] = STATUS[c.status];
    return `<li><span class="st ${k}">${icon}</span> <strong>${esc(c.label)}</strong> <span class="loc">${word}${c.note ? ': ' + esc(c.note) : ''}</span></li>`; }).join('');
  return `<div class="card score"><div class="scorehead">
      <div class="big ${cls}" aria-label="Readiness score ${rd.score} out of 100">${rd.score}<small>/100</small></div>
      <div><div class="verdict ${cls}">${esc(rd.label)}</div><div>${esc(rd.summary)}</div></div></div>
    <h3>What lowers the score</h3>
    ${rows ? `<div class="loc">Biggest first. Fixing a row gives its points back.</div><ul class="ded">${rows}</ul>` : '<div class="loc">Nothing. Every check that ran came back clean.</div>'}
    ${cov ? `<h3>What was checked</h3><div class="loc">The score only covers what was checked.</div><ul class="cov">${cov}</ul>` : ''}
    <h3>Use the report elsewhere</h3>
    <div class="loc">The whole report as text: score, every finding with its location and fix. “Copy for AI” adds a short request in front, so you can paste it into ChatGPT, Claude or Gemini and ask for the fixes.</div>
    <div class="actions">
      <button id="copyAI" type="button">Copy for AI</button>
      <button id="copyMd" type="button" class="secondary">Copy as Markdown</button>
      <button id="downloadMd" type="button" class="secondary">Download .md</button>
    </div>
    <details class="preview"><summary>Show the text that gets copied</summary><pre id="reportText">${esc(data.report_markdown || '')}</pre></details>
    <div class="loc">The report quotes your paper. Only paste it where you are fine sharing the paper's text.</div></div>`;
}
function wireReport(data) {
  const flash = (btn, text) => { const old = btn.textContent; btn.textContent = text; setTimeout(() => { btn.textContent = old; }, 1600); };
  const copy = (btn, text) => navigator.clipboard.writeText(text).then(() => flash(btn, 'Copied'), () => {
    const pre = $('#reportText'); pre.parentElement.open = true;
    const range = document.createRange(); range.selectNodeContents(pre);
    const sel = getSelection(); sel.removeAllRanges(); sel.addRange(range);
    flash(btn, 'Press Ctrl+C / ⌘C');
  });
  const ai = $('#copyAI'), md = $('#copyMd'), dl = $('#downloadMd');
  if (ai) ai.addEventListener('click', () => copy(ai, data.report_ai));
  if (md) md.addEventListener('click', () => copy(md, data.report_markdown));
  if (dl) dl.addEventListener('click', () => {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([data.report_markdown], {type: 'text/markdown'}));
    a.download = data.file.replace(/\.[^.]+$/, '') + '-preflight-report.md';
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  });
}

function renderNotation(nt) {
  if (!nt || !nt.rows.length) return '';
  let rows = '';
  for (const r of nt.rows) {
    rows += `<tr><td><code>${esc(r.symbol)}</code></td><td>${r.meaning ? esc(r.meaning) : '<span class="none">not found in the text</span>'}</td>
      <td class="loc">${esc(r.defined_at)}</td><td class="loc">${r.uses}</td></tr>`;
  }
  return `<div class="card nt"><details><summary>Notation table: ${nt.rows.length} symbols found in the LaTeX source</summary>
    <p class="loc">Each symbol with the meaning read from the sentence that introduces it. Check the meanings before you paste the table into your paper or thesis.</p>
    <table><thead><tr><th>Symbol (LaTeX)</th><th>Meaning</th><th>Defined at</th><th>Uses</th></tr></thead><tbody>${rows}</tbody></table>
    <button id="copyNotation" type="button">Copy as a LaTeX table</button></details></div>`;
}
</script>
</body>
</html>
"""


SERVER_BACKEND = """<script>
const backend = {
  venues: () => fetch('/api/venues').then(r => r.json()),
  async check(file, options) {
    const {results, ...rest} = options;
    const head = new TextEncoder().encode(results && results.length ? JSON.stringify(results) : '');
    const r = await fetch('/api/check', {method: 'POST', body: new Blob([head, file]),
      headers: {'X-Filename': encodeURIComponent(file.name), 'X-Options': encodeURIComponent(JSON.stringify(rest)),
                'X-Results-Length': String(head.length)}});
    const data = await r.json();
    if (!r.ok) throw new Error(data.error || 'check failed');
    return data;
  },
};
</script>"""

# Runs the same Python package inside the browser with Pyodide. py.zip holds paper_preflight and pypdf.
PYODIDE_BACKEND = """<script>
const PYODIDE_URL = "{{PYODIDE_URL}}";
let booting = null;
function boot() {
  if (!booting) booting = (async () => {
    const status = document.getElementById('status');
    status.textContent = 'Loading the checker into your browser. The first visit downloads about 10 MB; your file is never uploaded.';
    await new Promise((ok, fail) => {
      const s = document.createElement('script'); s.src = PYODIDE_URL + 'pyodide.js'; s.onload = ok;
      s.onerror = () => fail(new Error('Could not load Pyodide from ' + PYODIDE_URL)); document.head.appendChild(s);
    });
    const py = await loadPyodide({indexURL: PYODIDE_URL});
    const zip = await fetch('py.zip');
    if (!zip.ok) throw new Error('Could not load py.zip');
    py.unpackArchive(await zip.arrayBuffer(), 'zip', {extractDir: '/home/pyodide/pylib'});
    py.runPython("import sys; sys.path.insert(0, '/home/pyodide/pylib'); from paper_preflight import api");
    status.textContent = '';
    return py;
  })();
  return booting;
}
function pyError(e) {
  const lines = String(e.message || e).trim().split('\\n');
  return new Error(lines[lines.length - 1].replace(/^\\w+(Error|Exception): /, ''));
}
document.addEventListener('click', async e => {
  if (e.target.id !== 'sample') return;
  e.preventDefault();
  const r = await fetch('leaky-paper.pdf');
  if (r.ok) pick(new File([await r.blob()], 'leaky-paper.pdf', {type: 'application/pdf'}));
});
const backend = {
  async venues() {
    const py = await boot();
    return JSON.parse(py.runPython('import json; json.dumps(api.venues())'));
  },
  async check(file, options) {
    const py = await boot();
    const path = '/tmp/upload-' + Date.now();
    py.FS.writeFile(path, new Uint8Array(await file.arrayBuffer()));
    const fn = py.globals.get('api').check_file_json;
    try { return JSON.parse(fn(path, file.name, JSON.stringify(options))); }
    catch (e) { throw pyError(e); }
    finally { fn.destroy(); }
  },
  async merge(data, extra) {
    const py = await boot();
    const fn = py.globals.get('api').add_citation_findings_json;
    try { return JSON.parse(fn(JSON.stringify(data), JSON.stringify(extra))); }
    finally { fn.destroy(); }
  },
  // Only reference titles leave the browser: Python decides what to ask, JavaScript fetches it.
  async citations(file, progress) {
    const py = await boot();
    const path = '/tmp/cite-' + Date.now();
    py.FS.writeFile(path, new Uint8Array(await file.arrayBuffer()));
    const make = py.globals.get('api').citation_session;
    let sess;
    try { sess = make(path, file.name); }
    catch (e) { throw pyError(e); }
    finally { make.destroy(); py.FS.unlink(path); }
    const last = {};
    const sleep = ms => new Promise(r => setTimeout(r, ms));
    try {
      for (;;) {
        const step = JSON.parse(sess.next());
        if (step.done) return step.findings;
        progress(step);
        let status = 0, body = '';
        for (let attempt = 0; attempt < 2; attempt++) {
          const wait = (last[step.source] || 0) + step.interval * 1000 - Date.now();
          if (wait > 0) await sleep(wait);
          last[step.source] = Date.now();
          try { const r = await fetch(step.url, {headers: step.headers}); status = r.status; body = await r.text(); }
          catch (e) { status = 0; body = ''; }  // offline, blocked, or a 429 sent without CORS headers
          // Semantic Scholar's keyless pool often refuses; the other sources are worth a second try
          if (status !== 429 && (status !== 0 || step.source === 'Semantic Scholar')) break;
          await sleep(3000);
        }
        sess.feed(status, body);
      }
    } finally { sess.destroy(); }
  },
};
</script>"""


ONLINE_NOTE_SERVER = (
    "Sends each reference's title and authors to Crossref, DBLP, Semantic Scholar, OpenAlex and arXiv, then the "
    "identifiers of the references found to Crossref (retractions) and OpenAlex (related work). "
    "The paper itself stays on this computer. Answers are cached for a month."
)
ONLINE_NOTE_BROWSER = (
    "Your browser sends each reference's title and authors to Crossref, Semantic Scholar, OpenAlex and doi.org, then "
    "the identifiers of the references found to Crossref (retractions) and OpenAlex (related work). "
    "The paper itself is never uploaded. The command line also searches DBLP and arXiv."
)


OVERLEAF_CARD = """<div class="card overleaf">
    <p><strong>Writing in Overleaf?</strong> Drag this button to your bookmarks bar:
      <a class="bm" href="{{BOOKMARKLET}}" title="Drag me to your bookmarks bar"
        onclick="event.preventDefault(); alert('Drag this button to your bookmarks bar, then click the bookmark while a project is open in Overleaf.')">Check with paper-preflight</a></p>
    <p class="loc">Then open your project in Overleaf and click the bookmark. It downloads the project source with your
      Overleaf login, the same as Menu &gt; Download &gt; Source, and passes it to this page, which checks it in your browser.
      Nothing goes to any other server. Works on free plans. <a href="https://github.com/longvandt/paper-preflight/blob/main/docs/INTEGRATIONS.md#overleaf">More ways to use it with Overleaf</a></p>
  </div>"""


def render_page(mode: str, pyodide_url: str = "", site_url: str = DEMO_URL) -> str:
    if mode == "server":
        return (
            PAGE.replace("{{BACKEND}}", SERVER_BACKEND)
            .replace("{{EXTRA}}", "")
            .replace("{{ONLINE_NOTE}}", ONLINE_NOTE_SERVER)
            .replace(
                "{{SUBTITLE}}",
                "Check a paper for anonymity leaks, page limits, numbers that disagree, math notation and invented references before you submit. "
                "Your file is checked on this computer and never uploaded anywhere.",
            )
            .replace("{{FOOTER}}", f"paper-preflight {__version__} · running locally")
        )
    receiver = f"<script>{RECEIVER}</script>"
    card = OVERLEAF_CARD.replace("{{BOOKMARKLET}}", html.escape(bookmarklet(site_url), quote=True))
    return (
        PAGE.replace("{{BACKEND}}", PYODIDE_BACKEND.replace("{{PYODIDE_URL}}", pyodide_url) + receiver)
        .replace("{{EXTRA}}", card)
        .replace("{{ONLINE_NOTE}}", ONLINE_NOTE_BROWSER)
        .replace(
            "{{SUBTITLE}}",
            "Check a paper for anonymity leaks, page limits, numbers that disagree, math notation and invented references before you submit. The check runs inside your browser: "
            'your file is never uploaded. No paper at hand? <a href="#" id="sample">Try a made-up leaky paper</a>. '
            '<a href="https://github.com/longvandt/paper-preflight">Source and CLI on GitHub</a>.',
        )
        .replace("{{FOOTER}}", f"paper-preflight {__version__} · running in your browser with Pyodide")
    )
