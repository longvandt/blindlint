"""Run blindlint on real anonymous submissions from OpenReview.

``eval/evaluate.py`` rebuilds camera-ready LaTeX sources in review mode. That measures precision, but not how often
real submissions leak, because acknowledgements, code links and emails are often added after acceptance. This
script looks at the PDFs that were actually submitted for double-blind review instead.

Steps (each reads the previous step's output, so any of them can be rerun):

    python eval/openreview_scan.py sample --n 100      # random sample of submissions per decision group
    python eval/openreview_scan.py fetch               # download the submitted PDF of each sampled paper
    python eval/openreview_scan.py run                 # run blindlint on every PDF
    python eval/openreview_scan.py review --per-rule 30   # write review.csv: a random sample of findings to label
    python eval/openreview_scan.py report              # write eval/openreview_results.md

Run it on your own computer: OpenReview blocks cloud servers. If the API answers with a "challenge" error, set
``OPENREVIEW_USERNAME`` and ``OPENREVIEW_PASSWORD`` (any OpenReview account) and run the step again.

What is sampled
---------------
The default is ICLR 2026, which publishes every submission, rejected ones included. Each decision group is
sampled separately with a fixed seed, so the run can be repeated exactly:

* ``rejected``: rejected submissions. Their PDF on OpenReview is still the anonymous version.
* ``withdrawn``: withdrawn submissions that were made public.
* ``desk_rejected``: desk-rejected submissions. Some were rejected *for* breaking anonymity, so this group is
  biased towards leaks; it is reported separately and left out of the overall rate.
* ``accepted``: accepted papers. Their current PDF is the camera-ready version with names, so only the version
  uploaded before the submission deadline is used. If OpenReview does not serve that older version, the paper is
  skipped and counted as such.

For every paper the script prefers the last PDF uploaded before ``--deadline`` (the full-paper deadline, by default
2025-09-24 Anywhere on Earth), which is the version reviewers were first assigned. Rebuttal revisions are anonymous
too, so for non-accepted papers the current PDF is used when the older one cannot be downloaded; the report says
how many papers used which version.

Hand review
-----------
``review`` writes ``review.csv`` with a random sample of findings per rule. Fill the ``label`` column:

* ``tp``: the finding is correct and the text would tell a reviewer who the authors are, or narrow it to a small
  group (a name, an email, an affiliation, an acknowledgements or funding section naming people or grants, a link
  to the authors' own GitHub/website, "in our previous work [12]" pointing at a named paper).
* ``fp``: the finding is wrong or harmless (someone else's code, a dataset, a published tool, a generic phrase).
* ``unsure``: cannot tell from the snippet and the PDF. Counted as half in the precision.

For rules that are not about anonymity (page and word limits), ``tp`` means the finding is correct.

Privacy
-------
These are real submissions, many of them rejected. Everything that names a paper (forum IDs, titles, snippets,
review.csv) stays in ``eval/work/openreview/``, which is git-ignored. Only the aggregate counts in
``eval/openreview_results.md`` are meant to be shared. Do not publish which rejected paper leaked what.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import random
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE / "work" / "openreview"
RESULTS_MD = HERE / "openreview_results.md"
API = "https://api2.openreview.net"
USER_AGENT = "blindlint-eval/0.1 (+https://github.com/longvandt/blindlint)"

GROUPS = {
    "accepted": "",
    "rejected": "/Rejected_Submission",
    "withdrawn": "/Withdrawn_Submission",
    "desk_rejected": "/Desk_Rejected_Submission",
}
# Groups that make up the overall rate. Desk rejections are biased (some are rejected for leaking).
OVERALL = ("accepted", "rejected", "withdrawn")
# 2025-09-24 Anywhere on Earth (UTC-12) ends at 2025-09-25 12:00 UTC.
DEFAULT_DEADLINE = "2025-09-25T12:00:00Z"
DEFAULT_VENUE = "ICLR.cc/2026/Conference"


# ----------------------------------------------------------------------------------------------- HTTP


class Client:
    def __init__(self, delay: float = 1.0):
        self.delay = delay
        self.token: str | None = None
        self._last = 0.0

    def login(self) -> None:
        user, pw = os.environ.get("OPENREVIEW_USERNAME"), os.environ.get("OPENREVIEW_PASSWORD")
        if not (user and pw) or self.token:
            return
        body = json.dumps({"id": user, "password": pw}).encode()
        data = json.loads(self._request(f"{API}/login", body, {"Content-Type": "application/json"}))
        self.token = data.get("token")

    def _request(self, url: str, body: bytes | None = None, headers: dict | None = None) -> bytes:
        wait = self.delay - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        h = {"User-Agent": USER_AGENT, **(headers or {})}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        req = urllib.request.Request(url, data=body, headers=h)
        attempt = 0
        while attempt < 4:
            attempt += 1
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    self._last = time.monotonic()
                    return r.read()
            except urllib.error.HTTPError as e:
                self._last = time.monotonic()
                text = e.read()[:2000].decode("utf-8", "replace")
                if e.code == 429:
                    # OpenReview counts refused requests too, so wait for the window to reset instead of retrying.
                    wait = rate_limit_wait(text)
                    print(f"  rate limited; waiting {wait / 60:.0f} min", flush=True)
                    time.sleep(wait)
                    attempt -= 1
                    continue
                if e.code >= 500:
                    time.sleep(5 * attempt)
                    continue
                if "Challenge" in text:
                    raise SystemExit(
                        "OpenReview asks for a browser challenge. Set OPENREVIEW_USERNAME and OPENREVIEW_PASSWORD "
                        "and run this step again (this does not work from cloud servers at all)."
                    ) from None
                raise RuntimeError(f"HTTP {e.code} for {url}: {text[:400]}") from None
        raise RuntimeError(f"giving up on {url}")

    def json(self, path: str, **params) -> dict:
        return json.loads(self._request(f"{API}{path}?{urllib.parse.urlencode(params)}"))

    def bytes(self, path: str, **params) -> bytes:
        return self._request(f"{API}{path}?{urllib.parse.urlencode(params)}")


def rate_limit_wait(text: str, now: datetime | None = None) -> float:
    """Seconds until OpenReview's rate-limit window resets, from the resetTime in a 429 reply (60 s if missing)."""
    try:
        reset = json.loads(text)["details"]["resetTime"]
    except (ValueError, KeyError, TypeError):
        return 60.0
    now = now or datetime.now(timezone.utc)
    return max(5.0, (datetime.fromisoformat(reset.replace("Z", "+00:00")) - now).total_seconds() + 5)


