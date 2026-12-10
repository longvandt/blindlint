"""All online reference checks in one generator: look every reference up, then check the found ones for
retractions, then suggest related work from the citation graph.

Like `lookup()`, it only yields HTTP requests and receives responses, so the command line (urllib) and the browser
demo (JavaScript fetch) run exactly the same logic.
"""

from __future__ import annotations

from collections.abc import Callable, Generator
from dataclasses import dataclass, field

from . import related as rel
from . import retractions
from .refs import Reference, should_check, web_link
from .related import RelatedReport
from .retractions import Notice
from .sources import Request, Response, Settings
from .verify import (
    AUTHORS_PARTIAL,
    AUTHORS_SHORT,
    BAD_ID,
    DEAD_LINK,
    NOT_FOUND,
    PREPRINT_ONLY,
    SKIPPED,
    TITLE,
    VENUE,
    VERIFIED,
    WRONG_ID,
    YEAR,
    Result,
    lookup,
)


@dataclass
class Progress:
    step: str = "lookup"  # "lookup", "retractions", "related"
    i: int = 0
    n: int = 0
    label: str = ""


@dataclass
class CitationReport:
    results: list[Result] = field(default_factory=list)
    notices: list[tuple[Reference, Notice]] = field(default_factory=list)
    retractions_checked: int = 0  # references whose DOI was checked for notices
    retractions_unchecked: int = 0  # DOIs whose batch Crossref did not answer
    related: RelatedReport | None = None


def _found_ids(r: Result) -> tuple[str | None, str | None]:
    """(DOI, OpenAlex id) of the paper a reference turned out to be; (None, None) if it was not found."""
    if r.status in (VERIFIED, YEAR, AUTHORS_PARTIAL, AUTHORS_SHORT, TITLE, VENUE, PREPRINT_ONLY) and r.match:
        return rel.identifiers(r.ref, r.match.record.doi, r.match.record.url)
    if r.status not in (BAD_ID, WRONG_ID, SKIPPED) and (r.ref.doi or r.ref.arxiv):
        return rel.identifiers(r.ref, None, None)
    return None, None


def _lookups(todo: list[Reference], s: Settings, p: Progress, rep: CitationReport) -> Generator[Request, Response, None]:
    """Every reference looked up, one after another."""
    for i, ref in enumerate(todo, start=1):
        p.i, p.label = i, ref.label
        rep.results.append((yield from lookup(ref, s)))


def _after_lookups(refs: list[Reference], s: Settings, p: Progress, rep: CitationReport) -> Generator[Request, Response, None]:
    """What needs every lookup's answer: dead links, retraction notices, related work."""
    # A reference to a web page that no database knows: does the page exist? (not from a browser: CORS)
    if not s.browser:
        for k, r in enumerate(rep.results):
            if r.status not in (NOT_FOUND, SKIPPED):
                continue
            url = web_link(r.ref)
            if not url:
                continue
            p.step, p.label = "links", r.ref.label
            resp = yield Request("web", url, 1.0)
            if resp.status in (404, 410):
                rep.results[k] = Result(r.ref, DEAD_LINK, None, f"{url} answers {resp.status}", r.reached, r.failed)

    found = [(r.ref, *_found_ids(r)) for r in rep.results]
    found = [(ref, doi, oa) for ref, doi, oa in found if doi or oa]

    if s.retractions:
        p.step, p.label = "retractions", "checking for retractions"
        by_doi: dict[str, Reference] = {}
        for ref, doi, _ in found:
            if doi and not doi.startswith("10.48550/"):  # arXiv DOIs carry no retraction notices
                by_doi.setdefault(doi.lower(), ref)
        rep.retractions_checked = len(by_doi)
        for req in retractions.requests(list(by_doi), s):
            resp = yield req
            if resp.status != 200:
                rep.retractions_unchecked += req.url.count("doi%3A")
            else:
                for n in retractions.parse(resp):
                    if n.doi in by_doi:
                        rep.notices.append((by_doi[n.doi], n))

    if s.related and "openalex" in s.sources:
        p.step, p.label = "related", "looking for related work"
        keys = [(doi, oa) for _, doi, oa in found]
        rep.related = yield from rel.related_work(keys, refs, s, s.related_top)
        # OpenAlex also marks retracted works (from Retraction Watch); catch ones whose DOI Crossref does not hold
        flagged = {n.doi for _, n in rep.notices}
        for w in rep.related.retracted:
            if w.doi and w.doi in flagged:
                continue
            for ref, doi, oa in found:
                if (w.doi and doi and w.doi == doi.lower()) or oa == w.id:
                    rep.notices.append((ref, Notice(w.doi or w.id, "retraction", None, None, "OpenAlex", w.title)))
                    break


