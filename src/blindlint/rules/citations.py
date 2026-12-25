"""CITE rules: references that do not exist or exist with other authors (CITE001-005), retracted references
(CITE006-007), related work that may be missing (CITE008), and self-citation (CITE009).

CITE001-008 and CITE010-014 are the only rules that use the network. They do nothing unless the run is online (`--online`,
`online = true` in blindlint.toml, or the checkbox in the web UI). CITE009 runs offline.
"""

from __future__ import annotations

import re

from ..citations.pipeline import CitationReport
from ..citations.refs import Reference, references_for
from ..citations.selfcite import MIN_SELF, NORM_MEDIAN, NORM_P90, NORM_P95, NORM_SAMPLE, names_from_identity, self_citations
from ..citations.verify import (
    AUTHORS,
    AUTHORS_PARTIAL,
    AUTHORS_SHORT,
    BAD_ID,
    DEAD_LINK,
    FUTURE,
    NOT_FOUND,
    PREPRINT_ONLY,
    SIMILAR,
    SKIPPED,
    TITLE,
    UNCHECKED,
    VENUE,
    VERIFIED,
    WRONG_ID,
    YEAR,
    Result,
)
from ..model import Document, Finding, Location, Severity
from ..registry import Context, rule

MODULE = "citations"
KINDS = ("pdf", "tex", "bib", "refs")


def _ignored(ref: Reference, patterns: list[str]) -> bool:
    hay = " ".join(x for x in (ref.label, ref.title or "", ref.raw) if x).lower()
    return any(p.strip().lower() and (p.strip().lower() == ref.label.lower() or p.strip().lower() in hay) for p in patterns)


def citation_report(doc: Document, ctx: Context) -> CitationReport:
    """Run the online checks once per document and remember the answer for the other CITE rules."""
    if not ctx.online:
        return CitationReport()
    cached = doc.__dict__.get("_pf_citation_report")
    if cached is not None:
        return cached
    from ..citations.http import HttpClient, default_cache_dir
    from ..citations.pipeline import run_pipeline
    from ..citations.sources import Settings

    settings = ctx.citations or Settings()
    fetch, workers = ctx.fetch, 1
    if fetch is None:  # HttpClient keeps each source's rate limit across threads: look several references up at once
        fetch = HttpClient(contact=settings.contact, cache_dir=None if ctx.no_cache else default_cache_dir()).get
        workers = 6
    all_refs = references_for(doc)
    refs = [r for r in all_refs if not _ignored(r, ctx.ignore_refs)]
    report = run_pipeline(refs, settings, fetch, ctx.progress, workers)
    report.no_references = references_missing(doc, all_refs)
    doc.__dict__["_pf_citation_report"] = report
    return report


def references_missing(doc: Document, refs: list[Reference]) -> bool:
    """No reference was read from a document that should have some: any PDF, or LaTeX that cites something."""
    if refs:
        return False
    return doc.kind == "pdf" or (doc.kind == "tex" and any(re.search(r"\\(?:no)?cite", s) for s in doc.tex_files.values()))


def citation_results(doc: Document, ctx: Context) -> list[Result]:
    return citation_report(doc, ctx).results


def _snippet(ref: Reference) -> str:
    s = ref.raw if ref.kind in ("pdf", "bibitem") else ref.describe()
    return s if len(s) <= 220 else s[:219] + "…"


def _found(m) -> str:
    rec = m.record
    who = rec.authors[0].split()[-1] + (" et al." if len(rec.authors) > 1 else "") if rec.authors else ""
    bits = ", ".join(b for b in (who, str(rec.year) if rec.year else "", rec.source) if b)
    return f"“{' '.join(rec.title.split())}” ({bits})"


HINT_ID = "Copy the DOI or arXiv ID from the publisher's page or arxiv.org. An identifier that leads nowhere, or to another paper, is a typo or an invented reference."
HINT_MISSING = (
    "Look this one up by hand. Invented references look real: a plausible title, real authors, a real venue. "
    "Books, reports, web pages and very new preprints are sometimes not indexed; if it is genuine, add its key or "
    "title to ignore_refs in blindlint.toml."
)
HINT_SIMILAR = (
    "If that is the paper, copy its title and details{link}. If not, look this one up by hand: an invented reference "
    "can carry the names of real authors."
)
HINT_AUTHORS = "Check the author list against the paper itself. A real title with the wrong authors is a common sign of a reference written from memory or by a language model."


