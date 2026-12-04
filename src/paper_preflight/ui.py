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
<title>paper-preflight · check your paper before you submit</title>
<meta name="description" content="Check a research paper for anonymity leaks, page limits, numbers, notation and references before you submit.">
<link rel="icon" href="data:image/svg+xml,{{FAVICON}}">
<style>
:root{--bg:#f6f6f3;--card:#fff;--fg:#111111;--muted:#64646b;--line:#e2e2de;--soft:#f0f0ec;--tint:#ececE8;--accent:#111111;--onaccent:#fff;--brand:#E63312;--plane:#fff;
--err:#c4314b;--errbg:#fdecef;--warn:#9a5a00;--warnbg:#fff3dc;--info:#2f55d4;--infobg:#ebf0fe;--ok:#1d7a46;--okbg:#e4f4ea;
--shadow:0 1px 2px rgba(0,0,0,.04),0 4px 16px rgba(0,0,0,.04)}
@media (prefers-color-scheme:dark){:root{--bg:#0d1117;--card:#161b22;--fg:#f2f2f2;--muted:#9a9fa8;--line:#2d333b;--soft:#1f252d;--tint:#262c35;
--accent:#f2f2f2;--onaccent:#0d1117;--brand:#FF4A2A;--plane:#0d1117;--err:#ff7b8d;--errbg:#3a1d23;--warn:#ffb54d;--warnbg:#382a14;--info:#86a4ff;--infobg:#1c2440;--ok:#5fd18f;--okbg:#16301f;
--shadow:none}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",sans-serif}
a{color:var(--fg);text-decoration-color:var(--brand);text-underline-offset:2px}
code{font-family:ui-monospace,Menlo,monospace;font-size:.88em;background:var(--soft);padding:1px 4px;border-radius:4px}
.wrap{max-width:1180px;margin:0 auto;padding:0 20px}

/* top bar */
.top{border-bottom:1px solid var(--line);background:var(--card)}
.top .wrap{display:flex;align-items:center;gap:12px;height:58px}
.brand{display:flex;align-items:center;gap:10px;font-weight:700;font-size:17px;letter-spacing:-.01em;color:var(--fg);text-decoration:none}
.brand svg{width:28px;height:28px;flex:none}
.top .spacer{flex:1}
.badge{display:inline-flex;align-items:center;gap:6px;font-size:13px;color:var(--ok);background:var(--okbg);padding:4px 10px;border-radius:999px;font-weight:600}
.top a.gh{font-size:14px;color:var(--muted);text-decoration:none}
.top a.gh:hover{color:var(--fg)}
@media (max-width:640px){.top .badge{display:none}}

/* hero */
.hero{padding:34px 0 22px}
.hero h1{font-size:32px;line-height:1.15;letter-spacing:-.02em;margin:0 0 10px;max-width:760px}
.hero p{margin:0;color:var(--muted);font-size:16px;max-width:760px}
@media (max-width:640px){.hero h1{font-size:25px}}

/* two columns: the form, and the guide that explains it */
.layout{display:grid;grid-template-columns:minmax(0,1fr) 400px;gap:24px;align-items:start}
@media (max-width:960px){.layout{grid-template-columns:1fr}}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:22px;margin-bottom:16px;box-shadow:var(--shadow)}

