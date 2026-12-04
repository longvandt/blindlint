"""A standalone HTML report: the readiness score, what lowered it, what was checked, and every finding.

One file with inline CSS and no scripts or external links, so it opens offline, prints cleanly and can be
attached to an e-mail to co-authors. Used by `preflight check --html report.html` and by the web demo's
"Download report" button; both pass the dicts built by `score.report_entry` (or `api.run_check`).
"""

from __future__ import annotations

import datetime as _dt
from html import escape

from . import __version__
from .model import Severity
from .score import ALMOST, POINTS, READY, module_label

_VERDICT_CLASS = {"ready": "ok", "almost": "info", "needs-work": "warning", "not-ready": "error"}
_STATUS = {
    "checked": ("✓", "ok", "Checked"),
    "partial": ("!", "warning", "Partly checked"),
    "not-checked": ("–", "muted", "Not checked"),
}
_CSS_VAR = {"ok": "ok", "info": "info", "warning": "warn", "error": "err"}
_SEV_WORD = {"error": "Error", "warning": "Warning", "info": "Note"}

CSS = """
:root{--bg:#f7f7f5;--card:#fff;--fg:#1d1d1f;--muted:#6b6b70;--line:#e3e3e0;--accent:#2b59c3;
--err:#c4314b;--errbg:#fdecef;--warn:#a35f00;--warnbg:#fff4e0;--info:#2b59c3;--infobg:#eaf0fd;--ok:#1d7a46;--okbg:#e6f5ec}
@media (prefers-color-scheme:dark){:root{--bg:#141416;--card:#1d1d20;--fg:#ececee;--muted:#9a9aa2;--line:#2e2e33;
--accent:#7fa2ff;--err:#ff7b8d;--errbg:#3a1d23;--warn:#ffb54d;--warnbg:#382a14;--info:#7fa2ff;--infobg:#1c2440;--ok:#5fd18f;--okbg:#16301f}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
main{max-width:880px;margin:0 auto;padding:32px 16px 48px}
h1{font-size:24px;margin:0 0 4px}h2{font-size:18px;margin:0 0 12px}h3{font-size:15px;margin:18px 0 6px}
.muted,.loc{color:var(--muted)}.loc{font-size:13px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:20px;margin-bottom:16px;break-inside:avoid}
.file{margin-top:28px}
.hero{display:flex;gap:24px;align-items:center;flex-wrap:wrap}
.ring{flex:none}
.ring text{font:700 30px/1 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;fill:var(--fg)}
.ring .of{font-size:12px;font-weight:400;fill:var(--muted)}
.verdict{font-size:22px;font-weight:700;margin:0}
.pill{display:inline-block;padding:2px 10px;border-radius:999px;font-size:12px;font-weight:600;white-space:nowrap}
.error{color:var(--err);background:var(--errbg)}.warning{color:var(--warn);background:var(--warnbg)}
.info{color:var(--info);background:var(--infobg)}.ok{color:var(--ok);background:var(--okbg)}
.muted.pill{background:var(--line)}
.pills{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{text-align:left;padding:7px 8px;border-top:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-weight:600;font-size:13px;border-top:0}
td.num{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.minus{color:var(--err);font-weight:700}
code,.rule{font-family:ui-monospace,Menlo,monospace;font-size:12px}
.rule{color:var(--muted)}
.cov td:first-child{width:28px;text-align:center;font-weight:700}
.f{border-top:1px solid var(--line);padding:12px 0}
.f:first-of-type{border-top:0}
.head{display:flex;gap:8px;align-items:baseline;flex-wrap:wrap}
.msg{font-weight:600;word-break:break-word}
.snip{margin:6px 0 0;padding:6px 10px;border-left:3px solid var(--line);color:var(--muted);font-size:13px;word-break:break-word}
.hint{margin-top:6px;font-size:13px}
details summary{cursor:pointer;color:var(--muted);font-size:13px;margin-top:8px}
nav ul{margin:6px 0 0;padding-left:20px}
footer{color:var(--muted);font-size:12px;margin-top:28px}
footer p{margin:4px 0}
a{color:var(--accent)}
@media print{body{background:#fff}.card{border-color:#ccc}details{display:block}details>*{display:block}}
"""