# ----------------------------------------------------------------------------------------------- steps


def list_group(client: Client, venueid: str) -> list[dict]:
    notes, offset = [], 0
    while True:
        page = client.json("/notes", **{"content.venueid": venueid, "limit": 1000, "offset": offset})
        batch = page.get("notes", [])
        notes += batch
        offset += len(batch)
        if not batch or offset >= page.get("count", 0):
            return notes


def cmd_sample(args: argparse.Namespace) -> None:
    client = Client(args.delay)
    client.login()
    WORK.mkdir(parents=True, exist_ok=True)
    rows, population = [], {}
    for group in args.groups:
        venueid = args.venue + GROUPS[group]
        notes = list_group(client, venueid)
        population[group] = len(notes)
        picked = sample_ids(sorted(n["id"] for n in notes), args.n, f"{args.seed}:{group}")
        print(f"{group}: {len(notes)} submissions, sampled {len(picked)}")
        rows += [{"id": i, "group": group} for i in picked]
    write_csv(WORK / "sample.csv", rows, ["id", "group"])
    meta = {
        "venue": args.venue,
        "seed": args.seed,
        "n_per_group": args.n,
        "deadline": args.deadline,
        "population": population,
        "sampled_at": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    }
    (WORK / "meta.json").write_text(json.dumps(meta, indent=2))


def sample_ids(ids: list[str], n: int, seed: str) -> list[str]:
    """A reproducible simple random sample: the same IDs and seed always give the same papers."""
    return sorted(random.Random(seed).sample(ids, min(n, len(ids))))


def pick_version(edits: list[dict], deadline_ms: int) -> dict | None:
    """The last edit that uploaded a PDF at or before the deadline."""
    with_pdf = [e for e in edits if ((e.get("note") or {}).get("content") or {}).get("pdf", {}).get("value")]
    before = [e for e in with_pdf if (e.get("tcdate") or e.get("cdate") or 0) <= deadline_ms]
    return max(before, key=lambda e: e.get("tcdate") or e.get("cdate") or 0) if before else None


