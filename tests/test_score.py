import json

from paper_preflight.cli import main
from paper_preflight.html_report import render_html
from paper_preflight.model import Finding, Location, Severity
from paper_preflight.score import coverage, readiness, rule_points
from paper_preflight.venues import get_venue


def f(rule, sev, n=1):
    return [Finding(rule, Severity(sev), f"{rule} problem {i}", Location("p.pdf", page=i + 1)) for i in range(n)]


def test_clean_paper_is_ready():
    rd = readiness([])
    assert rd.score == 100 and rd.verdict == "ready" and rd.deductions == []


def test_points_repeat_and_cap():
    assert rule_points(Severity.ERROR, 1) == 12
    assert rule_points(Severity.ERROR, 2) == 16
    assert rule_points(Severity.ERROR, 50) == 24
    assert rule_points(Severity.WARNING, 1) == 3
    assert rule_points(Severity.WARNING, 9) == 6
    assert rule_points(Severity.INFO, 5) == 0


def test_any_error_means_not_ready():
    rd = readiness(f("ANON005", "error"))
    assert rd.score == 88 and rd.verdict == "not-ready" and "1 error first" in rd.summary


def test_warnings_lower_the_verdict_and_are_explained():
    rd = readiness(f("ANON002", "warning", 2) + f("ANON003", "warning") + f("PAGE001", "info"))
    assert rd.score == 100 - 4 - 3 and rd.verdict == "ready"
    assert [(d.rule, d.points, d.count) for d in rd.deductions] == [("ANON002", 4, 2), ("ANON003", 3, 1)]
    assert rd.deductions[0].title.startswith("An acknowledgements or funding section")
    notation = ("NOT001", "NOT003", "NOT004", "NOT005", "NOT006", "NOT007")
    almost = readiness([x for r in notation[:5] for x in f(r, "warning", 3)])
    assert almost.score == 75 and almost.verdict == "almost"
    assert readiness([x for r in notation for x in f(r, "warning", 3)]).verdict == "needs-work"


def test_unknown_rules_from_plugins_still_count():
    rd = readiness(f("XYZ001", "warning"))
    assert rd.deductions[0].rule == "XYZ001" and rd.score == 97


def test_coverage_says_what_was_not_checked():
    cov = {c["module"]: c for c in coverage("pdf")}
    assert cov["pages"]["status"] == "not-checked" and "No venue" in cov["pages"]["note"]
    assert cov["anonymity"]["status"] == "partial"
    assert cov["numbers"]["status"] == "partial" and "LaTeX source" in cov["numbers"]["note"]
    cov = {c["module"]: c for c in coverage("pdf", get_venue("iclr"), identity=True)}
    assert cov["pages"]["status"] == "checked"
    cov = {c["module"]: c for c in coverage("tex", get_venue("cvpr"), skipped={"anonymity"})}
    assert cov["anonymity"]["status"] == "not-checked"
    cov = {c["module"]: c for c in coverage("pdf", get_venue("iclr"), identity=True, ignore=["page001"])}
    assert cov["pages"]["status"] == "partial" and "PAGE001" in cov["pages"]["note"]


def test_html_report_is_standalone_and_escaped():
    findings = f("ANON005", "error") + [
        Finding("ANON007", Severity.ERROR, "<script>alert(1)</script>", Location("p.pdf", page=1))
    ]
    entry = {
        "file": "p.pdf",
        "venue": None,
        "venue_info": None,
        "findings": [dict(x.to_dict(), location=str(x.location)) for x in findings],
        "readiness": readiness(findings).to_dict(),
        "coverage": coverage("pdf"),
    }
    html = render_html([entry])
    assert html.startswith("<!doctype html>") and "<script" not in html and "&lt;script&gt;" in html
    assert "Not ready" in html and "76" in html and "What was checked" in html and "How the score works" in html
    assert "http://" not in html and "<link" not in html  # nothing loaded from the network
    two = render_html([entry, dict(entry, file="q.pdf")])
    assert 'href="#file1"' in two


def test_cli_prints_score_and_writes_html(pdf, tmp_path, capsys):
    dirty = pdf([["Hello."]], author="Jane Doe")
    out = tmp_path / "report.html"
    assert main(["check", str(dirty), "--html", str(out)]) == 1
    text = capsys.readouterr().out
    assert "readiness 88/100, Not ready. Biggest: ANON001 (-12)" in text
    html = out.read_text()
    assert "Submission readiness report" in html and "ANON001" in html
    main(["check", str(dirty), "--format", "json"])
    data = json.loads(capsys.readouterr().out)
    assert data["readiness"][str(dirty)]["score"] == 88
    main(["check", str(dirty), "--no-score"])
    assert "readiness" not in capsys.readouterr().out


def test_web_api_returns_score_and_report(pdf):
    from paper_preflight.api import run_check

    p = pdf([["Hello."]], author="Jane Doe")
    data = run_check(p.read_bytes(), "mine.pdf", {"venue": "iclr"})
    assert data["readiness"]["score"] < 100 and data["readiness"]["verdict"] == "not-ready"
    assert any(c["module"] == "pages" for c in data["coverage"])
    assert "mine.pdf" in data["report_html"] and "upload.pdf" not in data["report_html"]
