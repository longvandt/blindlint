"""Look each reference up and decide: verified, not found, mismatched, or a DOI/arXiv ID that does not exist.

`lookup()` is a generator: it yields the HTTP requests it needs and receives the responses. `check_references()`
drives it with urllib for the command line; the browser demo drives the same generator from JavaScript.
"""

from __future__ import annotations

import datetime
from collections.abc import Callable, Generator
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from .match import TITLE_CLOSE, Match, authors_not_on, compare, given_names_differ, name_tokens, norm, same_title, title_printed
from .refs import Reference, placeholder
from .sources import Arxiv, Crossref, DoiRegistry, Request, Response, SemanticScholar, Settings, build_sources
from .venue_names import MONTH, PREPRINT, venue_key, venue_words

VERIFIED = "verified"
NOT_FOUND = "not_found"  # no database has a paper with this title
SIMILAR = "similar"  # no paper has this title, but one by the same authors, in the same year, has a similar one
BAD_ID = "bad_id"  # the DOI or arXiv ID does not exist
WRONG_ID = "wrong_id"  # the DOI or arXiv ID exists but belongs to a different paper
AUTHORS = "authors"  # the title exists, but with none of these authors
AUTHORS_PARTIAL = "authors_partial"  # the title exists with some of these authors; the others are not on it
AUTHORS_SHORT = "authors_short"  # a BibTeX entry leaves authors out, without "and others"
FUTURE = "future"  # the year is after next year
TITLE = "title"  # a paper with these authors and nearly this title exists, but the title is worded differently
VENUE = "venue"  # the paper exists, but was published at another venue than the one cited
DEAD_LINK = "dead_link"  # a web page no database knows, whose link answers 404 or 410
PREPRINT_ONLY = "preprint_only"  # cited as published at a venue, but only a preprint was found
YEAR = "year"  # title and authors match, the year is off by more than one
UNCHECKED = "unchecked"  # every source failed (offline, rate limited)
SKIPPED = "skipped"  # web pages, software, entries without a title


@dataclass
class Result:
    ref: Reference
    status: str
    match: Match | None = None
    detail: str = ""
    reached: list[str] = field(default_factory=list)  # sources that answered
    failed: list[str] = field(default_factory=list)  # sources that could not be reached
    weak: bool = False  # the evidence is thin (old work, book, or only Semantic Scholar/OpenAlex metadata): a note


Lookup = Generator[Request, Response, Result]


