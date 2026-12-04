"""CITE rules: references that do not exist, or exist with other authors.

These are the only rules that use the network. They do nothing unless the run is online (`--online`,
`online = true` in preflight.toml, or the checkbox in the web UI).
"""

from __future__ import annotations

from ..citations.refs import Reference, references_for
from ..citations.verify import AUTHORS, BAD_ID, NOT_FOUND, SKIPPED, UNCHECKED, VERIFIED, WRONG_ID, YEAR, Result
from ..model import Document, Finding, Location, Severity
from ..registry import Context, rule

MODULE = "citations"
KINDS = ("pdf", "tex", "bib")


def _ignored(ref: Reference, patterns: list[str]) -> bool:
    hay = " ".join(x for x in (ref.label, ref.title or "", ref.raw) if x).lower()
    return any(p.strip().lower() and (p.strip().lower() == ref.label.lower() or p.strip().lower() in hay) for p in patterns)


def citation_results(doc: Document, ctx: Context) -> list[Result]:
    """Look the document's references up once and remember the answer for the other CITE rules."""
    if not ctx.online:
        return []
    cached = doc.__dict__.get("_pf_citation_results")
    if cached is not None:
        return cached
    from ..citations.http import HttpClient, default_cache_dir
    from ..citations.sources import Settings
    from ..citations.verify import check_references

    settings = ctx.citations or Settings()
    fetch = ctx.fetch
    if fetch is None:
        fetch = HttpClient(contact=settings.contact, cache_dir=None if ctx.no_cache else default_cache_dir()).get
    refs = [r for r in references_for(doc) if not _ignored(r, ctx.ignore_refs)]
    results = check_references(refs, settings, fetch, ctx.progress)
    doc.__dict__["_pf_citation_results"] = results
    return results


def _snippet(ref: Reference) -> str:
    s = ref.raw if ref.kind in ("pdf", "bibitem") else ref.describe()
    return s if len(s) <= 220 else s[:219] + "…"


def _found(m) -> str:
    rec = m.record
    who = rec.authors[0].split()[-1] + (" et al." if len(rec.authors) > 1 else "") if rec.authors else ""
    bits = ", ".join(b for b in (who, str(rec.year) if rec.year else "", rec.source) if b)
    return f"“{rec.title}” ({bits})"


HINT_ID = "Copy the DOI or arXiv ID from the publisher's page or arxiv.org. An identifier that leads nowhere, or to another paper, is a typo or an invented reference."
HINT_MISSING = (
    "Look this one up by hand. Invented references look real: a plausible title, real authors, a real venue. "
    "Books, reports, web pages and very new preprints are sometimes not indexed; if it is genuine, add its key or "
    "title to ignore_refs in preflight.toml."
)
HINT_AUTHORS = "Check the author list against the paper itself. A real title with the wrong authors is a common sign of a reference written from memory or by a language model."


def findings_from_results(results: list[Result], file: str) -> list[Finding]:
    out: list[Finding] = []
    for r in results:
        ref = r.ref
        if r.status in (BAD_ID, WRONG_ID):
            msg = f"{r.detail[:1].upper()}{r.detail[1:]}"
            if r.status == WRONG_ID and r.match:
                msg += f": it is {_found(r.match)}"
            out.append(Finding("CITE001", Severity.ERROR, msg, ref.location, _snippet(ref), HINT_ID))
        elif r.status == NOT_FOUND:
            where = ", ".join(r.reached) or "any database"
            msg = f"Reference not found in {where}"
            if r.match and r.match.title >= 0.8:
                msg += f"; closest title is {_found(r.match)}"
            if r.failed:
                msg += f" ({', '.join(r.failed)} could not be reached)"
            sev = Severity.INFO if ref.weak else Severity.WARNING
            out.append(Finding("CITE002", sev, msg, ref.location, _snippet(ref), HINT_MISSING))
        elif r.status == AUTHORS and r.match:
            names = ", ".join(r.match.record.authors[:4]) + (" …" if len(r.match.record.authors) > 4 else "")
            msg = f"{_found(r.match)} exists, but none of its authors ({names}) are in this reference"
            out.append(Finding("CITE003", Severity.WARNING, msg, ref.location, _snippet(ref), HINT_AUTHORS))
        elif r.status == YEAR and r.match:
            msg = f"Year {ref.year} differs from {_found(r.match)}"
            out.append(
                Finding("CITE004", Severity.INFO, msg, ref.location, _snippet(ref), "Use the year of the version you cite.")
            )
    checked = [r for r in results if r.status != SKIPPED]
    if checked:
        n = {s: sum(1 for r in checked if r.status == s) for s in (VERIFIED, UNCHECKED)}
        msg = f"Checked {len(checked)} references online: {n[VERIFIED]} verified"
        sev = Severity.INFO
        if n[UNCHECKED]:
            msg += f", {n[UNCHECKED]} could not be checked because no database answered"
            sev = Severity.WARNING
        skipped = len(results) - len(checked)
        if skipped:
            msg += f"; {skipped} skipped (web pages, software, or no title)"
        out.append(Finding("CITE005", sev, msg, Location(file, where="references")))
    return out


def _rule_findings(rule_id: str, doc: Document, ctx: Context):
    return [f for f in findings_from_results(citation_results(doc, ctx), doc.name) if f.rule_id == rule_id]


@rule(
    "CITE001",
    "Broken identifier",
    MODULE,
    "error",
    "DOI or arXiv ID that does not exist or belongs to a different paper (online)",
    KINDS,
)
def broken_identifier(doc: Document, ctx: Context):
    return _rule_findings("CITE001", doc, ctx)


@rule(
    "CITE002", "Reference not found", MODULE, "warning", "No bibliographic database knows a paper with this title (online)", KINDS
)
def not_found(doc: Document, ctx: Context):
    return _rule_findings("CITE002", doc, ctx)


@rule("CITE003", "Wrong authors", MODULE, "warning", "The title exists, but with none of the cited authors (online)", KINDS)
def wrong_authors(doc: Document, ctx: Context):
    return _rule_findings("CITE003", doc, ctx)


@rule("CITE004", "Wrong year", MODULE, "info", "Title and authors match, the year is off by more than one (online)", KINDS)
def wrong_year(doc: Document, ctx: Context):
    return _rule_findings("CITE004", doc, ctx)


@rule("CITE005", "Citation check summary", MODULE, "info", "How many references were checked and verified (online)", KINDS)
def summary(doc: Document, ctx: Context):
    return _rule_findings("CITE005", doc, ctx)
