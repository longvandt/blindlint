"""Several references looked up at once: same answers as one at a time, and each source's rate limit kept."""

from __future__ import annotations

import json
import random
import threading
import time

from test_citations import BIB, FakeRaw, FakeWeb, bib_refs
from test_citations_more import FakeGraph, refs

from blindlint import api
from blindlint.citations.http import HttpClient
from blindlint.citations.pipeline import Session, pipeline, run_pipeline
from blindlint.citations.sources import Request, Settings, build_sources


def summary(rep):
    return (
        [(r.ref.label, r.status, r.detail) for r in rep.results],
        sorted((ref.label, n.kind) for ref, n in rep.notices),
        repr(rep.related),
    )


def drive_shuffled(sess: Session, web, seed: int, pending=None):
    """Answer the outstanding requests in a random order, like a browser whose requests finish out of order."""
    rnd = random.Random(seed)
    pending = list(pending or [])
    while True:
        pending += sess.take()
        if sess.done:
            return sess.report
        assert pending, "a session with work left must have a request out"
        rid, req = pending.pop(rnd.randrange(len(pending)))
        sess.feed(rid, web(req))


def test_session_matches_one_at_a_time_whatever_the_answer_order():
    s = Settings(sources=("crossref", "openalex"))
    gen, resp = pipeline(refs(), s), None
    web = FakeGraph()
    try:
        while True:
            resp = web(gen.send(resp))
    except StopIteration as stop:
        expected = summary(stop.value)
    for seed in range(5):
        got = summary(drive_shuffled(Session(refs(), s, lanes=4), FakeGraph(), seed))
        assert got == expected


def test_session_keeps_reference_order_and_has_several_requests_out():
    all_refs = list(bib_refs().values())
    sess = Session(all_refs, Settings(), lanes=3)
    first = sess.take()
    assert 1 < len(first) <= 3
    rep = drive_shuffled(sess, FakeWeb(), 1, first)
    seq = run_pipeline(all_refs, Settings(), FakeWeb())
    assert summary(rep) == summary(seq)


def test_threads_give_the_same_report():
    class SlowWeb(FakeWeb):
        def __call__(self, req):
            time.sleep(random.random() / 200)
            return super().__call__(req)

    all_refs = list(bib_refs().values())
    one = run_pipeline(all_refs, Settings(), FakeWeb())
    many = run_pipeline(all_refs, Settings(), SlowWeb(), workers=4)
    assert summary(one) == summary(many)


def test_http_client_one_request_at_a_time_per_source():
    lock = threading.Lock()
    live: dict[str, int] = {}
    peak: dict[str, int] = {}

    def raw(url, headers, timeout):
        host = url.split("/")[2]
        with lock:
            live[host] = live.get(host, 0) + 1
            peak[host] = max(peak.get(host, 0), live[host])
        time.sleep(0.02)
        with lock:
            live[host] -= 1
        return 200, {}, "{}"

    http = HttpClient(cache_dir=None, fetch=raw)
    reqs = [Request(src, f"https://{host}/{i}", 0) for i in range(4) for src, host in (("A", "a.org"), ("B", "b.org"))]
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(8) as pool:
        assert all(r.status == 200 for r in pool.map(http.get, reqs))
    assert peak == {"a.org": 1, "b.org": 1} and http.requests_sent == 8


def test_keyless_semantic_scholar_is_not_retried():
    s2 = build_sources(Settings(sources=("semanticscholar",)))["semanticscholar"]
    ref = bib_refs()["vaswani2017"]
    assert s2.search(ref).retry is False
    assert build_sources(Settings(sources=("semanticscholar",), s2_api_key="k"))["semanticscholar"].search(ref).retry
    raw = FakeRaw([(429, {}, ""), (200, {}, "{}")])
    http = HttpClient(cache_dir=None, fetch=raw, sleep=lambda s: None)
    assert http.get(s2.search(ref)).status == 429 and len(raw.calls) == 1


def test_crossref_polite_pool_stays_under_three_per_second():
    cr = build_sources(Settings(contact="me@example.org"))["crossref"]
    assert cr.interval >= 1 / 3
    assert build_sources(Settings())["crossref"].interval == 1.0


def test_browser_session_take_and_answer(tmp_path):
    path = tmp_path / "upload"
    path.write_text(BIB)
    sess = api.citation_session(str(path), "refs.bib")
    web, pending, most = FakeWeb(), [], 0
    while True:
        step = json.loads(sess.take())
        if step.get("done"):
            break
        pending += step["requests"]
        most = max(most, len(pending))
        q = pending.pop()  # newest first: answers come back out of order
        assert {"id", "url", "source", "interval", "headers", "retry"} <= set(q)
        resp = web(Request(q["source"], q["url"], q["interval"]))
        sess.answer(q["id"], resp.status, resp.body)
    assert most > 1
    rules = sorted(f["rule"] for f in step["findings"])
    assert "CITE002" in rules and "CITE003" in rules and "CITE005" in rules


def test_web_page_fetch_has_a_timeout_and_a_cache():
    from blindlint.ui import render_page

    page = render_page("pyodide", "x/")
    assert "AbortController" in page and "caches.open" in page and "sess.take()" in page
