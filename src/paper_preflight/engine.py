"""Run rules over documents."""

from __future__ import annotations

from pathlib import Path

from .loaders import load
from .model import Finding
from .registry import Context, all_rules


def check_document(path: str | Path, ctx: Context, ignore: set[str] | None = None) -> list[Finding]:
    doc = load(path)
    ignore = {i.upper() for i in (ignore or set())}
    findings: list[Finding] = []
    for r in all_rules():
        if r.id in ignore:
            continue
        findings.extend(r.run(doc, ctx))
    return _dedupe(findings)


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