def fetch_edit_pdf(client: Client, edit_id: str) -> bytes | None:
    for path in ("/notes/edits/attachment", "/attachment"):
        try:
            data = client.bytes(path, id=edit_id, name="pdf")
        except RuntimeError:
            continue
        if data.startswith(b"%PDF"):
            return data
    return None


def cmd_fetch(args: argparse.Namespace) -> None:
    client = Client(args.delay)
    client.login()
    meta = json.loads((WORK / "meta.json").read_text())
    deadline_ms = int(datetime.fromisoformat(meta["deadline"].replace("Z", "+00:00")).timestamp() * 1000)
    pdfs = WORK / "pdfs"
    pdfs.mkdir(exist_ok=True)
    status = {r["id"]: r for r in read_csv(WORK / "fetched.csv")} if (WORK / "fetched.csv").exists() else {}
    for row in read_csv(WORK / "sample.csv"):
        pid, group = row["id"], row["group"]
        if getattr(args, "groups", None) and group not in args.groups:
            continue
        if pid in status and (status[pid]["version"] == "skipped" or (pdfs / f"{pid}.pdf").exists()):
            continue
        version, data = "skipped", None
        edits = []
        # The edit history is rate limited much harder than PDFs (18 vs 100 requests an hour), so --current-only
        # skips it for groups whose current PDF is still anonymous.
        if not (getattr(args, "current_only", False) and group != "accepted"):
            try:
                edits = client.json("/notes/edits", **{"note.id": pid}).get("edits", [])
            except RuntimeError as e:
                print(f"  {pid}: no edit history ({e})")
        edit = pick_version(edits, deadline_ms)
        if edit:
            data = fetch_edit_pdf(client, edit["id"])
            if data:
                version = "at-deadline"
        if data is None and group != "accepted":
            try:
                data = client.bytes("/pdf", id=pid)
                version = "current" if data.startswith(b"%PDF") else "skipped"
            except RuntimeError as e:
                print(f"  {pid}: {e}")
        if version != "skipped" and data:
            (pdfs / f"{pid}.pdf").write_bytes(data)
        status[pid] = {"id": pid, "group": group, "version": version}
        print(f"{group:13} {pid}  {version}", flush=True)
        update_status(WORK / "fetched.csv", status[pid])


def cmd_run(args: argparse.Namespace) -> None:
    out = []
    fetched = [r for r in read_csv(WORK / "fetched.csv") if r["version"] != "skipped"]
    for i, row in enumerate(fetched, 1):
        pdf = WORK / "pdfs" / f"{row['id']}.pdf"
        proc = subprocess.run(
            [sys.executable, "-m", "blindlint", "check", str(pdf), "--venue", args.venue_rules, "--format", "json"],
            capture_output=True,
            text=True,
            timeout=300,
        )
        try:
            findings = [f for fs in json.loads(proc.stdout or "{}").get("files", {}).values() for f in fs]
        except json.JSONDecodeError:
            print(f"  {row['id']}: blindlint failed: {proc.stderr[-300:]}")
            out.append({**row, "rule": "ERROR", "severity": "", "page": "", "message": proc.stderr[-300:], "snippet": ""})
            continue
        out.append({**row, "rule": "", "severity": "", "page": "", "message": "", "snippet": ""})  # paper was checked
        for f in findings:
            out.append(
                {
                    **row,
                    "rule": f["rule"],
                    "severity": f["severity"],
                    "page": f.get("page") or "",
                    "message": f["message"],
                    "snippet": (f.get("snippet") or "")[:300],
                }
            )
        print(f"[{i}/{len(fetched)}] {row['id']}: {len(findings)} findings")
    write_csv(WORK / "findings.csv", out, ["id", "group", "version", "rule", "severity", "page", "message", "snippet"])


