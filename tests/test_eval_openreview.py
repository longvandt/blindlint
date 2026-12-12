"""Offline tests for eval/openreview_scan.py (the script itself needs OpenReview, which CI cannot reach)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location("openreview_scan", Path(__file__).parents[1] / "eval" / "openreview_scan.py")
scan = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(scan)


def edit(eid, t, pdf=True):
    return {"id": eid, "tcdate": t, "note": {"content": {"pdf": {"value": "/pdf/x.pdf"}} if pdf else {"title": {}}}}


def test_sample_is_reproducible_and_bounded():
    ids = [f"p{i}" for i in range(50)]
    a = scan.sample_ids(ids, 10, "0:rejected")
    assert a == scan.sample_ids(ids, 10, "0:rejected")
    assert a != scan.sample_ids(ids, 10, "0:accepted")
    assert len(a) == 10 and len(set(a)) == 10
    assert scan.sample_ids(ids[:3], 10, "s") == sorted(ids[:3])


def test_pick_version_takes_last_pdf_before_deadline():
    edits = [edit("e1", 100), edit("e2", 200), edit("e3", 250, pdf=False), edit("e4", 400)]
    assert scan.pick_version(edits, 300)["id"] == "e2"
    assert scan.pick_version(edits, 50) is None


def test_wilson_interval():
    lo, hi = scan.wilson(34, 42)
    assert 0.66 < lo < 0.70 and 0.89 < hi < 0.92
    assert scan.wilson(0, 0) == (0.0, 1.0)


def test_fetch_uses_deadline_version_and_skips_accepted_without_it(tmp_path, monkeypatch):
    monkeypatch.setattr(scan, "WORK", tmp_path)
    (tmp_path / "meta.json").write_text(json.dumps({"deadline": "2025-09-25T12:00:00Z"}))
    scan.write_csv(tmp_path / "sample.csv", [{"id": "A", "group": "accepted"}, {"id": "R", "group": "rejected"}], ["id", "group"])
    deadline = 1758801600000  # 2025-09-25T12:00Z in ms

    def fake_json(self, path, **params):
        assert path == "/notes/edits"
        if params["note.id"] == "A":
            return {"edits": [edit("a1", deadline - 10), edit("a2", deadline + 10)]}
        return {"edits": [edit("r1", deadline + 99)]}  # only a later upload

    def fake_bytes(self, path, **params):
        if path == "/notes/edits/attachment" and params["id"] == "a1":
            return b"%PDF-1.5 anonymous"
        if path == "/pdf" and params["id"] == "R":
            return b"%PDF-1.5 current"
        raise RuntimeError("404")

    monkeypatch.setattr(scan.Client, "json", fake_json)
    monkeypatch.setattr(scan.Client, "bytes", fake_bytes)
    scan.cmd_fetch(type("A", (), {"delay": 0})())
    got = {r["id"]: r["version"] for r in scan.read_csv(tmp_path / "fetched.csv")}
    assert got == {"A": "at-deadline", "R": "current"}
    assert (tmp_path / "pdfs" / "A.pdf").read_bytes() == b"%PDF-1.5 anonymous"


@pytest.mark.parametrize("labelled", [False, True])
def test_report_counts_papers_and_precision_without_naming_papers(labelled):
    meta = {
        "venue": "V",
        "seed": "0",
        "n_per_group": 2,
        "sampled_at": "2026-12-06",
        "population": {"accepted": 10, "rejected": 20, "desk_rejected": 5},
    }
    fetched = [
        {"id": "a", "group": "accepted", "version": "at-deadline"},
        {"id": "b", "group": "accepted", "version": "skipped"},
        {"id": "r1", "group": "rejected", "version": "current"},
        {"id": "r2", "group": "rejected", "version": "at-deadline"},
    ]
    blank = {"rule": "", "severity": "", "page": "", "message": "", "snippet": ""}
    findings = [
        {"id": "a", "group": "accepted", "version": "at-deadline", **blank},
        {"id": "r1", "group": "rejected", "version": "current", **blank},
        {
            "id": "r1",
            "group": "rejected",
            "version": "current",
            **{**blank, "rule": "ANON003", "snippet": "github.com/secret-lab"},
        },
        {"id": "r1", "group": "rejected", "version": "current", **{**blank, "rule": "ANON003", "snippet": "github.com/x"}},
        {"id": "r2", "group": "rejected", "version": "at-deadline", **blank},
    ]
    labels = [{"rule": "ANON003", "label": "tp"}, {"rule": "ANON003", "label": "unsure"}] if labelled else []
    md = scan.report(meta, fetched, findings, labels, "0.1.0")
    assert "| accepted | 10 | 2 | 1 | 0 | 1 | 1 |" in md
    assert "| ANON003 | 2 | 0/1 (0%" in md and "1/2 (50%" in md  # flagged: 0 of 1 accepted, 1 of 2 rejected
    assert "1/3 (33%" in md  # overall pools accepted + rejected
    assert ("1.5/2 (75%" in md) == labelled
    assert "secret-lab" not in md and "r1" not in md


def test_rate_limit_wait_uses_reset_time():
    from datetime import datetime, timezone

    now = datetime(2026, 12, 12, 14, 0, tzinfo=timezone.utc)
    body = json.dumps({"name": "RateLimitError", "status": 429, "details": {"resetTime": "2026-12-12T14:10:00.000Z"}})
    assert scan.rate_limit_wait(body, now) == pytest.approx(605)
    assert scan.rate_limit_wait("not json", now) == 60
    past = json.dumps({"details": {"resetTime": "2026-12-12T13:00:00Z"}})
    assert scan.rate_limit_wait(past, now) == 5


def test_update_status_merges_rows(tmp_path):
    path = tmp_path / "fetched.csv"
    scan.update_status(path, {"id": "a", "group": "rejected", "version": "current"})
    scan.update_status(path, {"id": "b", "group": "accepted", "version": "skipped"})
    scan.update_status(path, {"id": "b", "group": "accepted", "version": "at-deadline"})
    assert {r["id"]: r["version"] for r in scan.read_csv(path)} == {"a": "current", "b": "at-deadline"}