.step{display:grid;grid-template-columns:30px minmax(0,1fr);gap:0 14px;padding:18px 12px;margin:0 -12px;transition:background .15s}
.step+.step{border-top:1px solid var(--line)}
.step.active{border-radius:12px}
.step.active{background:var(--soft)}
.step.active+.step{border-top-color:transparent}
.num{width:28px;height:28px;border-radius:50%;display:grid;place-items:center;font-size:13px;font-weight:700;background:var(--soft);color:var(--muted);border:1px solid var(--line)}
.step.active .num,.step.done .num{background:var(--accent);color:var(--onaccent);border-color:var(--accent)}
.step h2{font-size:16px;margin:2px 0 2px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.chip{font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.04em;padding:2px 7px;border-radius:999px;background:var(--soft);color:var(--muted);border:1px solid var(--line)}
.chip.req{background:var(--brand);color:#fff;border-color:transparent}
.cap{color:var(--muted);font-size:14px;margin:0 0 12px}
.why{background:none;border:0;padding:0;margin:0 0 0 auto;color:var(--accent);font:inherit;font-size:13px;font-weight:600;cursor:pointer}
.why:hover{text-decoration:underline}
.inline-help{display:none}
.inline-help ul{margin:0;padding-left:18px}.inline-help p{margin:0 0 6px}.inline-help li{margin:2px 0}
@media (max-width:960px){
  .step.active .inline-help:not(:empty){display:block;margin-top:12px;padding:12px 14px;border-radius:10px;background:var(--card);border:1px solid var(--line);font-size:14px}
}

#drop{border:2px dashed var(--line);border-radius:12px;padding:28px 16px;text-align:center;cursor:pointer;transition:.15s;background:var(--card)}
#drop:hover,#drop:focus-visible,#drop.hover{border-color:var(--accent);background:var(--tint);outline:none}
#drop.has-file{border-style:solid;border-color:var(--ok);background:var(--okbg)}
#drop .ico{font-size:26px;line-height:1;margin-bottom:6px}
#drop strong{display:block;font-size:16px;margin-bottom:2px}
#drop span{color:var(--muted);font-size:13px}
.formats{display:flex;gap:6px;flex-wrap:wrap;justify-content:center;margin-top:10px}
.formats span{font:600 12px ui-monospace,Menlo,monospace;color:var(--muted);background:var(--soft);border:1px solid var(--line);padding:1px 7px;border-radius:6px}
.sample{margin-top:10px;font-size:14px;color:var(--muted)}

.row{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:12px}
@media (max-width:640px){.row{grid-template-columns:1fr}}
label{display:block;font-size:13px;font-weight:600;color:var(--fg);margin:0 0 5px}
label .opt{font-weight:400;color:var(--muted)}
.field+.field{margin-top:12px}
select,input{width:100%;padding:9px 11px;border:1px solid var(--line);border-radius:9px;background:var(--card);color:var(--fg);font:inherit}
input:focus{outline:2px solid var(--accent);outline-offset:-1px;border-color:transparent}
input[type=file]{padding:7px}
.toggle{display:flex;gap:12px;align-items:flex-start;cursor:pointer;font-weight:600;font-size:14px}
.toggle input{width:auto;margin:3px 0 0;accent-color:var(--accent);transform:scale(1.15)}
.toggle small{display:block;font-weight:400;color:var(--muted);font-size:13px;margin-top:2px}
.loc{font-size:12px;color:var(--muted)}

.combo{position:relative}
.combo input{padding-right:34px}
.combo .clear{position:absolute;right:4px;top:26px;margin:0;padding:4px 9px;background:none;color:var(--muted);font-size:18px;line-height:1;border:0;cursor:pointer}
.combo ul{position:absolute;z-index:10;left:0;right:0;top:100%;margin:4px 0 0;padding:4px;list-style:none;max-height:340px;overflow:auto;
background:var(--card);border:1px solid var(--line);border-radius:9px;box-shadow:0 8px 24px rgba(0,0,0,.14)}
.combo li{padding:6px 8px;border-radius:6px;cursor:pointer}
.combo li[aria-selected="true"]{background:var(--tint)}
.combo li.group{cursor:default;font-size:12px;font-weight:600;color:var(--muted);padding:8px 8px 2px}
.combo li .meta{display:block;font-size:12px;color:var(--muted)}
.combo li mark{background:none;color:var(--accent);font-weight:700}
.tag{font-size:11px;padding:1px 6px;border-radius:999px;margin-left:6px;vertical-align:1px}
#venueInfo{margin-top:6px}

.go{display:flex;align-items:center;gap:14px;flex-wrap:wrap;padding-top:18px;border-top:1px solid var(--line);margin-top:4px}
button{padding:10px 18px;border:0;border-radius:9px;background:var(--accent);color:var(--onaccent);font:inherit;font-weight:600;cursor:pointer}
button:disabled{opacity:.45;cursor:default}
#run{padding:12px 24px;font-size:16px}
button.secondary{background:var(--tint);color:var(--accent)}
#status{font-size:14px;color:var(--muted)}

/* the guide */
.guide{position:sticky;top:16px;padding:0;overflow:hidden;display:flex;flex-direction:column;max-height:calc(100vh - 32px)}
@media (max-width:960px){.guide{position:static;max-height:none}}
.guide .gh2{padding:18px 20px 14px;border-bottom:1px solid var(--line)}
.guide .eyebrow{font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:.06em;color:var(--brand);margin:0 0 4px}
.guide h3{font-size:18px;margin:0;letter-spacing:-.01em}
.guide .lead{margin:6px 0 0;color:var(--muted);font-size:14px}
.guide .body{padding:14px 20px 18px;overflow:auto;flex:1;min-height:0}
@media (max-width:960px){.guide .body{max-height:none}}
.guide h4{font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:.05em;color:var(--muted);margin:16px 0 6px}
.guide h4:first-child{margin-top:4px}
.guide ul{margin:0;padding-left:18px}
.guide li{margin:3px 0}
.guide p{margin:0 0 8px}
.ex{font:13px/1.5 ui-monospace,Menlo,monospace;background:var(--soft);border:1px solid var(--line);border-radius:8px;padding:8px 10px;white-space:pre-wrap;word-break:break-word}
.note{font-size:13px;color:var(--muted);border-left:3px solid var(--line);padding-left:10px}
.back{background:none;color:var(--accent);padding:0;font-size:13px;margin-bottom:10px}
.tally{display:flex;align-items:center;gap:10px;margin-top:10px}
.bar{flex:1;height:6px;border-radius:999px;background:var(--soft);overflow:hidden;border:1px solid var(--line)}
.bar i{display:block;height:100%;background:var(--ok);border-radius:999px;transition:width .3s}
.tally span{font-size:13px;color:var(--muted);white-space:nowrap}
.checks{list-style:none;margin:0;padding:0!important}
.checks>li{border-top:1px solid var(--line);margin:0!important}
.checks>li:first-child{border-top:0}
.checks details>summary{list-style:none;cursor:pointer;display:grid;grid-template-columns:20px minmax(0,1fr) auto;gap:4px 10px;align-items:start;padding:11px 0}
.checks details>summary::-webkit-details-marker{display:none}
.checks .dot{width:18px;height:18px;border-radius:50%;display:grid;place-items:center;font-size:11px;font-weight:800;margin-top:2px}
.dot.on{background:var(--okbg);color:var(--ok)}.dot.partial{background:var(--warnbg);color:var(--warn)}.dot.off{background:var(--soft);color:var(--muted);border:1px solid var(--line)}
.checks .t{font-weight:600;font-size:14px}
.checks .d{grid-column:2/4;font-size:13px;color:var(--muted)}
.checks .s{font-size:12px;font-weight:600;white-space:nowrap}
.s.on{color:var(--ok)}.s.partial{color:var(--warn)}.s.off{color:var(--muted)}
.checks .need{grid-column:2/4;font-size:12.5px;color:var(--warn)}
.checks .need.off{color:var(--muted)}
.checks details[open]>summary .t::after{content:" ▴";color:var(--muted)}
.checks details:not([open])>summary .t::after{content:" ▾";color:var(--muted)}
.checks .rules{margin:0 0 12px 30px!important;font-size:13px}
.checks .rules li{margin:4px 0}
.checks .rules code{font-size:11px}
.legend{display:flex;gap:12px;flex-wrap:wrap;font-size:12px;color:var(--muted);margin-top:10px}
.legend span{display:inline-flex;align-items:center;gap:5px}
.legend .dot{width:12px;height:12px;font-size:0;margin:0}

/* results */
#results{scroll-margin-top:16px}
.results-head{display:flex;align-items:baseline;gap:10px;margin:28px 0 10px}
.results-head h2{margin:0;font-size:20px}
.summary{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:12px}
.pill{padding:3px 10px;border-radius:999px;font-size:13px;font-weight:600}
.error{color:var(--err);background:var(--errbg)}.warning{color:var(--warn);background:var(--warnbg)}
.info{color:var(--info);background:var(--infobg)}.ok{color:var(--ok);background:var(--okbg)}
.f{border-top:1px solid var(--line);padding:12px 0}
.f:first-of-type{border-top:0}
.head{display:flex;gap:8px;align-items:baseline;flex-wrap:wrap}
.rule{font-family:ui-monospace,Menlo,monospace;font-size:12px;color:var(--muted)}
.msg{font-weight:600;word-break:break-word}
.snip{margin:6px 0 0;padding:6px 10px;border-left:3px solid var(--line);color:var(--muted);font-size:13px;word-break:break-word}
.hint{margin-top:6px;font-size:13px}
.err-box{color:var(--err)}
details.nt summary{cursor:pointer;font-weight:600}
.nt table{width:100%;border-collapse:collapse;margin-top:10px;font-size:13px}
.nt th,.nt td{text-align:left;padding:5px 8px;border-top:1px solid var(--line);vertical-align:top}
.nt th{color:var(--muted);font-weight:600}
.nt code{font-family:ui-monospace,Menlo,monospace;font-size:12px;background:none;padding:0}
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
.score .preview summary{cursor:pointer;color:var(--muted);font-size:13px}
.score pre{max-height:360px;overflow:auto;white-space:pre-wrap;word-break:break-word;background:var(--bg);border:1px solid var(--line);
border-radius:8px;padding:10px;font:12px/1.5 ui-monospace,Menlo,monospace}
footer{color:var(--muted);font-size:12px;text-align:center;padding:28px 0 40px}
.bm{display:inline-block;margin:4px 0;padding:6px 12px;border-radius:8px;background:var(--tint);border:1px dashed var(--accent);
text-decoration:none;font-weight:600;cursor:grab}
.overleaf p{margin:0 0 6px}
</style>
</head>
<body>
<header class="top"><div class="wrap">
  <a class="brand" href="./">{{LOGO}}<span>paper-preflight</span></a>
  <span class="spacer"></span>
  <span class="badge" title="{{PRIVACY_LONG}}">🔒 {{PRIVACY_SHORT}}</span>
  <a class="gh" href="https://github.com/longvandt/paper-preflight" target="_blank" rel="noopener">GitHub</a>
</div></header>

<main class="wrap">
  <section class="hero">
    <h1>Catch the problems that get papers desk-rejected, before you submit.</h1>
    <p>{{SUBTITLE}}</p>
  </section>

  <div class="layout">
    <div>
      <form class="card" id="form" onsubmit="return false" aria-label="Paper and options">

        <section class="step" data-step="paper" id="step-paper">
          <div class="num">1</div>
          <div>
            <h2>Your paper <span class="chip req">Required</span><button type="button" class="why" data-why="paper">What is this?</button></h2>
            <p class="cap" id="cap-paper">The PDF you plan to submit. Add the LaTeX source to unlock the notation and number checks.</p>
            <div id="drop" tabindex="0" role="button" aria-describedby="cap-paper" aria-label="Choose your paper">
              <div class="ico" aria-hidden="true">📄</div>
              <strong id="dropTitle">Drop your paper here</strong>
              <span id="dropSub">or click to choose a file</span>
              <div class="formats" aria-label="Accepted files"><span>.pdf</span><span>.zip (LaTeX project)</span><span>.tex</span><span>.bib</span></div>
              <input id="file" type="file" accept=".pdf,.tex,.zip,.bib" hidden>
            </div>
            {{SAMPLE}}
            <div class="inline-help" data-for="paper"></div>
          </div>
        </section>

        <section class="step" data-step="venue" id="step-venue">
          <div class="num">2</div>
          <div>
            <h2>Where you are submitting <span class="chip">Recommended</span><button type="button" class="why" data-why="venue">What is this?</button></h2>
            <p class="cap" id="cap-venue">Sets the page limit, the sections the venue requires, and whether review is anonymous.</p>
            <div class="row">
              <div class="combo">
                <label for="venue">Conference or journal</label>
                <input id="venue" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="venueList" aria-describedby="cap-venue"
                  autocomplete="off" spellcheck="false" placeholder="Type to search: iclr, acl, robotics…">
                <button type="button" class="clear" id="venueClear" aria-label="Clear venue" hidden>×</button>
                <ul id="venueList" role="listbox" aria-label="Venues" hidden></ul>
              </div>
              <div>
                <label for="maxPages">Or your own page limit</label>
                <input id="maxPages" type="number" min="1" inputmode="numeric" placeholder="e.g. 9">
              </div>
            </div>
            <div id="venueInfo" class="loc"></div>
            <div class="inline-help" data-for="venue"></div>
          </div>
        </section>

        <section class="step" data-step="you" id="step-you">
          <div class="num">3</div>
          <div>
            <h2>About you <span class="chip">Optional</span><button type="button" class="why" data-why="you">What is this?</button></h2>
            <p class="cap" id="cap-you">Lets the anonymity check search the whole paper for you, and count your self-citations. Saved only in this browser.</p>
            <div class="field">
              <label for="identity">Your names, affiliations and usernames <span class="opt">· comma-separated</span></label>
              <input id="identity" aria-describedby="cap-you" placeholder="Jane Doe, Example University, janedoe">
            </div>
            <div class="field">
              <label for="allow">Links that are not yours <span class="opt">· so they are not flagged</span></label>
              <input id="allow" placeholder="github.com/pytorch/, huggingface.co/datasets/">
            </div>
            <div class="inline-help" data-for="you"></div>
          </div>
        </section>

        <section class="step" data-step="results" id="step-results">
          <div class="num">4</div>
          <div>
            <h2>Your experiment results <span class="chip">Optional</span><button type="button" class="why" data-why="results">What is this?</button></h2>
            <p class="cap" id="cap-results">Checks that each number in your paper matches your logs. Works with the LaTeX source, where numbers are marked with <code>\pfnum</code>.</p>
            <label for="resultFiles">Result files <span class="opt">· JSON, JSONL, CSV or TensorBoard event files</span></label>
            <input id="resultFiles" type="file" multiple aria-describedby="cap-results">
            <div class="inline-help" data-for="results"></div>
          </div>
        </section>

        <section class="step" data-step="online" id="step-online">
          <div class="num">5</div>
          <div>
            <h2>Reference check <span class="chip">Optional</span><button type="button" class="why" data-why="online">What is this?</button></h2>
            <p class="cap" id="cap-online">Looks up every reference in public databases: is it real, was it retracted, and what related work you may have missed.</p>
            <label class="toggle"><input id="online" type="checkbox" aria-describedby="cap-online">
              <span>Check my references online
              <small>Only the titles and authors of your references are sent. {{ONLINE_SHORT}}</small></span></label>
            <div class="inline-help" data-for="online"></div>
          </div>
        </section>

        <div class="go">
          <button id="run" type="button" disabled>Check my paper</button>
          <div id="status" role="status">Add your paper to start. Results appear below.</div>
        </div>
      </form>
{{EXTRA}}
    </div>

    <aside class="card guide" id="guide" aria-label="Guide">
      <div class="gh2" id="guideHead"></div>
      <div class="body" id="guideBody"></div>
    </aside>
  </div>

  <div id="results" tabindex="-1"></div>
  <footer>{{FOOTER}}</footer>
</main>
{{BACKEND}}
<script>
const $ = s => document.querySelector(s);
const store = {get(k){try{return localStorage.getItem(k)}catch(e){return null}}, set(k,v){try{localStorage.setItem(k,v)}catch(e){}}};
let file = null, scrollToResults = false;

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
  drop.classList.add('has-file');
  if (typeof refreshGuide === 'function') refreshGuide();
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
  scrollToResults = true;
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
    if (!$('#status').textContent) $('#status').textContent = 'Done. Change any step and the paper is checked again.';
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
  let html = `<div class="results-head"><h2>Your report</h2><span class="loc">${esc(data.file)}${data.venue ? ' · ' + esc(data.venue) : ''}</span></div>`
    + renderScore(data) + `<div class="card"><h3 style="margin:0 0 10px;font-size:15px">Everything that was found</h3><div class="summary">`;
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
  if (scrollToResults) { scrollToResults = false; $('#results').scrollIntoView({behavior: 'smooth', block: 'start'}); }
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
  const uiNote = t => String(t || '').replace(/Run with --online \(or tick the box in the web UI\) to/, 'Tick “Check my references online” (step 5) to')
    .replace(/Add your names \(--identity, or the names field in the web UI\)/, 'Add your names (step 3)');
  const cov = (data.coverage || []).map(c => { const [icon, k, word] = STATUS[c.status];
    return `<li><span class="st ${k}">${icon}</span> <strong>${esc(c.label)}</strong> <span class="loc">${word}${c.note ? ': ' + esc(uiNote(c.note)) : ''}</span></li>`; }).join('');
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

// ---------------------------------------------------------------------------------------------------------------
// The guide on the right. By default it lists every check and whether it will run with what has been filled in.
// Hovering or focusing a step on the left switches it to that step: what the input is for, what it unlocks,
// what to give it and what happens to it. On narrow screens the same text appears under the active step instead.
// ---------------------------------------------------------------------------------------------------------------
const WHERE = '{{WHERE}}';
const CHECKS = [
  {id: 'anonymity', title: 'Anonymity', desc: 'Anything that tells reviewers who wrote the paper.',
   rules: [['ANON008', 'Author names or affiliations printed above the abstract'], ['ANON001', 'Your name hidden in the PDF file properties'],
     ['ANON005', 'Email addresses'], ['ANON007', 'Your names, affiliations or usernames anywhere in the paper'],
     ['ANON003', 'Links to your GitHub, personal page, or file hosts that log visitors'], ['ANON002', 'Acknowledgements, funding and grant numbers'],
     ['ANON004', '“Our previous work [12]” and similar self-references'], ['ANON006', 'The LaTeX template left in camera-ready mode']]},
  {id: 'pages', title: 'Page limit and required sections', desc: 'Main text within the limit, total pages within the cap, required sections present.',
   rules: [['PAGE001', 'Main text longer than the venue allows'], ['PAGE003', 'Whole PDF over the total cap, references included'],
     ['PAGE002', 'Required sections missing, such as “Limitations” for ACL']]},
  {id: 'numbers', title: 'Numbers match your results', desc: 'Numbers in the text and tables agree with each other and with your logs.',
   rules: [['NUM006', 'A number in the abstract that the body reports differently'], ['NUM007', 'A table value with fewer decimals than the rest of its column'],
     ['NUM001', 'A marked number that does not match your result file'], ['NUM003', 'Numbers truncated or rounded twice'],
     ['NUM004', 'The same result printed as two different numbers'], ['NUM005', 'Table numbers not traced to any result file'],
     ['NUM002', 'A marked number your result files do not have'], ['NUM008', 'A result file that is missing or unreadable']]},
  {id: 'notation', title: 'Math notation', desc: 'Symbols defined before use, one meaning per symbol, one style per symbol.',
   rules: [['NOT001', 'A symbol used before the sentence that introduces it'], ['NOT002', 'Symbols never introduced'],
     ['NOT003', 'One symbol with two meanings'], ['NOT004', 'One meaning written with two symbols'],
     ['NOT005', 'One letter in two bold styles'], ['NOT006', 'Transpose or epsilon written two ways'],
     ['NOT007', 'A notation macro redefined midway'], ['NOT008', '\\mathbf on a Greek letter, which has no effect']],
   extra: 'You also get a notation table of every symbol and its meaning, ready to paste into LaTeX.'},
  {id: 'refs', title: 'References are real', desc: 'Every reference exists, with the right authors, year and DOI.',
   rules: [['CITE001', 'A DOI or arXiv ID that does not exist or points to another paper'], ['CITE002', 'A reference no database knows'],
     ['CITE003', 'A real title cited with the wrong authors'], ['CITE004', 'A year that is off']]},
  {id: 'retracted', title: 'Retracted references', desc: 'Cited papers that were retracted or carry an expression of concern.',
   rules: [['CITE006', 'Retracted, withdrawn or removed papers'], ['CITE007', 'Papers with an expression of concern']]},
  {id: 'related', title: 'Related work you may have missed', desc: 'Papers that many of your references cite, or that cite many of them.',
   rules: [['CITE008', 'Suggestions only. They never lower your score.']]},
  {id: 'selfcite', title: 'Self-citation', desc: 'How often you cite yourself, compared with published papers.',
   rules: [['CITE009', 'Self-citation well above the usual range']]},
  {id: 'score', title: 'Readiness score and report', desc: 'One score out of 100, the fixes ranked by impact, and a report to share or paste into an AI chat.',
   rules: [['', 'Each error or warning costs points; fixing it gives them back'], ['', 'Copy for AI, copy as Markdown, or download the report']]},
];

function formState() {
  const name = file ? file.name.toLowerCase() : '';
  const kind = !file ? null : name.endsWith('.pdf') ? 'pdf' : name.endsWith('.bib') ? 'bib' : 'tex';
  const v = venues.find(x => x.key === venueKey);
  return {kind, venue: v, limit: !!(v || $('#maxPages').value), identity: !!$('#identity').value.trim(),
    results: $('#resultFiles').files.length, online: $('#online').checked};
}
// [status, short label, what is missing or why]
function checkStatus(id, s) {
  const pre = !s.kind;  // before a file is chosen, say what each check needs
  const ON = (why = '') => ['on', pre ? 'Ready' : 'Will run', why];
  const PART = why => ['partial', 'Partly', why], OFF = why => ['off', pre ? 'Needs input' : 'Off', why];
  switch (id) {
    case 'anonymity':
      if (s.venue && s.venue.review === 'single-blind') return OFF(`Skipped: ${s.venue.name} uses single-blind review, so names are allowed.`);
      if (s.kind === 'bib') return OFF('Needs the paper, not only the .bib file (step 1).');
      if (!s.identity) return PART('Add your names in step 3 to search the whole paper, not only the author block, metadata, links and emails.');
      return ON();
    case 'pages':
      if (!s.limit) return OFF('Pick a venue or type a page limit (step 2).');
      if (s.kind === 'bib') return OFF('Needs the PDF (step 1).');
      if (s.kind === 'tex') return PART('Only required sections. Counting pages needs the PDF.');
      return ON();
    case 'numbers':
      if (s.kind === 'bib') return OFF('Needs the paper (step 1).');
      if (s.kind === 'pdf') return PART('Only abstract vs body. Upload the LaTeX source (.zip) for the table and result-file checks.');
      if (!s.results) return PART(pre ? 'Basic checks on any paper. Add result files (step 4) to compare with your logs.'
        : 'Text and tables are compared. Add result files (step 4) to compare with your logs.');
      return ON();
    case 'notation':
      if (s.kind === 'bib') return OFF('Needs the paper (step 1).');
      if (s.kind === 'pdf') return PART('2 of 8 checks run on a PDF. Upload the LaTeX source (.zip or .tex) for all of them.');
      return pre ? PART('Best with the LaTeX source (.zip or .tex).') : ON();
    case 'refs': case 'retracted': case 'related':
      return s.online ? ON() : OFF('Tick “Check my references online” (step 5).');
    case 'selfcite':
      return s.identity ? ON() : OFF('Add your names (step 3).');
    default:
      return ON();
  }
}

const HELP = {
  paper: {step: 1, title: 'Your paper',
    lead: 'The one input you need. Everything else on the page makes the check more complete.',
    sections: [
      ['What to upload', `<ul>
        <li><strong>The PDF</strong> you will submit. Best for anonymity and page limits, because it is exactly what reviewers see.</li>
        <li><strong>A .zip of your LaTeX project</strong> (in Overleaf: Menu, Download, Source). Unlocks all notation and number checks.</li>
        <li><strong>A .tex file</strong> if your paper is a single file.</li>
        <li><strong>A .bib file</strong> to check only your references.</li></ul>`],
      ['Checks it runs', 'checks:anonymity,pages,numbers,notation'],
      ['Your file', `<p class="note">${WHERE === 'browser' ? 'The check runs inside this browser tab. Your file is never uploaded to any server.'
        : 'The check runs on this computer. Your file is never uploaded anywhere.'}</p>`],
    ]},
  venue: {step: 2, title: 'Where you are submitting',
    lead: 'Each venue has its own page limit, required sections and review rules. Pick yours and the check follows them.',
    sections: [
      ['How to use it', `<ul><li>Type part of a name, a full name or a field: <code>neurips</code>, <code>acl</code>, <code>robotics</code>.</li>
        <li>Not in the list? Type the page limit of the main text in the box on the right instead.</li></ul>`],
      ['Checks it unlocks', 'checks:pages,anonymity'],
      ['Good to know', `<p class="note">Each venue shows the date its rules were checked against the official call. Rules marked
        “unverified” come from earlier years, so compare them with the current call. Single-blind venues skip the anonymity check.</p>`],
    ]},
  you: {step: 3, title: 'About you',
    lead: 'Without this, the anonymity check still finds the author block, file properties, emails and personal links. With it, it also finds your names anywhere in the text.',
    sections: [
      ['What to type', `<ul><li><strong>Your names</strong>, your co-authors’ names, your lab or university, and your usernames on GitHub or Hugging Face.</li>
        <li><strong>Links that are not yours</strong>: libraries or datasets you link to, such as <code>github.com/pytorch/</code>, so they are not flagged as personal.</li></ul>`],
      ['Example', '<div class="ex">Jane Doe, John Roe, Example University, janedoe</div>'],
      ['Checks it unlocks', 'checks:anonymity,selfcite'],
      ['Privacy', '<p class="note">Saved in this browser so you do not retype it next time. It is never sent anywhere.</p>'],
    ]},
  results: {step: 4, title: 'Your experiment results',
    lead: 'Catches the classic mistake of a table that still shows numbers from an older run.',
    sections: [
      ['How it works', `<p>In your LaTeX source, wrap each number that comes from an experiment with <code>\\pfnum</code> and a key from your result file:</p>
        <div class="ex">\\pfnum{cifar10/acc}{93.4}</div>
        <p style="margin-top:8px">The check reads the key from the files you upload here and compares it at the precision you printed.
        <code>\\pfnum[scale=100]{...}</code> turns 0.934 into 93.4.</p>`],
      ['Accepted files', '<ul><li>JSON or JSONL (nested keys joined with <code>/</code>)</li><li>CSV (column names as keys)</li><li>TensorBoard event files</li></ul>'],
      ['No \\pfnum yet?', '<p class="note">You can skip this step. The paper is still checked for numbers that disagree between the abstract and the body, and for table values with too few decimals.</p>'],
      ['Checks it unlocks', 'checks:numbers'],
    ]},
  online: {step: 5, title: 'Reference check',
    lead: 'Finds references that do not exist, cite the wrong authors, or were retracted. Common with references written from memory or by an AI tool.',
    sections: [
      ['Checks it unlocks', 'checks:refs,retracted,related'],
      ['What is sent', `<p class="note">{{ONLINE_NOTE}}</p>`],
      ['How long', '<p>About a second per reference, so a minute or two for a typical paper. You can read the other results while it runs.</p>'],
    ]},
};

const guideHead = $('#guideHead'), guideBody = $('#guideBody');
let guideStep = null, hoverStep = null, focusStep = null;

function checkRow(c, s, open) {
  const [st, label, why] = checkStatus(c.id, s);
  const icon = {on: '✓', partial: '!', off: '–'}[st];
  const rules = c.rules.map(([id, text]) => `<li>${esc(text)}${id ? ` <code>${id}</code>` : ''}</li>`).join('');
  return `<li><details${open ? ' open' : ''}><summary><span class="dot ${st}" aria-hidden="true">${icon}</span>
      <span class="t">${esc(c.title)}</span><span class="s ${st}">${label}</span>
      <span class="d">${esc(c.desc)}</span>${why ? `<span class="need ${st}">${esc(why)}</span>` : ''}</summary>
    <ul class="rules">${rules}${c.extra ? `<li>${esc(c.extra)}</li>` : ''}</ul></details></li>`;
}
function renderOverview() {
  const s = formState();
  const stats = CHECKS.map(c => checkStatus(c.id, s)[0]);
  const on = stats.filter(x => x === 'on').length, part = stats.filter(x => x === 'partial').length;
  const pct = Math.round(100 * (on + part / 2) / CHECKS.length);
  guideHead.innerHTML = `<p class="eyebrow">What gets checked</p><h3>${CHECKS.length} checks, one report</h3>
    <p class="lead">${s.kind ? 'Here is what will run with what you have filled in. Each step you complete turns on more.'
      : 'This list updates as you fill in the form. Open any check to see exactly what it looks for.'}</p>
    <div class="tally"><div class="bar"><i style="width:${pct}%"></i></div><span>${on} ready${part ? `, ${part} partly` : ''}</span></div>`;
  guideBody.innerHTML = `<ul class="checks">${CHECKS.map(c => checkRow(c, s)).join('')}</ul>
    <div class="legend"><span><i class="dot on"></i>Will run</span><span><i class="dot partial"></i>Partly</span><span><i class="dot off"></i>Needs input</span></div>`;
}
function renderHelp(key) {
  const h = HELP[key], s = formState();
  guideHead.innerHTML = `<button type="button" class="back" id="guideBack">← All checks</button>
    <p class="eyebrow">Step ${h.step} of 5</p><h3>${esc(h.title)}</h3><p class="lead">${h.lead}</p>`;
  guideBody.innerHTML = h.sections.map(([title, body]) => `<h4>${esc(title)}</h4>` + (body.startsWith('checks:')
    ? `<ul class="checks">${body.slice(7).split(',').map(id => checkRow(CHECKS.find(c => c.id === id), s)).join('')}</ul>` : body)).join('');
  $('#guideBack').addEventListener('click', () => { hoverStep = focusStep = null; showGuide(null, true); });
}
function inlineHelp(key) {
  const h = HELP[key];
  return `<strong>${esc(h.title)}.</strong> ${h.lead}` + h.sections.filter(([, b]) => !b.startsWith('checks:'))
    .map(([title, body]) => `<h4 style="margin:10px 0 4px;font-size:13px">${esc(title)}</h4>${body}`).join('');
}
function showGuide(key, force) {
  if (key === guideStep && !force) return;
  guideStep = key;
  for (const el of document.querySelectorAll('.step')) el.classList.toggle('active', el.dataset.step === key);
  for (const el of document.querySelectorAll('.inline-help')) el.innerHTML = el.dataset.for === key ? inlineHelp(key) : '';
  key ? renderHelp(key) : renderOverview();
}
const wide = () => matchMedia('(min-width: 961px)').matches;
let hoverTimer = 0;
for (const el of document.querySelectorAll('.step')) {
  el.addEventListener('mouseenter', () => {
    if (!wide()) return;
    clearTimeout(hoverTimer); hoverTimer = setTimeout(() => { hoverStep = el.dataset.step; showGuide(hoverStep); }, 120);
  });
  el.addEventListener('focusin', () => { focusStep = el.dataset.step; showGuide(focusStep); });
}
$('#form').addEventListener('mouseleave', e => {
  clearTimeout(hoverTimer);
  if (!wide() || (e.relatedTarget && $('#guide').contains(e.relatedTarget))) return;
  hoverStep = null; showGuide(focusStep);
});
$('#form').addEventListener('focusout', e => {
  if (e.relatedTarget && ($('#form').contains(e.relatedTarget) || $('#guide').contains(e.relatedTarget))) return;
  focusStep = null; setTimeout(() => { if (!focusStep) showGuide(hoverStep); }, 0);
});
for (const b of document.querySelectorAll('.why')) b.addEventListener('click', e => {
  e.stopPropagation(); focusStep = b.dataset.why; showGuide(focusStep, true);
  if (!wide()) b.closest('.step').querySelector('.inline-help').scrollIntoView({behavior: 'smooth', block: 'nearest'});
});
function refreshGuide() {
  for (const [key, done] of [['paper', !!file], ['venue', formState().limit], ['you', !!$('#identity').value.trim()],
    ['results', $('#resultFiles').files.length > 0], ['online', $('#online').checked]]) {
    $('#step-' + key).classList.toggle('done', done);
  }
  showGuide(guideStep, true);
}
for (const id of ['#identity', '#allow', '#maxPages']) $(id).addEventListener('input', refreshGuide);
for (const id of ['#online', '#resultFiles', '#file']) $(id).addEventListener('change', refreshGuide);
refreshGuide();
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
    if (!file) status.textContent = 'Ready. Add your paper to start.'; else status.textContent = '';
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


LOGO = (
    '<svg viewBox="0 0 64 64" aria-hidden="true"><rect width="64" height="64" rx="14" fill="var(--accent)"/>'
    '<path d="M10 31 L54 12 L40 52 L30 38 Z" fill="var(--plane)"/><path d="M30 38 L54 12 L26 34 Z" fill="var(--brand)"/>'
    '<path d="M30 38 L33 48 L36 43 Z" fill="var(--plane)" opacity=".7"/></svg>'
)
FAVICON = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#111111"/>'
    '<path d="M10 31 L54 12 L40 52 L30 38 Z" fill="#fff"/><path d="M30 38 L54 12 L26 34 Z" fill="#E63312"/></svg>'
)
SUBTITLE = (
    "Drop in your paper and get a readiness score with a list of fixes: anonymity leaks, page limits, numbers that "
    "disagree, inconsistent math notation, and references that do not exist or were retracted. "
)
SAMPLE = '<p class="sample">No paper at hand? <a href="#" id="sample">Try a made-up paper with planted problems</a>.</p>'


def render_page(mode: str, pyodide_url: str = "", site_url: str = DEMO_URL) -> str:
    from urllib.parse import quote

    local = mode == "server"
    page = (
        PAGE.replace("{{LOGO}}", LOGO)
        .replace("{{FAVICON}}", quote(FAVICON))
        .replace("{{WHERE}}", "computer" if local else "browser")
        .replace("{{PRIVACY_SHORT}}", "Runs on your computer" if local else "Runs in your browser")
        .replace(
            "{{PRIVACY_LONG}}",
            "Your paper is checked on this computer and never uploaded."
            if local
            else "Your paper is checked inside this browser tab and never uploaded.",
        )
        .replace("{{ONLINE_NOTE}}", ONLINE_NOTE_SERVER if local else ONLINE_NOTE_BROWSER)
        .replace("{{ONLINE_SHORT}}", "Your paper stays on this computer." if local else "Your paper never leaves this browser.")
    )
    if local:
        return (
            page.replace("{{BACKEND}}", SERVER_BACKEND)
            .replace("{{EXTRA}}", "")
            .replace("{{SAMPLE}}", "")
            .replace("{{SUBTITLE}}", SUBTITLE + "Your file stays on this computer.")
            .replace("{{FOOTER}}", f"paper-preflight {__version__} · running locally")
        )
    receiver = f"<script>{RECEIVER}</script>"
    card = OVERLEAF_CARD.replace("{{BOOKMARKLET}}", html.escape(bookmarklet(site_url), quote=True))
    return (
        page.replace("{{BACKEND}}", PYODIDE_BACKEND.replace("{{PYODIDE_URL}}", pyodide_url) + receiver)
        .replace("{{EXTRA}}", card)
        .replace("{{SAMPLE}}", SAMPLE)
        .replace(
            "{{SUBTITLE}}", SUBTITLE + "The check runs inside your browser, so your file is never uploaded. Free and open source."
        )
        .replace(
            "{{FOOTER}}",
            f"paper-preflight {__version__} · running in your browser with Pyodide · "
            '<a href="https://github.com/longvandt/paper-preflight">Source, command line and GitHub Action</a>',
        )
    )