def findings_from_results(results: list[Result], file: str) -> list[Finding]:
    out: list[Finding] = []
    for r in results:
        start = len(out)
        _add_findings(r, out)
        if r.weak:  # thin evidence: keep the finding, as a note
            for i in range(start, len(out)):
                if out[i].rule_id in ("CITE002", "CITE003", "CITE004", "CITE010", "CITE011", "CITE012"):
                    out[i].severity = Severity.INFO
    _add_summary(results, file, out)
    return out


def _add_findings(r: Result, out: list[Finding]) -> None:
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
    elif r.status == SIMILAR and r.match:
        msg = f"No paper has this exact title. You may mean {_found(r.match)}, by the same authors"
        link = f" from https://doi.org/{r.match.record.doi}" if r.match.record.doi else ""
        sev = Severity.INFO if ref.weak else Severity.WARNING
        out.append(Finding("CITE002", sev, msg, ref.location, _snippet(ref), HINT_SIMILAR.format(link=link)))
    elif r.status == AUTHORS and r.match:
        names = ", ".join(r.match.record.authors[:4]) + (" …" if len(r.match.record.authors) > 4 else "")
        msg = f"{_found(r.match)} exists, but none of its authors ({names}) are in this reference"
        out.append(Finding("CITE003", Severity.WARNING, msg, ref.location, _snippet(ref), HINT_AUTHORS))
    elif r.status == AUTHORS_PARTIAL and r.match:
        names = ", ".join(r.match.record.authors[:6]) + (" …" if len(r.match.record.authors) > 6 else "")
        who = r.detail.replace("; ", ", ")
        verb = "are" if "; " in r.detail else "is"
        msg = f"{_found(r.match)} exists, but {who} {verb} not among its authors ({names})"
        out.append(Finding("CITE003", Severity.WARNING, msg, ref.location, _snippet(ref), HINT_AUTHORS))
    elif r.status == AUTHORS_SHORT and r.match:
        shown, total = r.detail.split(" of ")
        msg = f"Lists {shown} of the {total} authors of {_found(r.match)}, without “et al.”"
        hint = "List every author, or end the list with “and others” in BibTeX so it prints “et al.”."
        out.append(Finding("CITE010", Severity.WARNING, msg, ref.location, _snippet(ref), hint))
    elif r.status == TITLE and r.match:
        msg = f"No paper has this exact title; the closest, by the same authors, is {_found(r.match)}"
        hint = "Copy the title from the paper itself. A title that is almost right is a common sign of a reference written from memory."
        out.append(Finding("CITE011", Severity.WARNING, msg, ref.location, _snippet(ref), hint))
    elif r.status == VENUE and r.match:
        msg = f"Cited as {ref.venue}, but the paper was published in {r.detail}: {_found(r.match)}"
        hint = "Cite the venue where the paper appeared. If it appeared in several, cite the version you read."
        out.append(Finding("CITE012", Severity.WARNING, msg, ref.location, _snippet(ref), hint))
    elif r.status == PREPRINT_ONLY and r.match:
        msg = f"Cited as published in {ref.venue}, but only a preprint was found: {_found(r.match)}"
        hint = "If it was accepted, check the venue and year; otherwise cite it as a preprint (arXiv)."
        out.append(Finding("CITE012", Severity.WARNING, msg, ref.location, _snippet(ref), hint))
    elif r.status == DEAD_LINK:
        msg = f"No database knows this reference, and its link is dead: {r.detail}"
        hint = "Check the link. A page that never existed is a sign of an invented reference; a page that moved can be cited from the Internet Archive."
        out.append(Finding("CITE013", Severity.WARNING, msg, ref.location, _snippet(ref), hint))
    elif r.status == FUTURE:
        msg = f"The year {ref.year} is after next year"
        hint = "A typo, or a reference that was invented. Check the year on the paper itself."
        out.append(Finding("CITE004", Severity.ERROR, msg, ref.location, _snippet(ref), hint))
    elif r.status == YEAR and r.match:
        msg = f"Year {ref.year} differs from every version found ({r.detail or r.match.record.year}): {_found(r.match)}"
        out.append(
            Finding("CITE004", Severity.WARNING, msg, ref.location, _snippet(ref), "Use the year of the version you cite.")
        )


