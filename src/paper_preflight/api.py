"""Plain functions behind the web UIs: the local server (`preflight ui`) and the in-browser Pyodide demo.

Nothing here imports server modules, so it runs unchanged inside Pyodide. The network is only used when the
caller asks for online reference checks: the local server then looks references up from Python, and the browser
demo drives `CitationSession` from JavaScript, which does the fetching.
"""

from __future__ import annotations

import base64
import json
import sys
import tempfile
from pathlib import Path

from .citations.refs import references_for, should_check
from .citations.sources import Request, Response, settings_from
from .citations.verify import SKIPPED, Result, lookup
from .engine import check_document, skipped_modules
from .loaders import load
from .numbers.results import NumbersSettings, ResultSpec
from .registry import Context
from .venues import VENUES, custom_venue, get_venue


def venues() -> list[dict]:
    return [v.to_dict() for v in VENUES.values()]


MAX_ZIP_BYTES = 300 * 1024 * 1024
MAX_ZIP_FILES = 5000


def _unpack_zip(data: bytes, dest: Path) -> Path:
    """Unpack a zipped LaTeX project safely (no absolute paths, no '..', bounded size) and return its root."""
    import io
    import zipfile

    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as e:
        raise ValueError("That .zip file could not be opened.") from e
    infos = [i for i in zf.infolist() if not i.is_dir()]
    if len(infos) > MAX_ZIP_FILES or sum(i.file_size for i in infos) > MAX_ZIP_BYTES:
        raise ValueError("That .zip file is too large to check here; use the command line instead.")
    root = dest / "project"
    for info in infos:
        name = Path(info.filename)
        if name.is_absolute() or ".." in name.parts or name.parts[:1] == ("__MACOSX",):
            continue
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(zf.read(info))
    if not any(root.rglob("*.tex")):
        raise ValueError("No .tex files in that .zip file.")
    # A zip of a folder has one top-level directory; check the folder itself.
    entries = list(root.iterdir())
    return entries[0] if len(entries) == 1 and entries[0].is_dir() else root


def run_check(data: bytes, filename: str, options: dict) -> dict:
    suffix = Path(filename).suffix.lower()
    if suffix not in (".pdf", ".tex", ".zip", ".bib"):
        raise ValueError("Drop a .pdf file, a single .tex or .bib file, or a .zip of your LaTeX project.")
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
    notation = None
    with tempfile.TemporaryDirectory(prefix="preflight-") as tmp:
        if suffix == ".zip":
            path = _unpack_zip(data, Path(tmp))
        else:
            path = Path(tmp) / f"upload{suffix}"
            path.write_bytes(data)
        ctx.numbers = NumbersSettings(results=_write_results(Path(tmp) / "results", options.get("results") or []))
        findings = check_document(path, ctx, set(options.get("ignore", [])))
        if suffix not in (".pdf", ".bib"):
            from .notation.table import notation_rows, render_table

            rows = notation_rows(load(path))
            notation = {"rows": rows[:500], "latex": render_table(rows, "latex"), "markdown": render_table(rows, "markdown")}
    out = _finding_dicts(findings, filename, f"upload{suffix}:")
    if notation:
        for r in notation["rows"]:
            r["defined_at"] = r["defined_at"].replace(f"upload{suffix}:", f"{filename}:")
    return {
        "file": filename,
        "venue": venue.label if venue else None,
        "venue_info": venue.to_dict() if venue else None,
        "skipped": sorted(skipped_modules(ctx)),
        "findings": out,
        "notation": notation,
    }


def _finding_dicts(findings, filename: str, temp_prefix: str = "") -> list[dict]:
    out = []
    for f in findings:
        d = f.to_dict()
        d["file"] = filename
        d["location"] = str(f.location)
        if temp_prefix:
            d["location"] = d["location"].replace(temp_prefix, f"{filename}:")
            d["message"] = d["message"].replace(temp_prefix, f"{filename}:")
        out.append(d)
    return out


def _write_results(folder: Path, results: list) -> list[ResultSpec]:
    """Result files sent along with the paper: [{"name": "main.json", "b64": "..."}]. Matched to \\pfresults by name."""
    specs = []
    folder.mkdir(exist_ok=True)
    for i, r in enumerate(results):
        name = Path(str(r.get("name") or f"results{i}.json")).name
        target = folder / str(i)
        target.mkdir()
        f = target / name
        try:
            f.write_bytes(base64.b64decode(r.get("b64") or ""))
        except ValueError as e:
            raise ValueError(f"{name}: could not read the uploaded file") from e
        specs.append(ResultSpec(f, name=name, origin="uploaded results"))
    return specs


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
            if suffix == ".zip":
                p = _unpack_zip(Path(path).read_bytes(), Path(tmp))
            else:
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
