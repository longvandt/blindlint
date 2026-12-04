"""Command-line interface: `preflight check`, `preflight rules`, `preflight venues`."""

from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

from . import __version__
from .config import ConfigError, find_config, load_config
from .engine import check_document
from .loaders import LoadError
from .model import Severity
from .numbers.results import ResultSpec, describe, load_registry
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
    c.add_argument(
        "--results",
        action="append",
        default=[],
        metavar="PATH",
        help="result file or folder (JSON, JSONL, CSV, TensorBoard events) to check \\pfnum values against (repeatable)",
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

    n = sub.add_parser("numbers", help="helpers for numbers with provenance (\\pfnum)")
    nsub = n.add_subparsers(dest="numbers_command")
    k = nsub.add_parser("keys", help="list the keys and values preflight reads from result files")
    k.add_argument("paths", nargs="+", help="result files or folders")
    k.add_argument("--grep", help="only keys containing this text")
    nsub.add_parser("latex", help="print the two LaTeX lines that define \\pfnum and \\pfresults")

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
    if args.command == "rules":
        for r in all_rules():
            print(f"{r.id}  {r.severity.value:<7} {r.module:<10} {r.name}\n        {r.description}")
        return 0
    if args.command == "numbers":
        return run_numbers(args, parser)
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

    numbers = cfg.numbers
    if args.results:
        numbers = replace(numbers, results=numbers.results + [ResultSpec(Path(p), origin="--results") for p in args.results])
    ctx = Context(venue=venue, identity=cfg.identity + args.identity, allow_urls=cfg.allow_urls + args.allow_url, numbers=numbers)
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


def run_numbers(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    if args.numbers_command == "latex":
        from .numbers.latex import LATEX_SNIPPET

        print(LATEX_SNIPPET)
        return 0
    if args.numbers_command != "keys":
        parser.parse_args(["numbers", "--help"])
        return 2
    reg = load_registry([ResultSpec(Path(p)) for p in args.paths])
    for p in reg.problems:
        print(f"preflight: {p.message}", file=sys.stderr)
    rows = [r for r in describe(reg) if not args.grep or args.grep.lower() in r[0].lower()]
    width = max((len(k) for k, _, _ in rows), default=0)
    for key, value, _file in rows:
        print(f"{key:<{width}}  {value}")
    if not rows and not reg.problems:
        print("no numeric values found", file=sys.stderr)
    return 2 if reg.problems else 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