def cmd_review(args: argparse.Namespace) -> None:
    findings = [f for f in read_csv(WORK / "findings.csv") if f["rule"] and f["rule"] != "ERROR"]
    by_rule = defaultdict(list)
    for i, f in enumerate(findings):
        by_rule[f["rule"]].append({**f, "key": str(i)})
    old = {r["key"]: r for r in read_csv(WORK / "review.csv")} if (WORK / "review.csv").exists() else {}
    rows = []
    for rule in sorted(by_rule):
        items = by_rule[rule]
        picked = random.Random(f"{args.seed}:{rule}").sample(items, min(args.per_rule, len(items)))
        for f in sorted(picked, key=lambda f: int(f["key"])):
            prev = old.get(f["key"], {})
            url = f"https://openreview.net/forum?id={f['id']}"
            rows.append({**f, "url": url, "label": prev.get("label", ""), "note": prev.get("note", "")})
    cols = ["key", "rule", "group", "version", "page", "message", "snippet", "url", "label", "note"]
    write_csv(WORK / "review.csv", rows, cols)
    print(f"wrote {WORK / 'review.csv'}: {len(rows)} findings from {len(by_rule)} rules; fill the label column")


def cmd_report(args: argparse.Namespace) -> None:
    meta = json.loads((WORK / "meta.json").read_text())
    fetched = read_csv(WORK / "fetched.csv")
    findings = read_csv(WORK / "findings.csv")
    labels = read_csv(WORK / "review.csv") if (WORK / "review.csv").exists() else []
    RESULTS_MD.write_text(report(meta, fetched, findings, labels, blindlint_version()))
    print(f"wrote {RESULTS_MD}")


# ----------------------------------------------------------------------------------------------- report


