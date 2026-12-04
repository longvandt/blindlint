"""Plain functions behind the web UIs: the local server (`preflight ui`) and the in-browser Pyodide demo.

Nothing here touches the network or imports server modules, so it runs unchanged inside Pyodide.
"""

from __future__ import annotations

import base64
import json
import tempfile
from pathlib import Path

from .engine import check_document, skipped_modules
from .numbers.results import NumbersSettings, ResultSpec
from .registry import Context
from .venues import VENUES, custom_venue, get_venue


def venues() -> list[dict]:
    return [v.to_dict() for v in VENUES.values()]


def run_check(data: bytes, filename: str, options: dict) -> dict:
    suffix = Path(filename).suffix.lower()
    if suffix not in (".pdf", ".tex"):
        raise ValueError("Drop a .pdf (or a single .tex) file.")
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
    with tempfile.TemporaryDirectory(prefix="preflight-") as tmp:
        path = Path(tmp) / f"upload{suffix}"
        path.write_bytes(data)
        ctx.numbers = NumbersSettings(results=_write_results(Path(tmp) / "results", options.get("results") or []))
        findings = check_document(path, ctx, set(options.get("ignore", [])))
    out = []
    for f in findings:
        d = f.to_dict()
        d["file"] = filename
        d["location"] = str(f.location)
        out.append(d)
    return {
        "file": filename,
        "venue": venue.label if venue else None,
        "venue_info": venue.to_dict() if venue else None,
        "skipped": sorted(skipped_modules(ctx)),
        "findings": out,
    }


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