def _ring(score: int, cls: str) -> str:
    r, c = 42, 2 * 3.14159 * 42
    filled = c * max(0, min(score, 100)) / 100
    color = f"var(--{_CSS_VAR[cls]})"
    return (
        f'<svg class="ring" width="112" height="112" viewBox="0 0 112 112" role="img" aria-label="Readiness score {score} out of 100">'
        f'<circle cx="56" cy="56" r="{r}" fill="none" stroke="var(--line)" stroke-width="10"/>'
        f'<circle cx="56" cy="56" r="{r}" fill="none" stroke="{color}" stroke-width="10" stroke-linecap="round" '
        f'stroke-dasharray="{filled:.1f} {c:.1f}" transform="rotate(-90 56 56)"/>'
        f'<text x="56" y="60" text-anchor="middle">{score}</text>'
        f'<text x="56" y="78" text-anchor="middle" class="of">of 100</text></svg>'
    )


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _hero(entry: dict) -> str:
    rd = entry["readiness"]
    cls = _VERDICT_CLASS[rd["verdict"]]
    notes = sum(1 for f in entry["findings"] if f["severity"] == "info")
    pills = []
    if rd["errors"]:
        pills.append(f'<span class="pill error">{_plural(rd["errors"], "error")}</span>')
    if rd["warnings"]:
        pills.append(f'<span class="pill warning">{_plural(rd["warnings"], "warning")}</span>')
    if notes:
        pills.append(f'<span class="pill info">{_plural(notes, "note")}</span>')
    if not pills:
        pills.append('<span class="pill ok">No problems found</span>')
    return (
        f'<div class="card hero">{_ring(rd["score"], cls)}<div>'
        f'<p class="verdict" style="color:var(--{_CSS_VAR[cls]})">{escape(rd["label"])}</p>'
        f"<div>{escape(rd['summary'])}</div>"
        f'<div class="pills">{"".join(pills)}</div></div></div>'
    )


def _deductions(entry: dict) -> str:
    rd = entry["readiness"]
    if not rd["deductions"]:
        return '<div class="card"><h2>What lowers the score</h2><p class="muted">Nothing. Every check that ran came back clean.</p></div>'
    rows = []
    for d in rd["deductions"]:
        rows.append(
            f'<tr><td class="num minus">−{d["points"]}</td>'
            f'<td><span class="pill {d["severity"]}">{_SEV_WORD[d["severity"]]}</span></td>'
            f'<td>{escape(d["title"])}<br><span class="rule">{escape(d["rule"])}</span> <span class="loc">· {escape(d["module_label"])}</span></td>'
            f'<td class="num">{d["count"]}×</td></tr>'
        )
    return (
        '<div class="card"><h2>What lowers the score</h2>'
        '<p class="loc">Biggest first. Fixing a row gives back its points.</p>'
        '<table><thead><tr><th class="num">Points</th><th>Level</th><th>Problem</th><th class="num">Found</th></tr></thead>'
        f"<tbody>{''.join(rows)}</tbody></table></div>"
    )


def _coverage(entry: dict) -> str:
    rows = []
    for c in entry.get("coverage") or []:
        icon, cls, word = _STATUS[c["status"]]
        rows.append(
            f'<tr><td class="{cls}" style="background:none">{icon}</td><td><strong>{escape(c["label"])}</strong> '
            f'<span class="pill {cls}">{word}</span>{"<br><span class=loc>" + escape(c["note"]) + "</span>" if c["note"] else ""}</td></tr>'
        )
    if not rows:
        return ""
    return (
        '<div class="card"><h2>What was checked</h2>'
        '<p class="loc">The score only counts what was checked. Anything marked “not checked” is up to you.</p>'
        f'<table class="cov"><tbody>{"".join(rows)}</tbody></table></div>'
    )


