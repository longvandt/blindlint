<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/brand/logo-dark.svg">
    <img src="docs/img/brand/logo.svg" alt="blindlint logo" width="96">
  </picture>
</p>

<h1 align="center">blindlint</h1>

<!-- mcp-name: io.github.longvandt/blindlint -->

<p align="center">
  blindlint checks a paper before double-blind submission: references against bibliographic databases, text and
  metadata that reveal the authors, the venue's page and word limits (with a link to the official call), and
  numbers against your result files.
</p>

<p align="center">
  <a href="https://longvandt.github.io/blindlint/"><b>▶ Try it in your browser</b></a> ·
  <a href="#install">Install</a> ·
  <a href="#what-it-does">What it does</a> ·
  <a href="#checking-references">References</a> ·
  <a href="#checks">All checks</a> ·
  <a href="#accuracy">Accuracy</a>
</p>

<p align="center">
  <a href="https://pypi.org/project/blindlint/"><img alt="PyPI version" src="https://img.shields.io/pypi/v/blindlint?color=111111"></a>
  <a href="https://pypistats.org/packages/blindlint"><img alt="PyPI downloads per month" src="https://img.shields.io/pypi/dm/blindlint?color=111111"></a>
  <a href="https://doi.org/10.5281/zenodo.24971019"><img alt="DOI" src="https://zenodo.org/badge/DOI/10.5281/zenodo.24971019.svg"></a>
  <a href="https://github.com/longvandt/blindlint/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/longvandt/blindlint/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-111111">
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-111111"></a>
  <img alt="187 venues" src="https://img.shields.io/badge/venues-187-E63312">
  <a href="https://github.com/longvandt/blindlint/blob/main/docs/INTEGRATIONS.md#ai-assistants-mcp"><img alt="MCP server for AI assistants" src="https://img.shields.io/badge/MCP-AI%20assistants-111111"></a>
  <img alt="Your paper is never uploaded" src="https://img.shields.io/badge/your%20paper-never%20uploaded-E63312">
</p>

<p align="center">
  <img src="docs/img/demo.gif" alt="Demo: drop a paper, references are checked by default, pick a venue, press Check and read while references load, see what reveals the authors, and copy the report" width="820">
</p>

## What it does

blindlint checks procedure, not science: it never judges your ideas, figures or experiments.

### 1. References that exist and are cited right

With `--online` (on by default in the web page), every reference is looked up in Crossref, dblp, Semantic
Scholar, OpenAlex and arXiv; only the reference list is sent. It reports:

- DOIs and arXiv IDs that do not exist or are placeholders (CITE001)
- references no database knows (CITE002)
- invented or missing authors (CITE003, CITE010)
- a wrong year, title or venue (CITE004, CITE011, CITE012)
- dead links (CITE013) and retracted papers (CITE006, CITE007)

