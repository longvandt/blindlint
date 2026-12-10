"""Measure the online reference checks (CITE001-004) on public sets of invented and correct references.

    python eval/references.py fetch                       # download the sets into eval/.data/references
    python eval/references.py run gptzero                 # check every reference against the live databases
    python eval/references.py run hallmark-dev --sample 300
    python eval/references.py report                      # write eval/references.md from the runs

Sets:

* ``gptzero``: the 151 invented references GPTZero's staff confirmed in NeurIPS 2025 papers (100) and ICLR 2026
  submissions (51), each as the paper printed it. Every one is invented, so this set measures only how many are caught.
  https://gptzero.me/news/neurips/ and https://gptzero.me/news/iclr-2026/. The tables are not redistributed.
* ``hallmark-dev`` and ``hallmark-test``: HALLMARK v1.2.3 (MIT, https://github.com/rpatrik96/hallmark), BibTeX
  entries labelled VALID or HALLUCINATED with 14 kinds of invention. It measures false alarms too.
* ``badalova``: the 104 references of Badalova & Mayr (2026), three documents checked by hand (71 verified, 33
  problematic), on which the study ran five other checkers (Zenodo 10.5281/zenodo.21457492, CC BY 4.0). The BibTeX
  is the transcription published with paper-preflight (MIT, pinned below), so both tools read the same entries.
  Never used while developing blindlint.

Development uses ``hallmark-dev`` only. ``gptzero`` and ``hallmark-test`` are for the final numbers, so that the
rules are not tuned to the references they are scored on.

A reference counts as flagged when blindlint reports a warning or an error about it, the same rule as other tools'
published numbers. Answers from the databases are cached in eval/.cache for a month, so a rerun asks again only
for what changed.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import sys
import time
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from blindlint import __version__  # noqa: E402
from blindlint.citations.http import HttpClient  # noqa: E402
from blindlint.citations.pipeline import run_pipeline  # noqa: E402
from blindlint.citations.refs import references_for  # noqa: E402
from blindlint.citations.sources import settings_from  # noqa: E402
from blindlint.loaders import load  # noqa: E402
from blindlint.rules.citations import findings_from_results  # noqa: E402

DATA = HERE / ".data" / "references"
CACHE = HERE / ".cache" / "http"
RUNS = HERE / "references_runs"
RESULTS_MD = HERE / "references.md"

SHEET = "https://docs.google.com/spreadsheets/d/{}/export?format=csv"
GPTZERO = {  # name: (sheet id, SHA-256 of the table as measured)
    "neurips2025": (
        "14hIuCK7HCnGhdCuxfwp1wIYbbHMn-K3FNvY9NgWGW0Y",
        "7af222edbe52d06b356f3e998109c2cbd16f0420bd80ec8c25e00865c4ef4658",
    ),
    "iclr2026": (
        "1WIf6EGQXN9TMCeH7d18GWC4H14Sb9h5NBKTB_3vawD8",
        "cabb793d42282d11d84c45c8fd26d423b1482477d193bc5c0ed27efabbe0ccbc",
    ),
}
HALLMARK_RAW = "https://raw.githubusercontent.com/rpatrik96/hallmark/75e39a08b69aa2dc2caf0d7d9d9f216325bc676c/data/v1.2/{}.jsonl"
HALLMARK = {  # split: SHA-256 of v1.2.3
    "dev_public": "d04a19f469765345febd5ca1a8c45edbe07c1937734edd695fd87f6184890a27",
    "test_public": "b06821c91398da9aecf35ce4cba0baf8eea6632f384e9984530e10bbd27ce45b",
}
BADALOVA = (  # BibTeX transcription of Badalova & Mayr's references, and its SHA-256
    "https://raw.githubusercontent.com/amos689/paper-preflight/e3c490b97fa1088558b91cf414765c69fb34980a/evals/badalova_mayr.bib",
    "89bbc129aa9e7158743855cb0fb67f261635ce83d92263c01a837c2aa76e30af",
)
FLAG = {"warning", "error"}


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": f"blindlint-eval/{__version__}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def fetch(_: argparse.Namespace) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    targets = [(f"gptzero-{n}.csv", SHEET.format(sid), sha) for n, (sid, sha) in GPTZERO.items()]
    targets += [(f"hallmark-{s}.jsonl", HALLMARK_RAW.format(s), sha) for s, sha in HALLMARK.items()]
    targets.append(("badalova_mayr.bib", *BADALOVA))
    for name, url, sha in targets:
        body = _get(url)
        (DATA / name).write_bytes(body)
        digest = hashlib.sha256(body).hexdigest()
        print(f"{name}: {'as measured' if digest == sha else 'CHANGED: ' + digest}")


# ------------------------------------------------------------------ sets -> input files + labels


def _gptzero_rows() -> list[dict]:
    rows = []
    for name in GPTZERO:
        with (DATA / f"gptzero-{name}.csv").open(encoding="utf-8", newline="") as fh:
            for n, row in enumerate(csv.DictReader(fh), start=1):
                cols = {k.strip().lower(): v for k, v in row.items() if k}
                rows.append({
                    "id": f"{name}:{n}",
                    "text": " ".join(cols["example of verified hallucination"].split()),
                    "label": "HALLUCINATED",
                    "kind": name,  # GPTZero's comments are not copied into the committed results
                })  # fmt: skip
    return rows


def _hallmark_rows(split: str) -> list[dict]:
    rows = []
    for line in (DATA / f"hallmark-{split}.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        e = json.loads(line)
        if e["bibtex_key"].startswith("__canary__"):
            continue
        rows.append({"id": e["bibtex_key"], "type": e["bibtex_type"], "fields": e["fields"], "label": e["label"],
                     "kind": e.get("hallucination_type") or "valid"})  # fmt: skip
    return rows


def _badalova_labels() -> dict[str, dict]:
    """Bib key -> row; the study's label sits in the comment above each entry: % P1 R1 (manual_label: verified)."""
    import re

    rows, label = {}, None
    for line in (DATA / "badalova_mayr.bib").read_text(encoding="utf-8").splitlines():
        m = re.match(r"% (P\d+) (R\d+) \(manual_label: (\w+)\)", line)
        if m:
            label = (m[1] + m[2], m[3])
            continue
        m = re.match(r"@\w+\{(\w+),", line)
        if m and label:
            rows[m[1]] = {"id": label[0], "label": "HALLUCINATED" if label[1] == "problematic" else "VALID",
                          "kind": label[1]}  # fmt: skip
            label = None
    return rows


