"""Run rules over documents."""

from __future__ import annotations

from pathlib import Path

from .doctype import resolve
from .loaders import load
from .model import Finding
from .registry import Context, all_rules

# What a thesis or a book is checked for: its references (no double-blind review, no venue page limit)
REFERENCE_MODULES = {"citations"}


def check_document(path: str | Path, ctx: Context, ignore: set[str] | None = None) -> list[Finding]:
    doc = load(path)
    ctx.detected = resolve(doc, ctx.doc_type)
    ignore = {i.upper() for i in (ignore or set())}
    findings: list[Finding] = []
    skip = skipped_modules(ctx)
    for r in all_rules():
        if r.id in ignore or r.module in skip:
            continue
        findings.extend(r.run(doc, ctx))
    return _dedupe(findings)


def skipped_modules(ctx: Context) -> set[str]:
    """Rule modules that do not run: anonymity checks at a single-blind venue, everything but the references for a
    thesis or a book, and citations unless online."""
    skip = set()
    detected = getattr(ctx, "detected", None)
    if detected is not None and detected.references_only:
        skip |= {r.module for r in all_rules()} - REFERENCE_MODULES
    if ctx.venue is not None and ctx.venue.review == "single-blind":
        skip.add("anonymity")
    if not getattr(ctx, "online", False):
        skip.add("citations")
    return skip


def _dedupe(findings: list[Finding]) -> list[Finding]:
    seen = set()
    out = []
    for f in findings:
        key = (f.rule_id, f.location, f.snippet, f.message)
        if key in seen:
            continue
        seen.add(key)
        out.append(f)
    out.sort(key=lambda f: (-f.severity.rank, f.location.file, f.location.page or 0, f.location.line or 0, f.rule_id))
    return out
