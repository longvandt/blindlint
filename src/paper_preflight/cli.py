"""Command-line interface: `preflight check`, `preflight notation`, `preflight rules`, `preflight venues`."""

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
from .venues import FIELDS, VENUES, Venue, VenueFileError, custom_venue, get_venue, load_venue_file, search_venues


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="preflight",
        description="Lint a paper before you submit it: anonymity leaks, page limits, required sections.",
    )
    p.add_argument("--version", action="version", version=f"paper-preflight {__version__}")
    sub = p.add_subparsers(dest="command")

    c = sub.add_parser("check", help="check PDFs, .tex files or LaTeX project folders")
    c.add_argument("paths", nargs="+", help="paper.pdf, main.tex, or a LaTeX project directory")
    c.add_argument("--venue", help=f"venue rules to apply, e.g. iclr, acl, cvpr ({len(VENUES)} built in; see `preflight venues`)")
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
    c.add_argument(
        "--fix",
        action="store_true",
        help="fix what has one right answer (template mode, acknowledgements, PDF author metadata, rounding), then check again",
    )
    c.add_argument("--diff", action="store_true", help="show the fixes --fix would make as a diff, and change nothing")
    c.add_argument(
        "--unsafe-fixes",
        action="store_true",
        help='with --fix or --diff, also reword self-citations ("our previous work" -> "prior work") and copy result-file '
        "values into mismatched \\pfnum",
    )

    u = sub.add_parser("ui", help="open a local web page: drop a PDF, pick a venue, see the findings")
    u.add_argument("--port", type=int, default=8765)
    u.add_argument("--no-browser", action="store_true", help="do not open a browser window")

    nt = sub.add_parser("notation", help="print the paper's notation table: every symbol, its meaning, where it is defined")
    nt.add_argument("path", help="main.tex or a LaTeX project directory (a PDF works too, with less detail)")
    nt.add_argument("--format", choices=["markdown", "latex", "csv", "json"], default="markdown")
    nt.add_argument("--all", action="store_true", help="also list symbols that are used but never defined")
    nt.add_argument(
        "--sort", choices=["alpha", "appearance"], default="alpha", help="group by alphabet (default) or keep reading order"
    )
    nt.add_argument("-o", "--output", type=Path, help="write to this file instead of the terminal")

    n = sub.add_parser("numbers", help="helpers for numbers with provenance (\\pfnum)")
    nsub = n.add_subparsers(dest="numbers_command")
    k = nsub.add_parser("keys", help="list the keys and values preflight reads from result files")
    k.add_argument("paths", nargs="+", help="result files or folders")
    k.add_argument("--grep", help="only keys containing this text")
    nsub.add_parser("latex", help="print the two LaTeX lines that define \\pfnum and \\pfresults")

    sub.add_parser("rules", help="list all rules")
    v = sub.add_parser("venues", help="list or search built-in venues and where their numbers come from")
    v.add_argument("query", nargs="?", help="search by name, alias, full name or field, e.g. `neurips`, `robotics`")
    v.add_argument("--search", "-s", dest="search", metavar="TEXT", help="same as the positional search text")
    v.add_argument("--field", choices=sorted(FIELDS), help="only venues in this field")
    v.add_argument("--json", action="store_true", help="print the matching venues as JSON")
    v.add_argument("--markdown", action="store_true", help="print a Markdown table of the venues (used for docs/VENUES.md)")
    v.add_argument(
        "--validate",
        nargs="*",
        metavar="FILE",
        help="check venue TOML files against the schema (default: all built-in files) and exit",
    )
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
        from .fix import FIXERS

        for r in all_rules():
            fx = FIXERS.get(r.id)
            tag = "" if fx is None else ("  [--fix]" if fx.safe else "  [--unsafe-fixes]")
            print(f"{r.id}  {r.severity.value:<7} {r.module:<10} {r.name}{tag}\n        {r.description}")
        return 0
    if args.command == "numbers":
        return run_numbers(args, parser)
    if args.command == "venues":
        return run_venues(args)
    if args.command != "check":
        parser.print_help()
        return 2
    return run_check(args)


def run_venues(args: argparse.Namespace) -> int:
    if args.validate is not None:
        from .venues import DATA_DIR, load_venues

        try:
            if args.validate:
                for f in args.validate:
                    load_venue_file(Path(f))
                n = len(args.validate)
            else:
                n = len(load_venues(DATA_DIR))
        except VenueFileError as e:
            print(f"preflight: {e}", file=sys.stderr)
            return 1
        print(f"{n} venue file{'s' if n != 1 else ''} OK")
        return 0

    query = args.search or args.query or ""
    found = search_venues(query, field=args.field)
    if args.json:
        import json

        print(json.dumps([v.to_dict() for v in found], indent=2, ensure_ascii=False))
        return 0
    if args.markdown:
        print(venues_markdown(found))
        return 0
    if not found:
        print(f"no venue matches {query!r}; use --max-pages N for a venue that is not built in", file=sys.stderr)
        return 1
    for v in found:
        print(_venue_block(v))
    if not query and not args.field:
        print(f"{len(found)} venues. Search with `preflight venues WORD`, e.g. `preflight venues robotics`.")
    return 0