def _add_summary(results: list[Result], file: str, out: list[Finding]) -> None:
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


HINT_RETRACTED = (
    "Check the notice. Cite a retracted paper only to discuss the retraction, and say so in the text; otherwise "
    "remove it or cite the work that replaced it."
)
HINT_CONCERN = "The publisher has flagged this paper. Read the notice and decide whether your claim still rests on it."
HINT_NO_REFERENCES = (
    "This is not a clean result. The heading or the text of the reference list may be unreadable in this PDF, or the "
    ".bib file may be missing. Check the .bib file or the LaTeX project instead. If the document has no references, "
    "ignore this."
)
HINT_RELATED = (
    "A suggestion, not an error: reviewers in this area are likely to know this paper. Cite it if it is relevant, "
    "or ignore this note."
)


def findings_from_report(rep: CitationReport, file: str) -> list[Finding]:
    out = findings_from_results(rep.results, file)
    if rep.no_references:
        msg = "No references could be read from this file, so none were checked"
        out.append(Finding("CITE014", Severity.WARNING, msg, Location(file, where="references"), None, HINT_NO_REFERENCES))
    if rep.retractions_unchecked:
        msg = f"{rep.retractions_unchecked} references could not be checked for retractions: Crossref did not answer"
        hint = "Run the check again later; Crossref limits how fast anonymous clients may ask."
        out.append(Finding("CITE006", Severity.WARNING, msg, Location(file, where="references"), None, hint))
    for ref, n in rep.notices:
        when = f" in {n.year}" if n.year else ""
        by = " (Retraction Watch)" if n.source == "retraction-watch" else f" ({n.source})" if n.source == "OpenAlex" else ""
        link = f"; notice: https://doi.org/{n.notice_doi}" if n.notice_doi else ""
        if n.retracted:
            msg = f"This reference was retracted: {n.label} was issued{when}{by}{link}"
            out.append(Finding("CITE006", Severity.ERROR, msg, ref.location, _snippet(ref), HINT_RETRACTED))
        else:
            msg = f"This reference has {n.label}{when}{by}{link}"
            out.append(Finding("CITE007", Severity.WARNING, msg, ref.location, _snippet(ref), HINT_CONCERN))
    if rep.related:
        for sug in rep.related.suggestions:
            w = sug.work
            msg = f"Related work you may have missed: {w.short()}, {sug.reason()}"
            out.append(Finding("CITE008", Severity.INFO, msg, Location(file, where="references"), w.url, HINT_RELATED))
    return out


def _rule_findings(rule_id: str, doc: Document, ctx: Context):
    return [f for f in findings_from_report(citation_report(doc, ctx), doc.name) if f.rule_id == rule_id]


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


@rule(
    "CITE003",
    "Wrong authors",
    MODULE,
    "warning",
    "The title exists, but some or all of the cited authors are not on it (online)",
    KINDS,
)
def wrong_authors(doc: Document, ctx: Context):
    return _rule_findings("CITE003", doc, ctx)


@rule(
    "CITE004",
    "Wrong year",
    MODULE,
    "warning",
    "Title and authors match, but the year is off by more than one from every version, or is in the future (online)",
    KINDS,
)
def wrong_year(doc: Document, ctx: Context):
    return _rule_findings("CITE004", doc, ctx)


@rule(
    "CITE010",
    "Incomplete author list",
    MODULE,
    "warning",
    'A BibTeX entry lists half of the paper\'s authors or fewer, without "and others" (online)',
    KINDS,
)
def short_authors(doc: Document, ctx: Context):
    return _rule_findings("CITE010", doc, ctx)