Measured ([details](#how-accurate-the-reference-checks-are)):

- GPTZero's list: 143 of 151 invented references flagged (94.7%)
- HALLMARK's test split: 94.0% of invented entries flagged, 3.5% of correct ones
- Badalova & Mayr's 104 hand-checked references: precision 86.1%, recall 93.9%, the fewest false flags among the
  tools compared there

### 2. Anonymity for double-blind review

Measured on 59 papers accepted at ICLR 2025, NeurIPS 2024 and ICML 2024, rebuilt in review mode
([details](#accuracy)); the rest are not measured yet, nor are real submissions.

- Names and affiliations above the abstract (ANON008): found on all 59 camera-ready PDFs, no false alarm on the 59
  anonymous builds
- Acknowledgements and grant numbers (ANON002): 113/113 correct
- Links to your own GitHub or homepage, and to file hosts that log visitors (ANON003): 34/42 correct (81%)
- An author name in the PDF metadata (ANON001), emails (ANON005), "our previous work [12]" (ANON004), a template
  left in camera-ready mode (ANON006), and with `--identity` your names and affiliations anywhere (ANON007)

### 3. Venue rules with a source

- 187 venues, each a small data file: page or word limit, what does not count (references, appendix,
  limitations), required sections, review type, a link to the official call and the date it was checked
  ([list](docs/VENUES.md)).
- 182 checked against the official call on 2026-12-04 and 2026-12-05 (14 through an archived copy, because the page
  blocks automated access); the 5 generic workshop entries are unverified and say so in every output.
- End of the main text found on 59/59 camera-ready PDFs and 58/59 review-mode builds. Total page caps, required
  sections and word limits (PAGE002, PAGE003, WORD001, WORD002) are not measured yet. Calls change every year, so
  check the official page before you rely on a number.

### 4. Numbers that match your result files

- **With `\pfnum{key}{value}`** around printed numbers and your result files (JSON, JSON Lines, CSV, TensorBoard
  events): numbers that drifted from the file, were truncated or rounded twice, or are printed two ways
  ([how](#numbers-that-match-your-results)). Tested on examples, not on real papers, which do not use the macro.
- **No setup**: an abstract number the body reports differently (NUM006), and a table value with fewer decimals
  than its column (NUM007; 17/17 correct on the 59 papers).

Also, mostly experimental: [related work and self-citation](#checking-references),
[math notation and a readiness score](#more-checks).

## Install

```bash
pip install blindlint
```

- Python 3.10 or newer. The only required dependency is `pypdf` (plus `tomli` on Python 3.10).
- No install: the [web page](https://longvandt.github.io/blindlint/) runs the same code in your browser.
- Latest code from `main`: `pip install git+https://github.com/longvandt/blindlint`.
- What changed in each release: [CHANGELOG.md](CHANGELOG.md).
- Your paper is never uploaded, and no AI model is involved: [privacy](#your-paper-stays-private).

Found a wrong finding, or a problem it missed? [Open an issue](https://github.com/longvandt/blindlint/issues/new/choose)
with the rule code and a short quote (replace the names); please never attach your paper.

## Use

```bash
blindlint check paper.pdf --venue iclr --identity "Your Name" --identity "Your University"
blindlint check paper/                     # a LaTeX project folder (finds main.tex)
blindlint check paper.pdf paper/main.tex   # both at once
blindlint check paper.zip                  # a zipped project, e.g. Overleaf's Menu > Download > Source
blindlint check https://github.com/me/paper/tree/main/tex   # a Git repository (or one folder of it)
blindlint check paper.pdf --venue iclr --format markdown --for-ai   # the full report, ready to paste into an AI chat
blindlint check paper/ --online            # also look every cited reference up (ghost citations)
blindlint check refs.bib --online          # or just a .bib file
blindlint check refs.txt --online          # or a reference list pasted as plain text
blindlint mcp                              # an MCP server for Claude, Codex, Gemini CLI, Cursor, VS Code
blindlint notation paper/                  # the notation table: every symbol, its meaning, where it is defined
blindlint venues robotics                  # search the built-in venues (name, alias, full name or field)
blindlint rules                            # every check, with its ID
```

### Example

Output on [`examples/leaky-paper.pdf`](examples/leaky-paper.pdf), a made-up ICLR submission (built by
`python examples/make_demo.py`):

```text
$ blindlint check examples/leaky-paper.pdf --venue iclr
examples/leaky-paper.pdf
  error   ANON001  PDF metadata       PDF metadata Author is "Jane Doe"
                                      hint: In LaTeX, add \hypersetup{pdfauthor={}} and drop the pdfusetitle option, or strip metadata after building, e.g. `exiftool -all:all= paper.pdf`.
  error   ANON005  page 1             Email address: jane.doe@cs.example-state.edu
                                      “…nedoe-lab/sparse-scale. Correspondence: jane.doe@cs.example-state.edu We evaluate sparse attention on long-co…”
                                      hint: Remove author emails from the submission version.
  error   ANON008  page 1             Page 1 seems to list author names and affiliations instead of an anonymous author block
                                      “Jane Doe, John Roe | Example State University”
                                      hint: Compile with the venue's review/anonymous option so the author block reads "Anonymous Authors". If these lines are not names, add ANON008 to ignore.
  error   PAGE001  page 10            Main text runs to page 10 before "Acknowledgments"; ICLR allows 9
                                      hint: 9 pages at submission, 10 at rebuttal and camera-ready. Over-length papers are desk rejected.
  warning ANON003  page 1             Link to the "janedoe-lab" account may reveal who you are: https://github.com/janedoe-lab/sparse-scale
                                      “…on-token contexts. Code is available at https://github.com/janedoe-lab/sparse-scale. Correspondence: jane.doe@cs.example-sta…”
                                      hint: Share code through https://anonymous.4open.science or the supplementary zip. If this is someone else's project, add it to allow_urls in blindlint.toml.
  warning ANON004  page 1             Self-citation in the first person
                                      “…oe Example State University Abstract We extend our previous work [7] on block-sparse attention to millio…”
                                      hint: Refer to your own work in the third person: "Smith et al. [12] showed", not "our previous work [12]".
  warning ANON002  page 10            "Acknowledgments" section in the submission
                                      “…n the Example State University cluster. Acknowledgments This work was supported by the National…”
                                      hint: Remove acknowledgements and grant numbers from the submission version; add them back at camera-ready.
  warning ANON002  page 10            Funding or thanks that may identify the authors
                                      “…ate University cluster. Acknowledgments This work was supported by the National Science Foundation under g…”
                                      hint: Remove acknowledgements and grant numbers from the submission version; add them back at camera-ready.
  warning ANON003  page 10            File-sharing or short link can track reviewers: https://www.dropbox.com/s/x81k/logs.zip
                                      “…ort accuracy and memory use. Full logs: https://www.dropbox.com/s/x81k/logs.zip. Experiments ran on the Example State Un…”
                                      hint: Venues such as ACL and ICLR forbid links that log visitors. Put the files in the supplementary material or use https://anonymous.4open.science.
  readiness 41/100, Not ready. Biggest: ANON001 (-12), ANON005 (-12), ANON008 (-12)

4 error(s), 5 warning(s) in 1 file(s)
tip: add your names and affiliations with --identity or in blindlint.toml to catch them anywhere.
tip: add --online to check that every reference exists (catches invented citations).
```

- Exit status is 1 on errors (`--fail-on warning` to be stricter, `--fail-on never` to only report), so it fits in
  a Makefile or pre-submit script.
- `--format json` gives machine-readable output; `--format markdown` the full report ([more](#readiness-score-and-report)).

### Config file

A `blindlint.toml` next to your paper saves retyping and keeps your name out of CI logs (keep `identity` terms
here, in a private repo, rather than in workflow inputs, since logs show those):

```toml
venue = "acl-long"
identity = ["Jane Doe", "Example University", "janedoe"]
allow_urls = ["github.com/huggingface/transformers"]  # links that are not yours
ignore = []                                            # rule IDs to skip

[numbers]
results = ["results/"]                                 # result files for \pfnum, relative to this file
```

### GitHub Action

Checks the PDF your build produces on every push, with findings as annotations:

```yaml
- uses: longvandt/blindlint@v0.2.2
  with:
    paths: build/paper.pdf
    venue: neurips
    results: results/          # optional: check \pfnum numbers in a .tex against these files
    fail-on: error
    online: true   # optional: also look every reference up
```

### Overleaf, VS Code, Git hooks and AI assistants

- **Overleaf**: a bookmarklet checks the open project in one click, on any plan; Git-enabled projects also work
  as `blindlint check https://www.overleaf.com/project/<id>`.
- **VS Code**: an extension shows findings as you save, on the line they are about.
- **pre-commit**: a hook stops commits that would leak your name or break the page limit.
- **AI assistants**: an MCP server and a Claude Code plugin let Claude, Codex, Gemini CLI, Cursor or Copilot run the
  checks on your paper and help fix what they find.

Setup for each: [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md).

## Web UI

```bash
blindlint ui
```

opens the same page as the [online demo](https://longvandt.github.io/blindlint/) on `http://127.0.0.1:8765`, served
only to your own computer ([privacy](#your-paper-stays-private)).

- **One screen**: five short steps on the left (only the paper is required; reference checking is on by default),
  and the nine checks on the right, each showing whether it will run with what you filled in.
- **Help on click**: **?** next to a step or a check opens a plain-words side panel.
- **Nothing runs until you press Check my paper.** The quick checks show first; while references are looked up, a
  loading card at the end of the report and a small bar at the bottom of the screen show how many are done.
- **Share the report** appears once everything is finished.

<p align="center">
  <img src="docs/img/ui.png" alt="The web page: five short steps on the left, and on the right a grid of the nine checks with their status" width="820">
</p>
<p align="center">
  <img src="docs/img/ui-guide.png" alt="After clicking ? next to 'About you': a side panel explains what to type, gives an example, and lists the checks it turns on" width="820">
</p>

Prefer a video? [Watch the 35-second walkthrough with sound (MP4)](docs/img/demo.mp4).

### Host the web page yourself

The page is the same Python package running in [Pyodide](https://pyodide.org). Build it with

```bash
python -m blindlint.web site/   # writes site/index.html and site/py.zip
```

and serve `site/` from any static host; `.github/workflows/pages.yml` publishes it to GitHub Pages on every push
to `main`.

## Checking references

Ghost citations (a paper that was never written, for example one invented by a language model) and miscited
references are easy to miss. `--online` looks each one up:

- **Identifiers**: a placeholder (`arXiv:2401.xxxxx`, `10.xxxx/…`) is reported at once; a DOI must be registered
  and an arXiv ID must exist, each for the cited paper (CITE001).
- **Search**: otherwise the title is searched in Crossref, dblp, Semantic Scholar, OpenAlex and arXiv (a match is
  at least 88% similar); a reference no database knows is CITE002.
- **Compare**: every version found must have the cited authors (CITE003, CITE010), title (CITE011), year within one
  (CITE004) and venue (CITE012). A web page no database knows is fetched: a 404 or 410 is reported (CITE013).
- **Retractions**: found DOIs are checked against Crossref, which includes Retraction Watch, and OpenAlex
  (CITE006 retracted, CITE007 expression of concern).
- **Related work** you may have missed (CITE008, OpenAlex co-citation and coupling: 10.4% of hidden references come
  back in the top 5) and **self-citation** compared with published papers (CITE009, offline).

```text
$ blindlint check refs.bib --online
refs.bib
  error   CITE001  line 26, @article{baddoi}  DOI 10.9999/this.does.not.exist.2020 is not registered anywhere
  warning CITE002  line 14, @inproceedings{fake2024}  Reference not found in Crossref, Semantic Scholar, OpenAlex, arXiv
  warning CITE003  line 20, @article{wrongauthors}  “Deep Residual Learning for Image Recognition” (He et al., 2016, Crossref)
                                      exists, but none of its authors (Kaiming He, Xiangyu Zhang, Shaoqing Ren, Jian Sun) are in this reference
```

- **Inputs**: a LaTeX project (only entries you `\cite`), a `.bib` file, a reference list in a `.txt` file, or a
  PDF's References section (a heuristic; LaTeX source is most precise).
- **Speed**: several references at once, each database at the pace it asks for; answers cached for 30 days, so a
  second run takes seconds. A free `SEMANTIC_SCHOLAR_API_KEY` makes Semantic Scholar's answers reliable.
- **Web page**: on by default. arXiv blocks requests from other websites and dead links are not checked there, so
  the command line checks a little more.
- "Not found" is a reason to look, not proof: very new preprints, books and workshop papers are sometimes in no
  database.

Every step, setting (`contact`, `ignore_refs`, `citation_sources`) and example: [docs/REFERENCES.md](docs/REFERENCES.md).

### How accurate the reference checks are

Measured with [`eval/references.py`](eval/references.py), code frozen before the final runs (one run each,
2026-12-06, cloud machine, no API keys). GPTZero's list and HALLMARK's test split were unseen during development; the nine papers in the last row were
used to fix false alarms, so that row is optimistic.

| Set | Invented references flagged | Correct references flagged |
|---|---|---|
| [GPTZero's list](https://gptzero.me/news/neurips/): 151 invented references found in NeurIPS 2025 papers and [ICLR 2026](https://gptzero.me/news/iclr-2026/) submissions, as printed | 143 (94.7%) | (all invented) |
| [HALLMARK](https://github.com/rpatrik96/hallmark) v1.2.3 test split: 831 BibTeX entries, 14 kinds of invention | 488 of 519 (94.0%) | 11 of 312 (3.5%), as HALLMARK labels them |
| Bibliographies of 9 papers accepted at ICLR, NeurIPS and ICML (494 references checked, every flag read by hand) | (none invented) | 7 flags: 5 real errors in the papers, 2 false alarms |

On [Badalova & Mayr (2026)](https://doi.org/10.5281/zenodo.21457492)'s 104 hand-checked references (71 verified, 33
problematic), next to the five checkers that study ran and [paper-preflight](https://github.com/amos689/paper-preflight)'s
own run (a warning or an error counts as flagged):

| Tool | Flagged | Problematic flagged | Verified flagged | Precision [95% CI] | Recall | False flags per 100 verified | Source of the numbers |
|---|---|---|---|---|---|---|---|
| CheckIfExist | 65 | 31 | 34 | 47.7% [36.0, 59.6] | 93.9% | 47.9 | the study |
| HalluCiteChecker | 38 | 18 | 20 | 47.4% [32.5, 62.7] | 54.5% | 28.2 | the study |
| Hallucinator | 57 | 29 | 28 | 50.9% [38.3, 63.4] | 87.9% | 39.4 | the study |
| HalRef | 77 | 24 | 53 | 31.2% [21.9, 42.2] | 72.7% | 74.6 | the study |
| RefChecker | 68 | 32 | 36 | 47.1% [35.7, 58.8] | **97.0%** | 50.7 | the study |
| paper-preflight 0.1.2 candidate | 40 | 29 | 11 | 72.5% [57.2, 83.9] | 87.9% | 15.5 | [its own run](https://github.com/amos689/paper-preflight/blob/e3c490b97fa1088558b91cf414765c69fb34980a/evals/results/badalova-mayr.md), 2026-10-03 |
| **blindlint** | 36 | 31 | 5 | **86.1% [71.3, 93.9]** | 93.9% | **7.0** | [`badalova.json`](eval/references_runs/badalova.json) |

- At least 4 of HALLMARK's 11 "correct" entries that blindlint flags are real errors (DOIs of other papers, wrong
  venues); they are still counted as false alarms above.
- The Badalova row is after one bug fix found in the first frozen run (recall 81.8% before, same 5 false flags), so
  it is not fully held out. RefChecker catches more problematic references (97.0%), at seven times blindlint's
  false flags.
- Not measured: non-English references, books, and how often databases being down changes the answer.

Every miss and false alarm, the corrected-label numbers, limits and how these numbers stay honest:
[docs/ACCURACY.md](docs/ACCURACY.md#reference-checks-on-public-sets).

## Venues

187 venues across machine learning, NLP, vision, AI, robotics, speech, data mining, IR, databases, systems,
networking, security, software engineering, HCI, graphics, theory, programming languages, multimedia, medical
imaging, bioinformatics, AI and society, economics and computation, and general-science journals:
**[full list](docs/VENUES.md)**.

```bash
blindlint venues                    # all of them, grouped by field
blindlint venues web conference     # search: name, alias, full name or field; typos are fine ("neurps")
blindlint venues --field security   # one field
blindlint check paper.pdf --venue emnlp   # aliases work: emnlp, naacl, arr -> acl; oakland -> sp
```

- **What a venue holds**: see [What it does](#3-venue-rules-with-a-source); required sections include ACL's
  Limitations and the NeurIPS checklist, and each file names the edition its numbers come from.
- **No year in the name** (`iclr2027` and `"ICLR 2027"` also work): each venue holds the latest checked call.
- **May be out of date**: a venue checked more than 12 months ago, or with rules from an earlier year's call, is
  marked so in the report and the web page; `blindlint venues --stale` lists them.
- **Total caps and word counts**: some venues cap the whole PDF (AAAI: 7 pages of content, 9 in total; ICRA: 8
  including references) or count appendices (SIGIR, ICSE); PAGE003 and per-venue settings handle both. Journals
  that count words (Nature: about 4,300 words and a 200-word summary; PNAS: 250-word abstract) are checked by
  WORD001 and WORD002.
- **Workshops and single-blind venues**: workshop entries are generic, since every workshop writes its own call. At
  single-blind venues (VLDB, MobiSys) the anonymity checks are off.
- **How pages are counted**: the main text ends at the first heading, on its own line, that the venue does not count
  (References, Appendix, Limitations, …), and the report names it. Unusual layouts can fool this, so treat a pass
  as a strong hint, not a guarantee.
- **Missing or wrong venue**: a small TOML file to add or fix ([CONTRIBUTING.md](CONTRIBUTING.md#adding-or-fixing-a-venue)).
  For anything else, use `--max-pages N`.
- **For other tools**: the same data as JSON, one file per venue with a JSON Schema: [`venues/`](venues/).

## Numbers that match your results

Experiments keep running while the paper is drafted: the table gets the new numbers and the abstract keeps the
old ones, or 0.9215 is typed as 92.1. blindlint checks each number against the result file it came from.

**1. Define two commands** in your preamble (`blindlint numbers latex` prints them). They change nothing in the
PDF:

```latex
\providecommand{\pfnum}[3][]{#3}
\providecommand{\pfresults}[2][]{}
```

**2. Point at your result files** and **mark the numbers** you print:

```latex
\pfresults{results/main.json}      % paths are relative to the main .tex file; folders work too
\pfresults{results/history.csv}

Our model reaches \pfnum[scale=100]{test.acc}{93.4}\% accuracy and an F1 of \pfnum{test.f1}{0.881}.
```

`\pfnum[options]{key}{value}` prints `value`. blindlint looks `key` up, multiplies by `scale` (`scale=100` when
the file stores 0.934 and the paper prints 93.4), rounds to the printed decimals, and compares: `93.4` must be
what 93.449 rounds to; `93.40` would ask for two decimals. Options: `scale=100` (or `percent`) and `tol=0.05` for
an extra absolute tolerance.

**3. Run the check** as usual; CI fails when the paper drifts from the results:

```text
$ blindlint check examples/numbers/main.tex
examples/numbers/main.tex
  error   NUM001  line 18            test.f1: the paper says 0.89, but results/main.json has 0.8812, which rounds to 0.88
  error   NUM001  line 21            test.acc: the paper says 93.6, but results/main.json has 0.93449 × 100 = 93.449, which rounds to 93.4
  warning NUM006  line 14            The abstract says 93.5%, but the paper reports 93.42 (which rounds to 93.4) and never 93.5%
  warning NUM004  line 21            test.acc is printed as 93.6 here but as 93.4 at main.tex line 18
  warning NUM003  line 30            roberta.acc: 92.1 cuts off 92.15 instead of rounding it to 92.2
  warning NUM005  line 31            Table has 2 number(s) not traced to a result file: 93.42, 88.12
```

(Snippets and hints trimmed. The project is in [`examples/numbers/`](examples/numbers/).)


- **Result files**: JSON (also W&B summaries), JSON Lines, CSV/TSV (W&B and TensorBoard exports, your own tables)
  and TensorBoard event files, read without TensorFlow. `blindlint numbers keys results/` shows the keys it reads.
- **Without any setup**: NUM006 (abstract vs body) and NUM007 (a table value with fewer decimals than its column)
  run on every paper.

Key formats, the config file and both setup-free checks: [docs/NUMBERS.md](docs/NUMBERS.md).

## More checks

These run too, but are further from the main job; most are experimental ([Checks](#checks)). Related work and
self-citation are under [Checking references](#checking-references).

### Math notation

The notation checks (NOT…) read LaTeX, following `\input` and `\include` and expanding your macros; for a PDF only
NOT003 and NOT004 run. They also build a notation table: every symbol, its meaning (a phrase cut from your text)
and where it is defined. In the web UI, drop a `.zip` of your LaTeX project.

```bash
blindlint notation thesis/ --format latex -o notation.tex   # a longtable to \input into your thesis
blindlint notation paper/ --format markdown --all          # also list symbols nobody defines
blindlint notation paper/ --sort appearance --format csv   # in reading order, for a spreadsheet
```

What counts as a definition or a use: [docs/NOTATION.md](docs/NOTATION.md).

### Readiness score and report

Every check ends with a readiness score from 0 to 100: how close the paper is to submittable and which fixes
matter most. Plain arithmetic, not a model, with every lost point listed:

| Each rule that finds problems | Points off |
|---|---|
| error | 12, plus 4 for each repeat of the same rule, at most 24 |
| warning | 3, plus 1 for each repeat, at most 6 |
| note | 0 |

- Any error means **Not ready**, since errors can get a paper desk-rejected (names on page 1, too many pages). With
  no errors, 90+ is **Ready to submit** and 75+ is **Almost ready**.
- Repeats cost less, since ten leaked e-mails are one thing to fix.
- The score covers only what was checked, and the report says what was not: page limits without a venue, notation
  for a PDF instead of LaTeX, the whole-paper name search without `--identity`.
- **Web UI**: the whole report (score, the rules that cost points, what was and was not checked, every finding with
  its fix). When every check is done, a **Share the report** card offers **Copy for AI** (Markdown with a short
  request in front, "help me fix these, biggest first, say if one is a false alarm", to paste into ChatGPT, Claude
  or Gemini), **Copy as Markdown** and **Download .md**.
- **Command line**: `--format markdown` prints the same report (`--for-ai` adds the request) and `--report
  report.md` also writes it to a file. `--format json` adds the score under `"readiness"`; `--no-score` hides the
  score line.

<img src="docs/img/report.png" alt="Report on the web page for the demo paper: score 37 of 100, Not ready, the rules that lowered it, and what was and was not checked" width="600">

## Checks

"Measured" is the share of findings correct when read by hand on the 59-paper set under [Accuracy](#accuracy)
(or its notation counterpart), with the number read; small samples such as 2/2 say little. **Experimental** means
the rule passes its tests but how often it is wrong on real papers is unknown.

| ID | | What it catches | Measured |
|---|---|---|---|
| ANON001 | error | Author name in the PDF metadata or XMP (hyperref's `pdfusetitle` does this) | 0 false alarms on 59 anonymous builds |
| ANON002 | warning | Acknowledgements or funding sections, "supported by…", grant numbers, "we thank…" | 113/113 correct |
| ANON003 | warning | Links to your GitHub/GitLab/Hugging Face account, personal pages, or file hosts that log visitors (Dropbox, Google Drive), including links hidden behind `\href` text | 34/42 correct (81%) |
| ANON004 | warning | First-person self-citation: "our previous work [12]", "we previously proposed X [3]", "this builds on our prior work" | experimental (0 findings) |
| ANON005 | error | Email addresses, including `{alice,bob}@lab.org` | experimental (1 finding) |
| ANON006 | error | LaTeX template in final/preprint mode: `[final]{neurips_2026}`, `\iclrfinalcopy`, `[accepted]{icml2027}` | experimental |
| ANON007 | error | Your own names, affiliations or handles anywhere: text, links, metadata | experimental |
| ANON008 | error | Author names or affiliations printed above the abstract on page 1, found without any `--identity` terms | found 59/59, 0/59 false alarms |
| PAGE001 | error | Main text over the venue's page limit | end of text found 117/118 |
| PAGE002 | per venue | Required sections missing, such as "Limitations" for ACL Rolling Review | experimental |
| PAGE003 | error | Whole PDF over the venue's total page cap, references included (AAAI, IJCAI, ICRA, S&P, …) | experimental |
| WORD001 | error | Main text over the venue's word limit (Nature, Nature Communications, PNAS, CHI, DIS); a PDF up to 10% over is a warning, since captions and equations are counted | experimental |
| WORD002 | error | Abstract over the venue's word limit (Nature 200, PNAS 250, CHI 150, PAKDD 200, …) | experimental |
| NUM001 | error | A number marked with `\pfnum` that does not match its result file at the printed precision | experimental |
| NUM002 | error | A `\pfnum` key that no result file has (with a "did you mean"), or that two files share | experimental |
| NUM003 | warning | A number truncated (92.15 → 92.1) or rounded twice (93.449 → 93.45 → 93.5) | experimental |
| NUM004 | warning | The same `\pfnum` key printed as two different numbers, so one of them is stale | experimental |
| NUM005 | warning | Decimal numbers in a table that are not traced to a result file (once you use `\pfnum`) | experimental |
| NUM006 | warning | A number in the abstract that the paper only reports in a slightly different form (93.5 vs 93.42) | experimental (0 warnings on 59) |
| NUM007 | warning | A table column where one value has fewer decimals than the rest (48.8 among 60.61, 54.51) | 17/17 correct |
| NUM008 | error | A result file that is missing or unreadable, or a malformed `\pfnum` | experimental |
| NOT001 | warning | A symbol used paragraphs before the sentence that introduces it ("let $x$ denote…" comes later) | 63% of 67 |
| NOT002 | note | Symbols used but never introduced, listed in one note (standard ones like `\mathbb{R}`, `\mathbb{E}`, `O(·)` are skipped) | experimental |
| NOT003 | warning | One symbol, two meanings: "$d$ denotes the dimension" and later "$d$ denotes the distance" | 50% of 8 |
| NOT004 | warning | One meaning, two symbols: the learning rate is $\eta$ in one section and $\alpha$ in another | 2/2 correct |
| NOT005 | warning | One letter in two bold styles (`\mathbf{x}` upright, `\bm{x}` italic) or one operator in two fonts (`\mathrm{softmax}` and italic *softmax*) | 91% of 23 |
| NOT006 | warning | Transpose written two ways (`^\top` and `^T`); `\epsilon` and `\varepsilon` both used (note) | 5/5 correct |
| NOT007 | warning | A notation macro redefined in the middle of the document, e.g. chapters of a thesis with their own `\renewcommand{\vx}` | experimental (0 findings) |
| NOT008 | warning | `\mathbf{\theta}`, which prints a normal θ: `\mathbf` does nothing to lowercase Greek letters | 4/4 correct |
| CITE001 | error | A DOI or arXiv ID that does not exist, belongs to a different paper, or is a placeholder (`arXiv:2401.xxxxx`, `example.com`) (`--online`) | measured |
| CITE002 | warning | A reference no database knows (`--online`; a note only for books, theses and reports) | measured |
| CITE003 | warning | A real title cited with authors who are not on it: all of them, or invented co-authors next to real ones (`--online`) | measured, see [Accuracy](#how-accurate-the-reference-checks-are) |
| CITE004 | warning | Title and authors match, but the year is off by more than one from every version; an error for a year after next year (`--online`) | measured |
| CITE005 | note | Summary: how many references were checked and verified (`--online`) | experimental |
| CITE006 | error | A cited paper was retracted, withdrawn or removed (Crossref and Retraction Watch; `--online`) | experimental |
| CITE007 | warning | A cited paper carries an expression of concern (`--online`) | experimental |
| CITE008 | note | Related work you may have missed: papers that many of your references cite, or that cite many of them (OpenAlex; `--online`; shown without `--show-info`) | experimental (recall measured) |
| CITE009 | warning | Self-citation well above published papers (names from `identity`; a note when within the usual range) | experimental |
| CITE010 | warning | A BibTeX entry that leaves out some of the paper's authors without `and others` (`--online`) | measured |
| CITE011 | warning | A BibTeX title that no version of the paper has, while the authors match (`--online`) | measured |
| CITE012 | warning | A venue the paper did not appear at, or a venue for a paper only found as a preprint (`--online`) | measured |
| CITE013 | warning | A web page, repository or dataset no database knows, whose link answers 404 (`--online`, command line only) | measured |

## Accuracy

59 papers accepted at ICLR 2025, NeurIPS 2024 and ICML 2024, each checked twice: the camera-ready PDF from arXiv
(authors shown) and the same LaTeX source rebuilt in review mode. Every finding on the review-mode builds was
labelled by hand. The numbers are precision, not leak rates: camera-ready sources often gained acknowledgements and
code links after acceptance. The notation checks were measured on the same papers plus three PhD theses.

- Per-rule results are in the "Measured" column of [Checks](#checks).
- Tables, method and how to rerun: [docs/ACCURACY.md](docs/ACCURACY.md).
- Reference checks: [How accurate the reference checks are](#how-accurate-the-reference-checks-are).
- Real anonymous OpenReview submissions are not measured yet ([`eval/openreview_scan.py`](eval/openreview_scan.py)).

## Your paper stays private

- **No AI model.** Hand-written rules run on your own computer. Your paper is never sent to ChatGPT, Claude, Gemini
  or any other LLM, and the same paper always gets the same findings (the online reference lookup aside). "Copy for
  AI" only puts the report on your clipboard.
- **Offline by default.** Without `--online`, every check works offline (after `pip install`, or once the web page
  has loaded), except a link you give it on purpose, such as a Git repository or a PDF URL.
- **The web page uploads nothing.** Static files on GitHub Pages run the same Python package in your tab with
  [Pyodide](https://pyodide.org); your file stays in the tab's memory, and the Network tab shows no request carrying
  it. No server, account, analytics, telemetry or cookies; the page downloads only itself and the Pyodide runtime
  (jsDelivr CDN).
- **Reference checks send only the reference list** (authors, title, year, venue, DOIs, arXiv IDs) to Crossref,
  DBLP, Semantic Scholar, OpenAlex and arXiv, with a user agent naming only this tool. Never the abstract, body,
  figures or your names; an e-mail only if you set `contact`. Off by default in the command line, on by default in
  the web page.
- **Your names stay on your device.** Names typed in the web page stay in your browser's local storage and are never
  sent, not even with `--online`.
- **Local app and MCP server.** `blindlint ui` listens only on `127.0.0.1` and deletes the temporary copy after one
  check; the command line reads your files in place. `blindlint mcp` returns only the report (findings with short
  snippets) to the assistant that asked; what the assistant does next is up to it and your settings.
- **Check it yourself.** MIT-licensed, about 10,000 lines of plain Python. Read [`ui.py`](src/blindlint/ui.py) and
  the [network code](src/blindlint/citations/http.py), or [host the web page yourself](#host-the-web-page-yourself)
  with your own copy of Pyodide (`--pyodide-url`).

**How a check runs.** A PDF is read with [`pypdf`](https://pypdf.readthedocs.io) (text, links, metadata); LaTeX is
read as source, following `\input`/`\include` and expanding your macros. Layout rules find the author block,
references, appendix and acknowledgements, so the page count covers only the main text. Each check is a small
function with an ID in [`src/blindlint/rules/`](src/blindlint/rules/); venue rules come from one data file per
venue ([`venues/data/`](src/blindlint/venues/data/)); the score is plain arithmetic
([table](#readiness-score-and-report)).

## Roadmap

- **numbers**: next, claims such as "improves by 2.3 points" checked against the two
  numbers they come from, and a mode that writes `\pfnum` around existing table numbers for you.
- **citations**: next, page-range checks against dblp (venue checks shipped as CITE012).
- **accuracy**: results on real OpenReview submissions, and a test set with ACL and CVPR templates.

Design notes and prior art: [docs/DESIGN.md](docs/DESIGN.md). New rules plug in through an entry point, so
modules can live in separate packages.

## Contributing

```bash
pip install -e ".[dev]"
pytest
```

The most useful thing to send is a bug report with a false positive or a missed leak, ideally with a minimal
LaTeX snippet or one-page PDF. [CONTRIBUTING.md](CONTRIBUTING.md) covers pull requests, adding a venue and writing
a rule.

## Citing

If blindlint helped your research, please cite it: GitHub's "Cite this repository" button gives APA and BibTeX
from [CITATION.cff](CITATION.cff). The DOI [10.5281/zenodo.24971019](https://doi.org/10.5281/zenodo.24971019)
covers all versions; each release also has its own DOI on Zenodo.

## License

[MIT](LICENSE)