def _finding(f: dict) -> str:
    return (
        f'<div class="f"><div class="head"><span class="pill {f["severity"]}">{_SEV_WORD[f["severity"]]}</span>'
        f'<span class="msg">{escape(f["message"])}</span></div>'
        f'<div class="head"><span class="rule">{escape(f["rule"])}</span><span class="loc">{escape(f.get("location") or "")}</span></div>'
        + (f'<div class="snip">{escape(f["snippet"])}</div>' if f.get("snippet") else "")
        + (f'<div class="hint">Fix: {escape(f["hint"])}</div>' if f.get("hint") else "")
        + "</div>"
    )


def _findings(entry: dict) -> str:
    from .registry import all_rules

    modules = {r.id: r.module for r in all_rules()}
    groups: dict[str, list[dict]] = {}
    for f in entry["findings"]:
        groups.setdefault(modules.get(f["rule"], f["rule"].rstrip("0123456789").lower()), []).append(f)
    if not groups:
        return ""
    parts = ['<div class="card"><h2>Findings</h2>']
    for module, fs in groups.items():
        main = [f for f in fs if f["severity"] != "info"]
        notes = [f for f in fs if f["severity"] == "info"]
        parts.append(f"<h3>{escape(module_label(module))}</h3>")
        parts += [_finding(f) for f in main]
        if notes:
            body = "".join(_finding(f) for f in notes)
            parts.append(body if not main else f"<details><summary>{_plural(len(notes), 'note')}</summary>{body}</details>")
    parts.append("</div>")
    return "".join(parts)


def _file_section(entry: dict, idx: int) -> str:
    sub = [escape(entry["file"])]
    if entry.get("venue"):
        sub.append(escape(entry["venue"]))
    vi = entry.get("venue_info")
    warn = ""
    if vi and not vi.get("verified", True):
        warn = (
            f'<p class="loc">The {escape(vi["name"])} rules used here are unverified. '
            f'Check them against <a href="{escape(vi["source"])}">the official call</a>.</p>'
        )
    return (
        f'<section class="file" id="file{idx}"><h2>{escape(entry["file"])}</h2>'
        f'<p class="loc">{" · ".join(sub[1:]) or "No venue picked"}</p>{warn}'
        + _hero(entry)
        + _deductions(entry)
        + _coverage(entry)
        + _findings(entry)
        + "</section>"
    )


def render_html(entries: list[dict], generated: _dt.datetime | None = None) -> str:
    generated = generated or _dt.datetime.now().astimezone()
    title = "Submission readiness report"
    if len(entries) == 1:
        title += f": {entries[0]['file']}"
    nav = ""
    if len(entries) > 1:
        items = "".join(
            f'<li><a href="#file{i}">{escape(e["file"])}</a> · {e["readiness"]["score"]}/100, {escape(e["readiness"]["label"])}</li>'
            for i, e in enumerate(entries)
        )
        nav = f'<nav class="card"><strong>{len(entries)} files</strong><ul>{items}</ul></nav>'
    e1, e2, e3 = POINTS[Severity.ERROR]
    w1, w2, w3 = POINTS[Severity.WARNING]
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<style>{CSS}</style>
</head>
<body>
<main>
<h1>Submission readiness report</h1>
<p class="loc">Made by paper-preflight {__version__} on {generated.strftime("%Y-%m-%d %H:%M")}</p>
{nav}
{"".join(_file_section(e, i) for i, e in enumerate(entries))}
<footer>
<p><strong>How the score works.</strong> Every paper starts at 100. Each rule that finds a problem takes points off:
an error takes {e1} points (+{e2} for each repeat, at most {e3}), a warning takes {w1} (+{w2} per repeat, at most {w3}), notes take nothing.
Any error means “Not ready”, because errors are problems that can get a paper desk-rejected.
With no errors, {READY} or more is “Ready to submit” and {ALMOST} or more is “Almost ready”.</p>
<p>The score is a checklist, not a judgement of the research. It cannot see problems no rule looks for.</p>
<p>This report quotes text from your paper. Share it only with people who may read the paper.</p>
<p><a href="https://github.com/longvandt/paper-preflight">paper-preflight on GitHub</a></p>
</footer>
</main>
</body>
</html>
"""