def _bib_value(v: str) -> str:
    """The value as HALLMARK gives it, kept as LaTeX when its braces balance (accents such as {\\v{Z}})."""
    v = str(v)
    depth = 0
    for c in v:
        depth += {"{": 1, "}": -1}.get(c, 0)
        if depth < 0:
            break
    return v if depth == 0 else v.replace("{", "").replace("}", "")


def build(set_name: str, sample: int | None, seed: int) -> tuple[Path, dict[str, dict]]:
    """Write the set as the file a user would check, and return label -> row."""
    work = DATA / "work"
    work.mkdir(parents=True, exist_ok=True)
    if set_name == "gptzero":
        rows = _gptzero_rows()
        path = work / "gptzero.txt"
        path.write_text("\n".join(f"[{i}] {r['text']}" for i, r in enumerate(rows, 1)) + "\n", encoding="utf-8")
        return path, {f"[{i}]": r for i, r in enumerate(rows, 1)}
    if set_name == "badalova":
        return DATA / "badalova_mayr.bib", _badalova_labels()
    split = {"hallmark-dev": "dev_public", "hallmark-test": "test_public"}[set_name]
    rows = _hallmark_rows(split)
    if sample and sample < len(rows):  # stratified: the same share of VALID and of each kind of invention
        rng = random.Random(seed)
        by_kind: dict[str, list] = {}
        for r in rows:
            by_kind.setdefault(r["kind"], []).append(r)
        picked = []
        for k in sorted(by_kind):
            group = by_kind[k]
            picked += rng.sample(group, max(1, round(sample * len(group) / len(rows))))
        rows = picked
    entries = []
    for i, r in enumerate(rows):
        fields = "".join(f"  {k} = {{{_bib_value(v)}}},\n" for k, v in r["fields"].items())
        entries.append(f"@{r['type']}{{h{i},\n{fields}}}\n")
    path = work / f"{set_name}{'-' + str(sample) if sample else ''}.bib"
    path.write_text("\n".join(entries), encoding="utf-8")
    return path, {f"h{i}": r for i, r in enumerate(rows)}


# ------------------------------------------------------------------ run


