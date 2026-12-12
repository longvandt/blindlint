"""`blindlint mcp`: an MCP server over stdio, so AI assistants can run blindlint on a paper.

Works with any client that speaks the Model Context Protocol over stdio (Claude Desktop, Claude Code, Cursor,
VS Code, Codex CLI, Gemini CLI, ...). It is a thin layer over the same functions as `blindlint check`, and it
needs no extra packages: the protocol here is JSON-RPC 2.0, one message per line on stdin/stdout.

The server runs on the user's computer and reads papers from local paths, like the command line does. Nothing is
sent anywhere unless the assistant asks for `online` reference checks (reference titles only, never the paper).
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import traceback
from pathlib import Path
from typing import Any

from . import __version__

# Revisions of the initialize handshake this server speaks, oldest to newest. Tools-only servers look the same in all.
PROTOCOL_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")

INSTRUCTIONS = """blindlint checks an academic paper before submission: author-identity leaks for double-blind \
review, venue page and word limits and required sections, numbers in the text against result files, and (with \
online=true) whether every reference exists. Call check_paper with the path to a PDF, main.tex, LaTeX project folder, \
.zip, .bib, Git or Overleaf link. Pass venue (find the key with find_venue) and the authors' names and affiliations \
as identity; without identity, only generic leaks are found. Report findings by severity and suggest exact fixes; \
do not invent problems the report does not list, and say when a finding looks like a false alarm."""

_STR_LIST = {"type": "array", "items": {"type": "string"}}

_CHECK_OPTIONS = {
    "venue": {"type": "string", "description": "Venue key or alias, e.g. iclr, neurips, acl, cvpr. See find_venue."},
    "max_pages": {"type": "integer", "description": "Page limit for a venue that is not built in (instead of venue)."},
    "identity": {**_STR_LIST, "description": "Author names, affiliations, handles that must not appear in the paper."},
    "allow_urls": {
        **_STR_LIST,
        "description": "URLs containing any of these substrings are fine (e.g. anonymous.4open.science).",
    },
    "ignore": {**_STR_LIST, "description": "Rule IDs to skip, e.g. ANON002. See list_rules."},
    "online": {
        "type": "boolean",
        "description": "Also look every reference up in Crossref, DBLP, Semantic Scholar, OpenAlex and arXiv "
        "(sends reference titles, never the paper). Slower: can take a minute or more.",
    },
    "document": {
        "type": "string",
        "enum": ["auto", "paper", "thesis", "book"],
        "description": "What the document is. auto (default) guesses from its front matter; a thesis or book gets "
        "only the reference checks (with online=true), a paper gets every check.",
    },
    "format": {
        "type": "string",
        "enum": ["markdown", "json"],
        "description": "markdown (default): the readiness report. json: findings as data.",
    },
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "check_paper",
        "title": "Check a paper",
        "description": "Run all blindlint checks on a paper and return the readiness report (score, what lowers it, "
        "every finding with its location and a fix hint). Reads blindlint.toml next to the paper if there is one.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Absolute path to a .pdf, .tex, .bib, LaTeX project folder or .zip; "
                    "or a Git repository URL or Overleaf project link.",
                },
                "results": {**_STR_LIST, "description": "Result files or folders to check \\pfnum numbers against."},
                **_CHECK_OPTIONS,
            },
            "required": ["path"],
        },
        "annotations": {"readOnlyHint": True, "openWorldHint": True},
    },
    {
        "name": "check_latex",
        "title": "Check LaTeX source text",
        "description": "Run the blindlint checks on LaTeX source given as text (one .tex file's content), for when "
        "the paper is not saved on disk. Page limits need the PDF and are not checked here.",
        "inputSchema": {
            "type": "object",
            "properties": {"tex": {"type": "string", "description": "The LaTeX source."}, **_CHECK_OPTIONS},
            "required": ["tex"],
        },
        "annotations": {"readOnlyHint": True, "openWorldHint": True},
    },
    {
        "name": "find_venue",
        "title": "Find a venue",
        "description": "Search the built-in conferences and journals by name, alias, full name or field. Returns each "
        "venue's key, page or word limit, review type (double-blind or not), required sections, official source and "
        "when it was last checked.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "e.g. neurips, robotics, nature. Empty lists all."},
                "field": {"type": "string", "description": "Only venues in this field, e.g. ml, nlp, cv."},
            },
        },
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    },
    {
        "name": "list_rules",
        "title": "List the checks",
        "description": "Every blindlint rule: its ID, severity, module and what it looks for.",
        "inputSchema": {"type": "object", "properties": {}},
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    },
    {
        "name": "notation_table",
        "title": "Notation table",
        "description": "The paper's notation table: every math symbol, its meaning, and where it is defined.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Absolute path to main.tex, a LaTeX project folder, .zip or PDF."},
                "format": {"type": "string", "enum": ["markdown", "latex", "csv", "json"]},
                "include_undefined": {"type": "boolean", "description": "Also list symbols used but never defined."},
            },
            "required": ["path"],
        },
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    },
]