def wilson(k: float, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def rate(k: float, n: int) -> str:
    if n == 0:
        return "n/a"
    lo, hi = wilson(k, n)
    return f"{k:g}/{n} ({k / n:.0%}, 95% CI {lo:.0%}-{hi:.0%})"


def report(meta: dict, fetched: list[dict], findings: list[dict], labels: list[dict], version: str) -> str:
    groups = [g for g in GROUPS if g in meta["population"]]
    checked = defaultdict(set)  # group -> papers checked
    flagged = defaultdict(set)  # (group, rule) -> papers
    count = Counter()  # rule -> findings
    errors = 0
    for f in findings:
        if f["rule"] == "ERROR":
            errors += 1
            continue
        checked[f["group"]].add(f["id"])
        if f["rule"]:
            flagged[(f["group"], f["rule"])].add(f["id"])
            count[f["rule"]] += 1
    versions = Counter((r["group"], r["version"]) for r in fetched)
    rules = sorted({r for _, r in flagged})
    overall_n = sum(len(checked[g]) for g in OVERALL if g in checked)

    lines = [
        "# blindlint on real anonymous submissions",
        "",
        f"Venue: `{meta['venue']}`. Sampled {meta['sampled_at']} with seed {meta['seed']}, up to {meta['n_per_group']} "
        f"submissions per decision group (simple random sample). blindlint {version}, venue rules `iclr`, no names "
        "given (`--identity` not used). Generated by `python eval/openreview_scan.py report`.",
        "",
        "## Sample",
        "",
        "| Group | Submissions on OpenReview | Sampled | PDF before deadline | Current anonymous PDF | Skipped | Checked |",
        "|---|---|---|---|---|---|---|",
    ]
    for g in groups:
        sampled = sum(v for (gg, _), v in versions.items() if gg == g)
        lines.append(
            f"| {g} | {meta['population'][g]} | {sampled} | {versions[(g, 'at-deadline')]} | {versions[(g, 'current')]} | "
            f"{versions[(g, 'skipped')]} | {len(checked[g])} |"
        )
    if errors:
        lines += ["", f"blindlint failed on {errors} PDFs; they are not counted."]
    lines += [
        "",
        "## Papers flagged, by rule",
        "",
        "Share of checked papers with at least one finding from the rule. A finding is not a confirmed leak; see the "
        "precision table below. The overall column pools " + ", ".join(OVERALL) + " (desk rejections are biased "
        "towards leaks and kept apart).",
        "",
        "| Rule | Findings | " + " | ".join(groups) + " | Overall |",
        "|---|---|" + "---|" * len(groups) + "---|",
    ]
    for rule in rules:
        cells = [rate(len(flagged[(g, rule)]), len(checked[g])) for g in groups]
        overall_k = sum(len(flagged[(g, rule)]) for g in OVERALL)
        lines.append(f"| {rule} | {count[rule]} | " + " | ".join(cells) + f" | {rate(overall_k, overall_n)} |")

    lines += [
        "",
        "## Precision (hand-labelled sample)",
        "",
        "A random sample of findings per rule was read by hand: `tp` if the text would tell a reviewer who the authors "
        "are, `fp` if it is wrong or harmless, `unsure` counted as half.",
        "",
        "| Rule | Findings | Labelled | True | False | Unsure | Precision |",
        "|---|---|---|---|---|---|---|",
    ]
    lab = defaultdict(Counter)
    for r in labels:
        lab[r["rule"]][(r.get("label") or "").strip().lower() or "unlabelled"] += 1
    for rule in rules:
        c = lab[rule]
        n = c["tp"] + c["fp"] + c["unsure"]
        tp = c["tp"] + 0.5 * c["unsure"]
        lines.append(
            f"| {rule} | {count[rule]} | {n} | {c['tp']} | {c['fp']} | {c['unsure']} | {rate(tp, n) if n else 'not labelled'} |"
        )
    lines += [
        "",
        "## Limits of this measurement",
        "",
        "* One venue and one year. Other venues have other templates and other habits.",
        "* Only public submissions: withdrawn papers whose authors kept them private are not in the population.",
        "* For accepted papers only the version uploaded before the deadline can be used; papers whose older version "
        "OpenReview did not serve are skipped, which can bias that group.",
        "* Precision comes from a sample, so it has the confidence interval shown. Rules with few findings have wide intervals.",
        "* Flagged rates count papers with any finding, true or false. Multiply by precision for a rough estimate of "
        "real leaks; it is not a paper-level measurement.",
        "* Checks that need the author's names (`--identity`) or the LaTeX source were not run, so leaks only those "
        "checks find are not counted.",
        "",
    ]
    return "\n".join(lines)


# ----------------------------------------------------------------------------------------------- helpers


def blindlint_version() -> str:
    try:
        from blindlint import __version__

        return __version__
    except ImportError:
        return "unknown"


def update_status(path: Path, row: dict) -> None:
    """Add or replace one paper's row in fetched.csv, re-reading it first so parallel fetches do not clobber it."""
    import fcntl

    with (path.parent / ".fetched.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        rows = {r["id"]: r for r in read_csv(path)} if path.exists() else {}
        rows[row["id"]] = row
        write_csv(path, list(rows.values()), ["id", "group", "version"])


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write_csv(path: Path, rows: list[dict], cols: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("sample", help="pick a random sample of submissions per decision group")
    p.add_argument("--venue", default=DEFAULT_VENUE)
    p.add_argument("--groups", nargs="+", default=list(GROUPS), choices=list(GROUPS))
    p.add_argument("--n", type=int, default=100, help="papers per group (default 100)")
    p.add_argument("--seed", default="0")
    p.add_argument("--deadline", default=DEFAULT_DEADLINE, help="UTC time of the full-paper deadline")
    p.add_argument("--delay", type=float, default=1.0, help="seconds between requests")
    p.set_defaults(func=cmd_sample)
    p = sub.add_parser("fetch", help="download the submitted PDF of each sampled paper")
    p.add_argument("--delay", type=float, default=1.0)
    p.add_argument("--groups", nargs="+", choices=list(GROUPS), help="only fetch these groups (default all)")
    p.add_argument(
        "--current-only",
        action="store_true",
        help="for groups other than accepted, take the current anonymous PDF without reading the edit history",
    )
    p.set_defaults(func=cmd_fetch)
    p = sub.add_parser("run", help="run blindlint on every downloaded PDF")
    p.add_argument("--venue-rules", default="iclr")
    p.set_defaults(func=cmd_run)
    p = sub.add_parser("review", help="write review.csv with a random sample of findings per rule")
    p.add_argument("--per-rule", type=int, default=30)
    p.add_argument("--seed", default="0")
    p.set_defaults(func=cmd_review)
    p = sub.add_parser("report", help="write eval/openreview_results.md from the findings and labels")
    p.set_defaults(func=cmd_report)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