def venues_markdown(venues: list[Venue]) -> str:
    out = [
        "# Venues",
        "",
        "Generated by `preflight venues --markdown > docs/VENUES.md`; do not edit by hand. Each venue is one file in",
        "[`src/paper_preflight/venues/data/`](../src/paper_preflight/venues/data/). To add or fix one, see",
        "[CONTRIBUTING.md](../CONTRIBUTING.md#adding-or-fixing-a-venue).",
        "",
        f"{len(venues)} venues, {sum(v.verified for v in venues)} checked against the official call. "
        "Unverified ones come from earlier calls and need someone to check them.",
    ]
    by_field: dict[str, list[Venue]] = {}
    for v in venues:
        by_field.setdefault(v.fields[0], []).append(v)
    for field in FIELDS:
        if field not in by_field:
            continue
        out += [
            "",
            f"## {FIELDS[field]}",
            "",
            "| Key | Venue | Limit | Review | Checked | Also accepts |",
            "|---|---|---|---|---|---|",
        ]
        for v in sorted(by_field[field], key=lambda v: v.name.lower()):
            limit = v.label[len(v.name) + 2 : -1]
            checked = f"[{v.checked}]({v.source})" if v.verified else f"[unverified]({v.source})"
            aliases = ", ".join(f"`{a}`" for a in v.aliases)
            out.append(f"| `{v.key}` | {v.full_name} | {limit} | {v.review} | {checked} | {aliases} |")
    return "\n".join(out)


def _venue_block(v: Venue) -> str:
    status = f"checked {v.checked}" if v.verified else "UNVERIFIED, check the official call"
    aliases = f"  also: {', '.join(v.aliases)}" if v.aliases else ""
    lines = [
        f"{v.key:<16} {v.label}  [{v.review}; {status}]{aliases}",
        f"{'':<16} {v.full_name}",
    ]
    if v.notes:
        lines.append(f"{'':<16} {v.notes}")
    lines.append(f"{'':<16} {v.source}")
    return "\n".join(lines)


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

    if args.fix or args.diff:
        changed = run_fixes(args, ctx, ignore)
        if args.diff:
            return 1 if changed else 0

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
        if venue is not None and args.format == "text":
            if not venue.verified:
                print(f"note: the {venue.name} rules here are unverified; check them against {venue.source}")
            if venue.review == "single-blind":
                print(f"note: {venue.name} is single-blind, so anonymity checks were skipped.")
        if venue is None and args.format == "text":
            print("tip: pass --venue to check page limits and required sections; `preflight venues` lists them.")
        if not ctx.identity and args.format == "text" and not (venue and venue.review == "single-blind"):
            print("tip: add your names and affiliations with --identity or in preflight.toml to catch them anywhere.")

    if load_failed:
        return 2
    if args.fail_on == "never":
        return 0
    threshold = Severity.ERROR.rank if args.fail_on == "error" else Severity.WARNING.rank
    worst = max((f.severity.rank for fs in results.values() for f in fs), default=-1)
    return 1 if worst >= threshold else 0


def run_fixes(args: argparse.Namespace, ctx: Context, ignore: set[str]) -> bool:
    """Apply (--fix) or print (--diff) the automatic fixes. Returns whether anything would change."""
    from .fix import plan_fixes

    changed = False
    for path in args.paths:
        try:
            plan = plan_fixes(path, ctx, ignore, unsafe=args.unsafe_fixes)
        except LoadError:
            continue  # the check below reports it
        changed |= plan.changed
        verb = "would fix" if args.diff else "fixed"
        if args.diff:
            sys.stdout.write(plan.diff())
        elif plan.changed:
            try:
                plan.write()
            except Exception as e:  # never leave a half-written paper without saying so
                print(f"preflight: could not write fixes for {path}: {e}", file=sys.stderr)
                continue
        if plan.applied:
            print(
                f"preflight: {verb} {len(plan.applied)} issue{'s' if len(plan.applied) != 1 else ''} in {path}", file=sys.stderr
            )
            for a in plan.applied:
                where = f"{a.file}:{a.line}" if a.line else a.file
                print(f"  {a.rule_id}  {where}  {a.note}", file=sys.stderr)
        if plan.unsafe_skipped and not args.unsafe_fixes:
            n = plan.unsafe_skipped
            print(
                f"preflight: {n} more fix{'es' if n != 1 else ''} in {path} need --unsafe-fixes "
                "(they reword sentences or trust result files over the paper)",
                file=sys.stderr,
            )
    if not changed:
        print("preflight: nothing to fix automatically", file=sys.stderr)
    return changed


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