def lookup(ref: Reference, settings: Settings) -> Lookup:
    sources = build_sources(settings)
    reached: list[str] = []
    failed: list[str] = []
    matches: list[Match] = []

    def note(src: str, resp: Response) -> bool:
        ok = resp.status in (200, 404)
        if ok and src not in reached:
            reached.append(src)
        if not ok and src not in failed:
            failed.append(src)
        return ok

    # Works before 1960, books, theses and reports are often missing from the databases or listed under a later
    # edition, so what is found about them is reported as a note.
    old_or_book = ref.weak or bool(ref.year and ref.year < 1960)

    def result(status: str, match: Match | None = None, detail: str = "", weak: bool = False) -> Result:
        failed_only = [f for f in failed if f not in reached]
        weak = weak or (old_or_book and status != VERIFIED)
        # workshop papers are often only on OpenReview or a workshop page, which no database indexes
        weak = weak or (status in (NOT_FOUND, SIMILAR) and venue_key(ref.venue) == "workshop")
        return Result(ref, status, match, detail, reached, failed_only, weak)

    structured = ref.kind not in ("pdf", "bibitem")  # title and venue fields, not guessed from formatted text
    cited_venue = venue_key(ref.venue) if structured else None
    if cited_venue in (PREPRINT, "workshop"):
        cited_venue = None

    def clean(m: Match) -> bool:
        """Title, authors, year and venue agree, and every author of the reference is on this record: no need to ask
        another database."""
        if not m.good:
            return False
        if m.record.authors and authors_not_on(ref, name_tokens(m.record.authors)):
            return False
        if not structured and not title_printed(ref, m.record) and given_names_differ(ref, m.record.authors):
            return False
        if structured and not same_title(ref, m.record):
            return False
        if structured and short_list(len(m.record.authors)):
            return False
        if cited_venue:
            return venue_key(m.record.venue) == cited_venue
        if structured and ref.venue and venue_key(ref.venue) != PREPRINT:  # a venue name not in the table
            return bool(venue_words(ref.venue) & venue_words(m.record.venue))
        return True

    def listed_by_now(key: str | None) -> bool:
        """Has the cited venue met long enough ago for dblp to list its papers (about three months after)?"""
        if not ref.year:
            return False
        today = datetime.date.today()
        month = MONTH.get(key or "", 12)
        return (ref.year * 12 + month + 3) <= (today.year * 12 + today.month)

    def check_venue(versions: list[Match], best: Match) -> Result | None:
        """Was the paper published where the BibTeX entry says? Only judged when the cited venue is recognised, or
        when it shares no word with any venue the paper appeared at."""
        if not structured or not ref.venue:
            return None
        cited = venue_key(ref.venue)
        if cited == PREPRINT:
            return None
        venues = [m.record.venue for m in versions if m.record.venue]
        keys = {venue_key(v) for v in venues} - {None}
        published = keys - {PREPRINT}
        if cited and cited != "workshop":
            if published and cited not in published and "workshop" not in published:
                shown = sorted({v for v in venues if venue_key(v) in published})
                return result(VENUE, best, "; ".join(shown))
        elif published and venues:  # a venue name this module does not know: compare words
            words = venue_words(ref.venue)
            known = set().union(*(venue_words(v) for v in venues))
            if words and not (words & known) and all(venue_key(v) in published | {PREPRINT} for v in venues):
                shown = sorted({v for v in venues if venue_key(v) in published})
                return result(VENUE, best, "; ".join(shown))
        # Only a preprint was found: say so when dblp, which lists computer-science venues, answered, and the cited
        # venue met long enough ago to be listed.
        if keys == {PREPRINT} and cited and cited != "workshop" and "DBLP" in reached and listed_by_now(cited):
            return result(PREPRINT_ONLY, best, ref.venue)
        return None

    def short_list(on_paper: int) -> bool:
        """A BibTeX entry with fewer authors than the paper has, and no "and others" (every version is counted, and
        the one with the fewest authors decides)."""
        listed = len(ref.author_names)
        return structured and not ref.et_al and 1 <= listed < on_paper <= 50

    def short_crossref_title(m: Match) -> bool:
        """Crossref holds a shortened or misspelt title for some works: "BLEU" for "Bleu: a method for automatic
        evaluation of machine translation", "MakeltTalk" for "MakeItTalk: Speaker-aware talking-head animation". The
        DOI is still right when the record's title is the first word or two of the cited one and every cited author
        (at least two) is on the record, in the same year."""
        words = norm(m.record.title).split()
        cited = norm(ref.title or "").split()
        if not words or len(words) > 3 or len(cited) <= len(words) or len(ref.author_names) < 2:
            return False
        head = " ".join(cited[: len(words)])
        if SequenceMatcher(None, " ".join(words), head).ratio() < 0.8:
            return False
        return m.year_ok is True and not authors_not_on(ref, name_tokens(m.record.authors))

    def same_people(m: Match) -> bool:
        """Every cited author is on the record, and the year agrees."""
        if not ref.author_names or not m.record.authors or m.authors_ok is False or m.year_ok is not True:
            return False
        return not authors_not_on(ref, name_tokens(m.record.authors)) and not given_names_differ(ref, m.record.authors)

    filler = placeholder(ref)
    if filler:
        return result(BAD_ID, None, f"“{filler}” is a placeholder, not an identifier or link")
    this_year = datetime.date.today().year
    if ref.year and ref.year > this_year + 1:
        return result(FUTURE, None, f"the year {ref.year} has not happened yet")

    # 1. A DOI is checked first: doi.org says whether it exists at all (any agency), then Crossref says what it is.
    if ref.doi:
        reg = DoiRegistry()
        r0 = yield reg.exists(ref.doi)
        # 404: no such DOI; 400 with responseCode 301: no agency holds the prefix ("That prefix doesn't live here")
        unknown_prefix = r0.status == 400 and '"responseCode":301' in r0.body.replace(" ", "")
        note(reg.name, Response(404, r0.body) if unknown_prefix else r0)
        if r0.status == 404 or unknown_prefix:
            return result(BAD_ID, None, f"DOI {ref.doi} is not registered anywhere")
        cr = sources.get("crossref") or Crossref(settings)
        resp = yield cr.by_doi(ref.doi)
        note(cr.name, resp)
        if resp.status == 200:
            for rec in cr.parse(resp):
                m = compare(ref, rec)
                if clean(m):
                    return result(VERIFIED, m)
                if short_crossref_title(m):
                    return result(VERIFIED, m, f"Crossref lists the title as “{rec.title}”")
                if m.title < TITLE_CLOSE and (ref.title or len(ref.raw) > 40):
                    return result(WRONG_ID, m, f"DOI {ref.doi} is registered for a different work")
                matches.append(m)

    # 2. An arXiv ID must exist and point to this paper.
    if ref.arxiv:
        if "arxiv" in sources:
            src = sources["arxiv"]
            resp = yield src.by_id(ref.arxiv + (ref.arxiv_version or ""))
            note(src.name, resp)
            if resp.status == 200:
                recs = src.parse(resp)
                if not recs:  # confirm with the DOI that arXiv registers for every paper before calling it fake
                    reg = DoiRegistry()
                    r2 = yield reg.exists(f"10.48550/arXiv.{ref.arxiv}")
                    note(reg.name, r2)
                    if r2.status == 404:
                        return result(BAD_ID, None, f"arXiv:{ref.arxiv} does not exist")
                for rec in recs[:1]:
                    m = compare(ref, rec)
                    if clean(m):
                        return result(VERIFIED, m)
                    if m.title < TITLE_CLOSE and not ref.arxiv_version:
                        # papers are retitled between versions: the cited title may be the first version's
                        r1 = yield src.by_id(ref.arxiv + "v1")
                        note(src.name, r1)
                        for rec1 in (src.parse(r1) if r1.status == 200 else [])[:1]:
                            m1 = compare(ref, rec1)
                            if m1.title_ok:
                                m = m1
                                if clean(m):
                                    return result(VERIFIED, m)
                    if m.title < TITLE_CLOSE and (ref.title or len(ref.raw) > 40):
                        return result(WRONG_ID, m, f"arXiv:{ref.arxiv} is a different paper")
                    matches.append(m)
        else:  # browser: ask Semantic Scholar for metadata, and doi.org whether the arXiv DOI exists
            s2 = sources.get("semanticscholar") or SemanticScholar(settings)
            resp = yield s2.by_arxiv(ref.arxiv)
            note(s2.name, resp)
            recs = s2.parse(resp) if resp.status == 200 else []
            if recs:
                m = compare(ref, recs[0])
                if clean(m):
                    return result(VERIFIED, m)
                if short_crossref_title(m):
                    return result(VERIFIED, m, f"Crossref lists the title as “{rec.title}”")
                if m.title < TITLE_CLOSE and (ref.title or len(ref.raw) > 40):
                    return result(WRONG_ID, m, f"arXiv:{ref.arxiv} is a different paper")
                matches.append(m)
            elif resp.status == 404 and "." in ref.arxiv:
                reg = DoiRegistry()
                r2 = yield reg.exists(f"10.48550/arXiv.{ref.arxiv}")
                note(reg.name, r2)
                if r2.status == 404:
                    return result(BAD_ID, None, f"arXiv:{ref.arxiv} does not exist")

    # 3. Search by title (or the whole citation) until one source has a record that agrees.
    for src in sources.values():
        req = src.search(ref)
        if req is None:
            continue
        resp = yield req
        if not note(src.name, resp) or resp.status != 200:
            continue
        for rec in src.parse(resp):
            m = compare(ref, rec)
            if clean(m):
                return result(VERIFIED, m)
            matches.append(m)

    titled = [m for m in matches if m.title_ok]
    if titled:
        with_authors = [m for m in titled if m.authors_ok is not False]
        if not with_authors:
            best = max(titled, key=lambda m: m.title)
            thin = not any(m.record.source in ("Crossref", "DBLP", "arXiv", "NIST") for m in titled)
            return result(AUTHORS, best, "a paper with this title exists, but with none of these authors", weak=thin)
        best = max(with_authors, key=lambda m: m.title)
        # Every version found (preprint, proceedings, journal; several databases) counts: an author missing from
        # one database's record but listed by another is not reported.
        tokens = name_tokens([a for m in with_authors for a in m.record.authors])
        missing = authors_not_on(ref, tokens) if tokens else []
        if not structured and not any(title_printed(ref, m.record) for m in with_authors):
            # the title is not quite right either: a shared family name alone does not make this the same author
            missing += given_names_differ(ref, [a for m in with_authors for a in m.record.authors])
        if missing:
            # Semantic Scholar and OpenAlex sometimes drop authors (a technical report with two of its four): a
            # missing author is a warning only when Crossref, dblp or arXiv, which copy the publisher's list, agree.
            thin = not any(m.record.source in ("Crossref", "DBLP", "arXiv", "NIST") for m in with_authors)
            return result(AUTHORS_PARTIAL, best, "; ".join(missing), weak=thin)
        counts = [len(m.record.authors) for m in with_authors if m.record.authors]
        if counts and short_list(min(counts)):
            return result(AUTHORS_SHORT, best, f"{len(ref.author_names)} of {min(counts)}")
        if structured and not any(same_title(ref, m.record) for m in with_authors):
            return result(TITLE, best, best.record.title)
        if all(m.year_ok is False for m in with_authors):
            years = sorted({m.record.year for m in with_authors if m.record.year})
            return result(YEAR, best, ", ".join(str(y) for y in years))
        venue_issue = check_venue(with_authors, best)
        if venue_issue:
            return venue_issue
        return result(VERIFIED, best)
    if not reached:
        return result(UNCHECKED, None, "no database could be reached")
    # "LIAR: A Benchmark Dataset for ..." for "“Liar, Liar Pants on Fire”: A New Benchmark Dataset for ...": still
    # reported, because an invented reference can borrow real authors, but with the paper that was probably meant.
    similar = [m for m in matches if m.title >= TITLE_CLOSE and same_people(m)]
    if similar:
        return result(SIMILAR, max(similar, key=lambda m: m.title))
    return result(NOT_FOUND, max(matches, key=lambda m: m.title) if matches else None)


def run_lookup(gen: Lookup, fetch: Callable[[Request], Response]) -> Result:
    resp = None
    try:
        while True:
            req = gen.send(resp)
            resp = fetch(req)
    except StopIteration as stop:
        return stop.value


def check_references(
    refs: list[Reference],
    settings: Settings,
    fetch: Callable[[Request], Response],
    progress: Callable[[int, int, Reference], None] | None = None,
) -> list[Result]:
    from .refs import should_check

    out = []
    todo = [r for r in refs if should_check(r)]
    out.extend(Result(r, SKIPPED) for r in refs if not should_check(r))
    for i, ref in enumerate(todo, start=1):
        if progress:
            progress(i, len(todo), ref)
        out.append(run_lookup(lookup(ref, settings), fetch))
    return out


__all__ = ["Arxiv", "Result", "check_references", "lookup", "run_lookup"]