class ToolError(Exception):
    """A problem the assistant should see and can fix (bad path, unknown venue)."""


# ---- tools -------------------------------------------------------------------------------------------------


def check_paper(args: dict) -> str:
    from .cli import _check_context, _own_config, _relabel
    from .config import ConfigError, find_config, load_config
    from .engine import check_document, skipped_modules
    from .loaders import LoadError
    from .score import report_entry
    from .sources import is_remote, materialize
    from .text_report import render_markdown

    spec = str(args.get("path") or "").strip()
    if not spec:
        raise ToolError("path is required")
    if not is_remote(spec):
        p = Path(spec).expanduser()
        if not p.is_absolute():
            raise ToolError(f"{spec}: give an absolute path (the server does not know your working folder)")
        if not p.exists():
            raise ToolError(f"{spec}: no such file or folder")
        spec = str(p)
    ns = _namespace(args, [spec])
    try:
        cfg_path = find_config(Path(spec) if Path(spec).is_dir() else Path(spec).parent) if not is_remote(spec) else None
        ctx, ignore = _check_context(ns, load_config(cfg_path))
        with materialize(spec) as local:
            if cfg_path is None and local != Path(spec):
                own = _own_config(local)
                if own is not None:
                    ctx, ignore = _check_context(ns, load_config(own))
            findings = [_relabel(f, local, spec) for f in check_document(local, ctx, ignore)]
            kind = "pdf" if local.suffix.lower() == ".pdf" else "tex"
    except KeyError as e:
        raise ToolError(f"unknown venue {args.get('venue')!r}: use find_venue to look up the key, or max_pages") from e
    except (LoadError, ConfigError) as e:
        raise ToolError(str(e)) from e
    entry = report_entry(spec, findings, ctx, kind, ignore, skipped_modules(ctx))
    if args.get("format") == "json":
        return json.dumps(entry, indent=2, ensure_ascii=False)
    return render_markdown([entry]) + _notes(ctx)


def check_latex(args: dict) -> str:
    tex = args.get("tex")
    if not isinstance(tex, str) or not tex.strip():
        raise ToolError("tex is required")
    with tempfile.TemporaryDirectory(prefix="blindlint-mcp-") as tmp:
        main = Path(tmp) / "main.tex"
        main.write_text(tex, encoding="utf-8")
        out = check_paper({**args, "path": str(main)})
    return out.replace(str(main), "main.tex")


def find_venue(args: dict) -> str:
    from .venues import FIELDS, search_venues

    field = args.get("field") or None
    if field and field not in FIELDS:
        raise ToolError(f"unknown field {field!r}; one of: {', '.join(sorted(FIELDS))}")
    found = search_venues(str(args.get("query") or ""), field=field)
    if not found:
        return f"No venue matches {args.get('query')!r}. Use max_pages in check_paper for a venue that is not built in."
    rows = []
    for v in found[:50]:
        d = v.to_dict()
        d["status"] = "unverified" if not v.verified else (v.stale_reason() or "checked")
        rows.append(d)
    more = f"\n({len(found) - 50} more; narrow the query.)" if len(found) > 50 else ""
    return json.dumps(rows, indent=2, ensure_ascii=False) + more


def list_rules(args: dict) -> str:
    from .registry import all_rules

    return "\n".join(f"{r.id} [{r.severity.value}, {r.module}] {r.name}: {r.description}" for r in all_rules())


def notation_table(args: dict) -> str:
    from .loaders import LoadError, load
    from .notation.table import notation_rows, pdf_rows, render_table
    from .sources import materialize

    path = Path(str(args.get("path") or "")).expanduser()
    if not path.is_absolute() or not path.exists():
        raise ToolError(f"{path}: give an absolute path to an existing file or folder")
    try:
        with materialize(str(path)) as local:
            doc = load(local)
    except LoadError as e:
        raise ToolError(str(e)) from e
    if doc.kind == "tex":
        rows = notation_rows(doc, include_undefined=bool(args.get("include_undefined")))
    else:
        rows = pdf_rows(doc)
    if not rows:
        return "No symbol definitions found."
    return render_table(rows, args.get("format") or "markdown")


HANDLERS = {
    "check_paper": check_paper,
    "check_latex": check_latex,
    "find_venue": find_venue,
    "list_rules": list_rules,
    "notation_table": notation_table,
}