@rule(
    "CITE011",
    "Title worded differently",
    MODULE,
    "warning",
    "A BibTeX title that no version of the paper has, while the authors match (online)",
    KINDS,
)
def title_differs(doc: Document, ctx: Context):
    return _rule_findings("CITE011", doc, ctx)


@rule(
    "CITE012",
    "Wrong venue",
    MODULE,
    "warning",
    "A BibTeX entry names a venue the paper did not appear at, or a venue for a paper only found as a preprint (online)",
    KINDS,
)
def wrong_venue(doc: Document, ctx: Context):
    return _rule_findings("CITE012", doc, ctx)


@rule(
    "CITE013",
    "Dead link",
    MODULE,
    "warning",
    "A web page, repository or dataset no database knows, whose link answers 404 or 410 (online, not in the browser)",
    KINDS,
)
def dead_link(doc: Document, ctx: Context):
    return _rule_findings("CITE013", doc, ctx)


@rule(
    "CITE014",
    "No references read",
    MODULE,
    "warning",
    "No reference could be read from the PDF or LaTeX project, so none were checked (online)",
    KINDS,
)
def no_references(doc: Document, ctx: Context):
    return _rule_findings("CITE014", doc, ctx)


@rule("CITE005", "Citation check summary", MODULE, "info", "How many references were checked and verified (online)", KINDS)
def summary(doc: Document, ctx: Context):
    return _rule_findings("CITE005", doc, ctx)


@rule(
    "CITE006",
    "Retracted reference",
    MODULE,
    "error",
    "A cited paper was retracted, withdrawn or removed (Crossref and Retraction Watch; online)",
    KINDS,
)
def retracted(doc: Document, ctx: Context):
    return _rule_findings("CITE006", doc, ctx)


@rule("CITE007", "Expression of concern", MODULE, "warning", "A cited paper carries an expression of concern (online)", KINDS)
def concern(doc: Document, ctx: Context):
    return _rule_findings("CITE007", doc, ctx)


@rule(
    "CITE008",
    "Possibly missing related work",
    MODULE,
    "info",
    "Papers that many of your references cite, or that cite many of them, but that you do not cite (OpenAlex; online)",
    KINDS,
)
def missing_related(doc: Document, ctx: Context):
    return _rule_findings("CITE008", doc, ctx)


HINT_SELF = (
    "Reviewers and editors notice heavy self-citation. Keep the self-citations the paper builds on and drop the rest. "
    "In a double-blind submission, many citations to the same authors can also give away who wrote the paper."
)


@rule(
    "CITE009",
    "Self-citation",
    "self-citation",  # its own module: it runs offline, while the rest of "citations" needs --online
    "warning",
    "Share of references that list one of your own authors (names from identity), compared with published papers",
    KINDS,
)
def self_citation(doc: Document, ctx: Context):
    names = names_from_identity(ctx.identity)
    if not names:
        return []
    refs = [r for r in references_for(doc) if not _ignored(r, ctx.ignore_refs)]
    sc = self_citations(refs, names)
    if sc.total < 5:
        return []
    k, ratio = len(sc.self_refs), sc.ratio
    who = ", ".join(str(n) for n in sc.names)
    base = (
        f"{k} of {sc.total} references ({ratio:.0%}) list {who}. In {NORM_SAMPLE} the median is "
        f"{NORM_MEDIAN:.0%} and 1 paper in 10 is above {NORM_P90:.0%}"
    )
    listing = "; ".join(r.label for r, _ in sc.self_refs[:12]) + (" …" if k > 12 else "")
    loc = Location(doc.name, where="references")
    if k >= MIN_SELF and ratio > NORM_P95:
        return [Finding("CITE009", Severity.WARNING, base + f", 1 in 20 above {NORM_P95:.0%}", loc, listing, HINT_SELF)]
    if k >= MIN_SELF and ratio > NORM_P90:
        return [Finding("CITE009", Severity.INFO, base, loc, listing, HINT_SELF)]
    return [Finding("CITE009", Severity.INFO, base, loc, listing or None)]