def _start(refs: list[Reference], p: Progress) -> tuple[CitationReport, list[Reference]]:
    rep = CitationReport()
    todo = [r for r in refs if should_check(r)]
    rep.results.extend(Result(r, SKIPPED) for r in refs if not should_check(r))
    p.n = len(todo)
    return rep, todo


def pipeline(
    refs: list[Reference], s: Settings, progress: Progress | None = None
) -> Generator[Request, Response, CitationReport]:
    """The whole check as one generator that asks for one request at a time."""
    p = progress or Progress()
    rep, todo = _start(refs, p)
    yield from _lookups(todo, s, p, rep)
    yield from _after_lookups(refs, s, p, rep)
    return rep


class Session:
    """The same checks with several references looked up at once.

    `take()` hands out every request that can be sent now, each with an id; `feed(id, response)` gives one answer
    back, in any order. Up to `lanes` references are looked up at the same time; the driver keeps each source's
    rate limit (one request at a time per source, `interval` seconds apart), so the speed-up comes from asking
    different databases at the same time. Results come out in the same order and are the same as `pipeline()`'s.
    """

    def __init__(self, refs: list[Reference], s: Settings, progress: Progress | None = None, lanes: int = 6):
        self.refs, self.s, self.lanes = refs, s, max(1, lanes)
        self.progress = p = progress or Progress()
        self.rep, todo = _start(refs, p)
        self._skipped = list(self.rep.results)
        self._queue = list(enumerate(todo))[::-1]
        self._found: dict[int, Result] = {}
        self._active: dict[int, tuple[Generator[Request, Response, object], int | None]] = {}
        self._ready: list[tuple[int, Request]] = []
        self._next_id = 0
        self._tail_started = False
        self.report: CitationReport | None = None
        self._fill()

    @property
    def done(self) -> bool:
        return self.report is not None

    def take(self) -> list[tuple[int, Request]]:
        out, self._ready = self._ready, []
        return out

    def feed(self, rid: int, resp: Response) -> None:
        gen, k = self._active.pop(rid)
        self._advance(gen, k, resp)
        self._fill()

    # -- internals
    def _advance(self, gen, k: int | None, resp: Response | None) -> None:
        try:
            req = gen.send(resp)
        except StopIteration as stop:
            if k is not None:
                self._found[k] = stop.value
                self.progress.i = len(self._found)
            return
        rid, self._next_id = self._next_id, self._next_id + 1
        self._active[rid] = (gen, k)
        self._ready.append((rid, req))

    def _fill(self) -> None:
        while self._queue and len(self._active) < self.lanes:
            k, ref = self._queue.pop()
            self.progress.step, self.progress.label = "lookup", ref.label
            self._advance(lookup(ref, self.s), k, None)
        if self._queue or self._active or self.done:
            return
        if not self._tail_started:
            self._tail_started = True
            self.rep.results = self._skipped + [self._found[k] for k in sorted(self._found)]
            self._advance(_after_lookups(self.refs, self.s, self.progress, self.rep), None, None)
            if self._active:
                return
        self.report = self.rep


def run_pipeline(
    refs: list[Reference],
    s: Settings,
    fetch: Callable[[Request], Response],
    on_progress: Callable[[Progress], None] | None = None,
    workers: int = 1,
) -> CitationReport:
    """Run every online check with `fetch`. With `workers` > 1, `fetch` is called from several threads at once and
    must be thread-safe and keep each source's rate limit itself (HttpClient does)."""
    p = Progress()
    last = None

    def tell() -> None:
        nonlocal last
        if on_progress and (p.step, p.i) != last:
            last = (p.step, p.i)
            on_progress(p)

    if workers <= 1:
        gen = pipeline(refs, s, p)
        resp = None
        try:
            while True:
                req = gen.send(resp)
                tell()
                resp = fetch(req)
        except StopIteration as stop:
            return stop.value

    from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

    sess = Session(refs, s, p, lanes=workers)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        running = {}
        while True:
            for rid, req in sess.take():
                running[pool.submit(fetch, req)] = rid
            tell()
            if sess.done:
                return sess.report  # type: ignore[return-value]
            finished, _ = wait(running, return_when=FIRST_COMPLETED)
            for f in finished:
                rid = running.pop(f)
                try:
                    resp = f.result()
                except Exception as e:  # a fetch that raises counts as unreachable, like a network error
                    resp = Response(0, "", str(e))
                sess.feed(rid, resp)