def run_real(args: argparse.Namespace) -> None:
    """Every flag on the bibliographies of real accepted papers (eval/.data/references/real/<arXiv version>/), for
    reading by hand: these references were not invented, so each flag is a real error in the paper or a false alarm."""
    settings = settings_from()
    settings.retractions = False
    settings.related = False
    client = HttpClient(contact=settings.contact, cache_dir=CACHE)
    out, total = [], 0
    for paper in sorted((DATA / "real").iterdir()):
        if not paper.is_dir() or not any(paper.rglob("*.bib")):
            continue
        doc = load(paper)
        refs = references_for(doc)
        rep = run_pipeline(refs, settings, client.get, workers=args.workers)
        total += sum(1 for r in rep.results if r.status != "skipped")
        for f in findings_from_results(rep.results, doc.name):
            if f.severity.value in FLAG and f.location.where != "references":
                out.append({"paper": paper.name, "where": f.location.where, "rule": f.rule_id, "message": f.message,
                            "snippet": f.snippet})  # fmt: skip
        print(f"{paper.name}: {len(refs)} references", file=sys.stderr)
    RUNS.mkdir(exist_ok=True)
    payload = {"set": "real", "checked": total, "run": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "flags": out}
    (RUNS / "real.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"real: {total} references checked, {len(out)} flagged")


def run(args: argparse.Namespace) -> None:
    if args.set == "real":
        return run_real(args)
    path, labels = build(args.set, args.sample, args.seed)
    doc = load(path)
    refs = references_for(doc)
    settings = settings_from()
    settings.retractions = False
    settings.related = False
    client = HttpClient(contact=settings.contact, cache_dir=CACHE)
    t0 = time.time()

    def progress(p):
        if p.i % 25 == 0:
            print(f"  {p.i}/{p.n} ({time.time() - t0:.0f}s, {client.requests_sent} requests)", file=sys.stderr)

    rep = run_pipeline(refs, settings, client.get, progress, args.workers)
    findings = findings_from_results(rep.results, doc.name)
    by_where: dict[str, list] = {}
    for f in findings:
        by_where.setdefault(f.location.where or "", []).append(f)
    out = []
    for r in rep.results:
        row = labels.get(r.ref.label)
        if row is None:
            continue
        fs = by_where.get(r.ref.location.where or "", [])
        out.append({
            "id": row["id"], "label": row["label"], "kind": row["kind"], "status": r.status,
            "flagged": any(f.severity.value in FLAG for f in fs),
            "findings": [[f.rule_id, f.severity.value] for f in fs] if args.set == "gptzero"
            else [[f.rule_id, f.severity.value, f.message] for f in fs],
            "failed": r.failed,
        })  # fmt: skip
    RUNS.mkdir(exist_ok=True)
    name = f"{args.set}{'-' + str(args.sample) if args.sample else ''}"
    payload = {"set": args.set, "sample": args.sample, "seed": args.seed, "version": __version__,
               "run": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "seconds": round(time.time() - t0),
               "entries": out}  # fmt: skip
    (RUNS / f"{name}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(summary(payload))


def summary(payload: dict) -> str:
    rows = payload["entries"]
    bad = [r for r in rows if r["label"] == "HALLUCINATED"]
    good = [r for r in rows if r["label"] == "VALID"]
    tp = sum(r["flagged"] for r in bad)
    fp = sum(r["flagged"] for r in good)
    lines = [f"{payload['set']} ({len(rows)} references, run {payload['run']})"]
    lines.append(f"  invented flagged: {tp}/{len(bad)} = {tp / max(1, len(bad)):.1%}")
    if good:
        lines.append(f"  correct flagged (false alarms): {fp}/{len(good)} = {fp / len(good):.1%}")
        lines.append(f"  precision: {tp / max(1, tp + fp):.1%}")
    missed = Counter(r["kind"] for r in bad if not r["flagged"])
    if payload["set"] != "gptzero":
        lines.append("  missed by kind: " + ", ".join(f"{k} {n}" for k, n in missed.most_common()))
    unreached = sum(1 for r in rows if r["failed"])
    if unreached:
        lines.append(f"  {unreached} references had a database that could not be reached")
    return "\n".join(lines)


def report(_: argparse.Namespace) -> None:
    parts = ["# Reference checks on public sets", "", "Generated by `python eval/references.py report`.", ""]
    for p in sorted(RUNS.glob("*.json")):
        payload = json.loads(p.read_text(encoding="utf-8"))
        if payload["set"] == "real":
            continue
        parts += ["```text", summary(payload), "```", ""]
    RESULTS_MD.write_text("\n".join(parts), encoding="utf-8")
    print("\n".join(parts))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fetch").set_defaults(func=fetch)
    r = sub.add_parser("run")
    r.add_argument("set", choices=["gptzero", "hallmark-dev", "hallmark-test", "badalova", "real"])
    r.add_argument("--sample", type=int, default=None, help="check a stratified sample of this many entries")
    r.add_argument("--seed", type=int, default=0)
    r.add_argument("--workers", type=int, default=6, help="references looked up at once (1: one at a time)")
    r.set_defaults(func=run)
    sub.add_parser("report").set_defaults(func=report)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
