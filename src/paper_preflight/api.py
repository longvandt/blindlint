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
from .score import coverage, readiness
from .text_report import render_markdown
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
    if suffix not in (".pdf", ".tex", ".zip"):
        raise ValueError("Drop a .pdf file, a single .tex file, or a .zip of your LaTeX project.")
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
    notation = None
    with tempfile.TemporaryDirectory(prefix="preflight-") as tmp:
        if suffix == ".zip":
            path = _unpack_zip(data, Path(tmp))
        else:
            path = Path(tmp) / f"upload{suffix}"
            path.write_bytes(data)
        ctx.numbers = NumbersSettings(results=_write_results(Path(tmp) / "results", options.get("results") or []))
        findings = check_document(path, ctx, set(options.get("ignore", [])))
        if suffix != ".pdf":
            from .loaders import load
            from .notation.table import notation_rows, render_table

            rows = notation_rows(load(path))
            notation = {"rows": rows[:500], "latex": render_table(rows, "latex"), "markdown": render_table(rows, "markdown")}
    out = []
    for f in findings:
        d = f.to_dict()
        d["file"] = filename
        d["location"] = str(f.location).replace(f"upload{suffix}:", f"{filename}:")
        d["message"] = d["message"].replace(f"upload{suffix}:", f"{filename}:")
        out.append(d)
    if notation:
        for r in notation["rows"]:
            r["defined_at"] = r["defined_at"].replace(f"upload{suffix}:", f"{filename}:")
    skipped = sorted(skipped_modules(ctx))
    result = {
        "file": filename,
        "venue": venue.label if venue else None,
        "venue_info": venue.to_dict() if venue else None,
        "skipped": skipped,
        "findings": out,
        "readiness": readiness(findings).to_dict(),
        "coverage": coverage("pdf" if suffix == ".pdf" else "tex", venue, bool(ctx.identity), options.get("ignore", []), skipped),
        "notation": notation,
    }
    result["report_markdown"] = render_markdown([result])
    result["report_ai"] = render_markdown([result], for_ai=True)
    return result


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