def _namespace(args: dict, paths: list[str]) -> argparse.Namespace:
    """Turn tool arguments into the same options `blindlint check` parses, so both behave alike."""
    from .cli import build_parser

    argv = ["check", *paths]
    if args.get("max_pages"):
        argv += ["--max-pages", str(int(args["max_pages"]))]
    elif args.get("venue"):
        argv += ["--venue", str(args["venue"])]
    for key, flag in (
        ("identity", "--identity"),
        ("allow_urls", "--allow-url"),
        ("ignore", "--ignore"),
        ("results", "--results"),
    ):
        values = args.get(key) or []
        if isinstance(values, str):
            values = [values]
        for v in values:
            if str(v).strip():
                argv += [flag, str(v).strip()]
    if args.get("online"):
        argv.append("--online")
    if args.get("document"):
        argv += ["--as", str(args["document"])]
    try:
        ns = build_parser().parse_args(argv)
    except SystemExit as e:  # argparse already wrote the reason to stderr
        raise ToolError("invalid arguments") from e
    for r in ns.results:
        if not Path(r).is_absolute():
            raise ToolError(f"{r}: result paths must be absolute")
    return ns


def _notes(ctx) -> str:
    dt = ctx.detected
    if dt is not None and dt.references_only:
        how = f"looks like a {dt.kind} ({dt.reason})" if dt.auto else f"was checked as a {dt.kind}"
        notes = [f"The document {how}, so only its references were checked. Pass document=paper to run every check."]
        if not ctx.online:
            notes.append("References were not looked up; pass online=true, since references are all a thesis gets.")
        return "\nNotes for the assistant:\n" + "".join(f"- {n}\n" for n in notes)
    venue, notes = ctx.venue, []
    if venue is not None and not venue.verified:
        notes.append(f"The {venue.name} rules are unverified; check them against {venue.source}.")
    elif venue is not None and venue.stale_reason():
        notes.append(f"The {venue.name} rules may be out of date ({venue.stale_reason()}); check {venue.source}.")
    if venue is None:
        notes.append("No venue given, so page limits and required sections were not checked.")
    if not ctx.identity and not (venue and venue.review == "single-blind"):
        notes.append("No identity given: pass the authors' names and affiliations to catch them anywhere in the paper.")
    if not ctx.online:
        notes.append("References were not looked up; pass online=true to catch invented citations.")
    return "\nNotes for the assistant:\n" + "".join(f"- {n}\n" for n in notes) if notes else ""


# ---- protocol ----------------------------------------------------------------------------------------------


def handle(msg: dict) -> dict | None:
    """Answer one JSON-RPC message. Returns None for notifications."""
    method, mid = msg.get("method"), msg.get("id")
    is_request = "id" in msg
    params = msg.get("params") or {}
    if method is None:  # a response to something we never send
        return None
    try:
        if method == "initialize":
            asked = params.get("protocolVersion")
            result: Any = {
                "protocolVersion": asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[-1],
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "blindlint", "title": "blindlint", "version": __version__},
                "instructions": INSTRUCTIONS,
            }
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            result = _call(params.get("name"), params.get("arguments") or {})
        elif not is_request:
            return None  # notifications/initialized, notifications/cancelled, ...
        else:
            return _error(mid, -32601, f"method not found: {method}")
    except _RpcError as e:
        return _error(mid, e.code, str(e))
    return {"jsonrpc": "2.0", "id": mid, "result": result} if is_request else None


class _RpcError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code


def _call(name: Any, arguments: dict) -> dict:
    fn = HANDLERS.get(name)
    if fn is None:
        raise _RpcError(-32602, f"unknown tool: {name}")
    if not isinstance(arguments, dict):
        raise _RpcError(-32602, "arguments must be an object")
    try:
        text, is_error = fn(arguments), False
    except ToolError as e:
        text, is_error = f"blindlint: {e}", True
    except Exception as e:  # keep the server alive; show the assistant what broke
        traceback.print_exc(file=sys.stderr)
        text, is_error = (
            f"blindlint crashed: {type(e).__name__}: {e}. Please report it at https://github.com/longvandt/blindlint/issues",
            True,
        )
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


def _error(mid: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}


def serve(stdin=None, stdout=None) -> int:
    """Read JSON-RPC messages line by line until stdin closes. Logs go to stderr; stdout carries only protocol."""
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    real_stdout, sys.stdout = sys.stdout, sys.stderr  # stray prints from checks must not corrupt the stream
    try:
        for line in stdin:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                reply: Any = _error(None, -32700, "parse error")
            else:
                if isinstance(msg, list):  # a batch (2025-03-26 only)
                    reply = [r for r in (handle(m) for m in msg if isinstance(m, dict)) if r is not None] or None
                elif isinstance(msg, dict):
                    reply = handle(msg)
                else:
                    reply = _error(None, -32600, "invalid request")
            if reply is not None:
                stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
                stdout.flush()
    finally:
        sys.stdout = real_stdout
    return 0
