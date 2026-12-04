"""Command-line interface: `preflight check`, `preflight notation`, `preflight rules`, `preflight venues`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .config import ConfigError, find_config, load_config
from .engine import check_document
from .loaders import LoadError
from .model import Severity
from .registry import Context, all_rules
from .report import format_github, format_json, format_text
from .venues import VENUES, custom_venue, get_venue


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="preflight",
        description="Lint a paper before you submit it: anonymity leaks, page limits, required sections.",
    )
    p.add_argument("--version", action="version", version=f"paper-preflight {__version__}")
    sub = p.add_subparsers(dest="command")

    c = sub.add_parser("check", help="check PDFs, .tex files or LaTeX project folders")
    c.add_argument("paths", nargs="+", help="paper.pdf, main.tex, or a LaTeX project directory")
    c.add_argument("--venue", help=f"venue rules to apply: {', '.join(sorted(VENUES))}")
    c.add_argument("--max-pages", type=int, help="page limit for a venue not in the list")
    c.add_argument(
        "--identity",
        action="append",
        default=[],
        metavar="TERM",
        help="a name, affiliation or handle that must not appear (repeatable)",
    )
    c.add_argument(
        "--allow-url", action="append", default=[], metavar="SUBSTRING", help="URLs containing this text are fine (repeatable)"
    )
    c.add_argument("--ignore", action="append", default=[], metavar="RULE", help="skip a rule, e.g. ANON002 (repeatable)")
    c.add_argument("--config", type=Path, help="path to preflight.toml (default: search from the current directory up)")
    c.add_argument("--format", choices=["text", "json", "github"], default="text")
    c.add_argument(
        "--fail-on",
        choices=["error", "warning", "never"],
        default="error",
        help="exit with status 1 when findings at this level or above exist (default: error)",
    )
    c.add_argument("--show-info", action="store_true", help="also show notes such as the page count")

    u = sub.add_parser("ui", help="open a local web page: drop a PDF, pick a venue, see the findings")
    u.add_argument("--port", type=int, default=8765)
    u.add_argument("--no-browser", action="store_true", help="do not open a browser window")

    n = sub.add_parser("notation", help="print the paper's notation table: every symbol, its meaning, where it is defined")
    n.add_argument("path", help="main.tex or a LaTeX project directory (a PDF works too, with less detail)")
    n.add_argument("--format", choices=["markdown", "latex", "csv", "json"], default="markdown")
    n.add_argument("--all", action="store_true", help="also list symbols that are used but never defined")
    n.add_argument(
        "--sort", choices=["alpha", "appearance"], default="alpha", help="group by alphabet (default) or keep reading order"
    )
    n.add_argument("-o", "--output", type=Path, help="write to this file instead of the terminal")

    sub.add_parser("rules", help="list all rules")
    sub.add_parser("venues", help="list built-in venues and where their numbers come from")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "ui":
        from .ui import serve

        serve(port=args.port, open_browser=not args.no_browser)
        return 0
    if args.command == "notation":
        return run_notation(args)
    if args.command == "rules":
        for r in all_rules():
            print(f"{r.id}  {r.severity.value:<7} {r.module:<10} {r.name}\n        {r.description}")
        return 0
    if args.command == "venues":
        for v in VENUES.values():
            print(f"{v.key:<12} {v.label}, checked {v.checked}\n             {v.notes}\n             {v.source}")
        return 0
    if args.command != "check":
        parser.print_help()
        return 2
    return run_check(args)


def run_check(args: argparse.Namespace) -> int:
    try:
        cfg_path = args.config or find_config(Path.cwd())
        cfg = load_config(cfg_path)
    except ConfigError as e:
        print(f"preflight: {e}", file=sys.stderr)
        return 2

    venue = None
    try:
        if args.max_pages:
            venue = custom_venue(args.max_pages)
        elif args.venue or cfg.venue:
            venue = get_venue(args.venue or cfg.venue)
        elif cfg.max_pages:
            venue = custom_venue(cfg.max_pages)
    except KeyError as e:
        print(f"preflight: {e.args[0]}", file=sys.stderr)
        return 2

    ctx = Context(venue=venue, identity=cfg.identity + args.identity, allow_urls=cfg.allow_urls + args.allow_url)
    ignore = set(cfg.ignore) | set(args.ignore)

    results = {}
    load_failed = False
    for path in args.paths:
        try:
            findings = check_document(path, ctx, ignore)
        except LoadError as e:
            print(f"preflight: {e}", file=sys.stderr)
            load_failed = True
            continue
        results[path] = findings

    shown = {k: [f for f in v if args.show_info or f.severity is not Severity.INFO] for k, v in results.items()}
    if args.format == "json":
        print(format_json(shown))
    elif args.format == "github":
        print(format_github(shown))
    else:
        print(format_text(shown))
        if venue is None and args.format == "text":
            print("tip: pass --venue to check page limits and required sections; `preflight venues` lists them.")
        if not ctx.identity and args.format == "text":
            print("tip: add your names and affiliations with --identity or in preflight.toml to catch them anywhere.")

    if load_failed:
        return 2
    if args.fail_on == "never":
        return 0
    threshold = Severity.ERROR.rank if args.fail_on == "error" else Severity.WARNING.rank
    worst = max((f.severity.rank for fs in results.values() for f in fs), default=-1)
    return 1 if worst >= threshold else 0


def run_notation(args: argparse.Namespace) -> int:
    from .loaders import load
    from .notation.table import notation_rows, pdf_rows, render_table

    try:
        doc = load(args.path)
    except LoadError as e:
        print(f"preflight: {e}", file=sys.stderr)
        return 2
    rows = notation_rows(doc, include_undefined=args.all, sort=args.sort) if doc.kind == "tex" else pdf_rows(doc)
    out = render_table(rows, args.format)
    if args.output:
        args.output.write_text(out, encoding="utf-8")
        print(f"wrote {len(rows)} symbols to {args.output}", file=sys.stderr)
    else:
        print(out, end="")
    if not rows:
        print("preflight: no symbol definitions found", file=sys.stderr)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
