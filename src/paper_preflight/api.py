"""Plain functions behind the web UIs: the local server (`preflight ui`) and the in-browser Pyodide demo.

Nothing here imports server modules, so it runs unchanged inside Pyodide. The network is only used when the
caller asks for online reference checks: the local server then looks references up from Python, and the browser
demo drives `CitationSession` from JavaScript, which does the fetching.
"""

from __future__ import annotations

import json
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

from .citations.refs import references_for, should_check
from .citations.sources import Request, Response, settings_from
from .citations.verify import SKIPPED, Result, lookup
from .engine import check_document
from .loaders import load
from .registry import Context
from .venues import VENUES, custom_venue, get_venue


def venues() -> list[dict]:
    return [asdict(v) | {"label": v.label} for v in VENUES.values()]


def run_check(data: bytes, filename: str, options: dict) -> dict:
    suffix = Path(filename).suffix.lower()
    if suffix not in (".pdf", ".tex", ".bib"):
        raise ValueError("Drop a .pdf file (or a single .tex or .bib file).")
    venue = None
    if options.get("max_pages"):
        venue = custom_venue(int(options["max_pages"]))
    elif options.get("venue"):
        venue = get_venue(options["venue"])
    ctx = Context(
        venue=venue,
        identity=[s.strip() for s in options.get("identity", []) if s.strip()],
        allow_urls=[s.strip() for s in options.get("allow_urls", []) if s.strip()],
    )
    # In the browser, Python cannot open sockets; the page runs CitationSession instead.
    if options.get("online") and sys.platform != "emscripten":
        ctx.online = True
        ctx.citations = settings_from()
    with tempfile.TemporaryDirectory(prefix="preflight-") as tmp:
        path = Path(tmp) / f"upload{suffix}"
        path.write_bytes(data)
        findings = check_document(path, ctx, set(options.get("ignore", [])))
    return {"file": filename, "venue": venue.label if venue else None, "findings": _finding_dicts(findings, filename)}


def _finding_dicts(findings, filename: str) -> list[dict]:
    out = []
    for f in findings:
        d = f.to_dict()
        d["file"] = filename
        d["location"] = str(f.location)
        out.append(d)
    return out


def check_file_json(path: str, filename: str, options_json: str) -> str:
    """Entry point for the browser demo: the page writes the dropped file to `path` in Pyodide's memory filesystem."""
    p = Path(path)
    try:
        return json.dumps(run_check(p.read_bytes(), filename, json.loads(options_json)), ensure_ascii=False)
    finally:
        p.unlink(missing_ok=True)


class CitationSession:
    """Online reference checks for the browser demo, one HTTP request at a time.

    JavaScript calls `next()` for the next request ({"url", "source", "interval", ...}) or the final findings
    ({"done": true, "findings": [...]}), fetches the URL itself, and hands the answer back with `feed()`.
    """

    def __init__(self, path: str, filename: str):
        suffix = Path(filename).suffix.lower()
        with tempfile.TemporaryDirectory(prefix="preflight-") as tmp:
            p = Path(tmp) / f"upload{suffix}"
            p.write_bytes(Path(path).read_bytes())
            refs = references_for(load(p))
        self.filename = filename
        self.settings = settings_from(browser=True)
        self.todo = [r for r in refs if should_check(r)]
        self.results: list[Result] = [Result(r, SKIPPED) for r in refs if not should_check(r)]
        self.i = 0
        self.gen = None
        self.pending: Request | None = None

    def _advance(self, resp: Response | None) -> None:
        try:
            self.pending = self.gen.send(resp)
        except StopIteration as stop:
            self.results.append(stop.value)
            self.gen, self.pending = None, None
            self.i += 1

    def next(self) -> str:
        while self.pending is None:
            if self.i >= len(self.todo):
                from .rules.citations import findings_from_results

                findings = findings_from_results(self.results, self.filename)
                return json.dumps({"done": True, "findings": _finding_dicts(findings, self.filename)}, ensure_ascii=False)
            self.gen = lookup(self.todo[self.i], self.settings)
            self._advance(None)
        req = self.pending
        return json.dumps(
            {
                "url": req.url,
                "source": req.source,
                "interval": req.interval,
                "headers": req.headers,
                "progress": [self.i + 1, len(self.todo)],
                "label": self.todo[self.i].label,
            }
        )

    def feed(self, status: int, body: str) -> None:
        if self.pending is None:
            return
        head = (body or "").lstrip()[:200].lower()
        if status == 200 and (head.startswith("<!doctype html") or head.startswith("<html")):
            status, body = 0, ""
        self._advance(Response(int(status), body or ""))


def citation_session(path: str, filename: str) -> CitationSession:
    return CitationSession(path, filename)
