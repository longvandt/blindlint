<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/brand/logo-dark.svg">
    <img src="docs/img/brand/logo.svg" alt="blindlint logo" width="96">
  </picture>
</p>

<h1 align="center">blindlint</h1>

<p align="center">
  blindlint checks a paper before double-blind submission: it finds text and metadata that reveal the authors,
  applies the venue's page and word limits with a link to the official call, and checks the numbers in the paper
  against your result files.
</p>

<p align="center">
  <a href="https://longvandt.github.io/blindlint/"><b>▶ Try it in your browser</b></a> ·
  <a href="#install">Install</a> ·
  <a href="#what-it-does">What it does</a> ·
  <a href="#checks">All checks</a> ·
  <a href="#accuracy">Accuracy</a>
</p>

<p align="center">
  <a href="https://github.com/longvandt/blindlint/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/longvandt/blindlint/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-111111">
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-111111"></a>
  <img alt="187 venues" src="https://img.shields.io/badge/venues-187-E63312">
  <img alt="Runs offline" src="https://img.shields.io/badge/your%20PDF-never%20uploaded-E63312">
</p>

<p align="center">
  <img src="docs/img/demo.gif" alt="Demo: drop a paper, pick a venue, see what reveals the authors, and get a fix for every problem" width="820">
</p>

## What it does

### 1. Anonymity for double-blind review

It looks for what gives the authors away: names and affiliations above the abstract (ANON008), an author name in
the PDF metadata (ANON001), emails (ANON005), acknowledgements and grant numbers (ANON002), links to your own
GitHub or homepage and to file hosts that log visitors (ANON003), "our previous work [12]" (ANON004), a template
left in camera-ready mode (ANON006), and, if you list them with `--identity`, your names and affiliations anywhere
in the paper (ANON007).

Measured on 59 papers accepted at ICLR 2025, NeurIPS 2024 and ICML 2024, with their LaTeX source rebuilt in review
mode ([details](#accuracy)): ANON008 found the author block on all 59 camera-ready PDFs and raised no false alarm
on the 59 anonymous builds; 113 of 113 ANON002 findings and 34 of 42 ANON003 findings (81%) were correct. ANON004
to ANON007 are not measured yet. None of this has been measured on real submissions yet;
[`eval/openreview_scan.py`](eval/openreview_scan.py) is the script for that.

### 2. Venue rules with a source

187 venues, each a small data file with the page or word limit, what does not count (references, appendix,
limitations), required sections, the review type, a link to the official call and the date someone checked it
([list](docs/VENUES.md)). 182 were checked against the official call, 14 of them through an archived copy because
the page blocks automated access; the 5 generic workshop entries are unverified and say so in every output. The
web page links the call next to the venue you pick, and `blindlint venues iclr` prints it.

Finding the end of the main text was measured on the same 59 papers: found on 59 of 59 camera-ready PDFs and 58 of
59 review-mode builds. Total page caps, required sections and word limits (PAGE002, PAGE003, WORD001, WORD002) are
not measured yet. Calls change every year, so check the official page before you rely on a number.

### 3. Numbers that match your result files

Mark the numbers you print with `\pfnum{key}{value}` and point at your result files (JSON, JSON Lines, CSV,
TensorBoard events). blindlint reports numbers that drifted from the file, were truncated or rounded twice, or are
printed two ways ([how](#numbers-that-match-your-results)). Two checks need no setup: a number in the abstract that
the body reports differently (NUM006), and a table value with fewer decimals than its column (NUM007; 17 of 17
correct on the 59 papers). The `\pfnum` checks are tested on examples but not measured on real papers, since
published papers do not use the macro.

It checks procedure, not science: it never judges your ideas, figures or experiments. It also checks notation,
references and self-citation and gives a readiness score; those are under [More checks](#more-checks), and most of
them are experimental.

## Install

```bash
pip install blindlint
blindlint check paper.pdf --venue iclr                 # a PDF
blindlint check paper/ --venue iclr --identity "Your Name"   # a LaTeX project, also searched for your name
```

Python 3.10 or newer; the only required dependency is `pypdf` (plus `tomli` on Python 3.10). Or skip the install and use the
[web page](https://longvandt.github.io/blindlint/), which runs the same code in your browser. For the latest code from
`main`: `pip install git+https://github.com/longvandt/blindlint`. What changed in each release:
[CHANGELOG.md](CHANGELOG.md).

Found a wrong finding, or a problem it missed? [Open an issue](https://github.com/longvandt/blindlint/issues/new/choose)
with the rule code and a short quote (replace the names); please never attach your paper.

## Your paper stays private

An unpublished paper is the last thing you want to leak, so blindlint is built to never see the network
unless you ask it to.

| Your worry | What actually happens |
|---|---|
| "The web page uploads my PDF." | It doesn't. The [web page](https://longvandt.github.io/blindlint/) is static files on GitHub Pages. The checker is the same Python package, running inside your browser tab with [Pyodide](https://pyodide.org). Your file is read in the tab's memory and never sent anywhere. Open your browser's Network tab and watch: no request carries your paper. |
| "The tool phones home." | There is no server, no account, no analytics, no telemetry and no cookies. The only things the page downloads are itself and the Pyodide runtime from the jsDelivr CDN. |
| "The local app sends my file somewhere." | `blindlint ui` listens only on `127.0.0.1` (your own computer), writes the file to a temporary file for the length of one check and deletes it right after. The command line reads your files in place. |
| "It needs the internet." | Without `--online`, nothing goes over the network: every check works offline (after `pip install`, or once the web page has loaded). The only exception is a link you give it on purpose, such as a Git repository or a PDF URL, which it downloads from there. |
| "What about the reference checks?" | They are **off by default**. With `--online` (or "Check my references online" in step 5 of the web page), only your **reference list** is looked up: each entry's text (authors, title, year, venue), DOIs and arXiv IDs, sent to Crossref, DBLP, Semantic Scholar, OpenAlex and arXiv. Never the abstract, the body, the figures or your names. Answers are cached on your disk for a month so the same reference is not asked twice. An e-mail is added to these requests only if you set `contact` in `blindlint.toml`. |
| "It remembers my name." | Names you type in the web page are kept only in your own browser's local storage, so you don't retype them. They are used to search your paper on your device and are never sent, not even with `--online`. |
| "I can't verify any of this." | It's MIT-licensed open source, about 10,000 lines of plain Python whose only dependency is `pypdf`. Read [`ui.py`](src/blindlint/ui.py), the [network code](src/blindlint/citations/http.py), or [host the web page yourself](#in-browser-demo) on your lab's server, including your own copy of Pyodide (`--pyodide-url`). |

## How it works

**No AI model is involved anywhere.** blindlint is a linter, like the spell checker in your editor: plain
rules written by hand, run on your own computer. Your paper is never sent to ChatGPT, Claude, Gemini or any other
LLM, and the same paper always gets the same findings (the optional online reference lookup aside).

1. **Read the paper.** A PDF is read with [`pypdf`](https://pypdf.readthedocs.io): the text of each page, the
   links, and the metadata fields such as Author. A LaTeX project is read as source, following `\input` and
   `\include` and expanding your own macros.
2. **Find the parts.** Simple layout rules find the author block above the abstract, the start of the references
   and appendix, and the acknowledgements, so the page count covers only the main text.
3. **Run the rules.** Each check is a small, readable function with patterns and thresholds: an email pattern,
   a list of file-sharing hosts, "our previous work [12]", two macros for one bold letter, a number in a table
   compared with the value in your result file. Every rule has an ID ([list](#checks)) and its source is in
   [`src/blindlint/rules/`](src/blindlint/rules/).
4. **Apply the venue's rules.** Page limits, page caps, required sections and review type come from one small
   data file per venue ([`venues/data/`](src/blindlint/venues/data/)), each with a link to the official call.
5. **Score and report.** The readiness score is plain arithmetic on the findings (see
   [the table](#readiness-score-and-report)). Every finding comes with the page, the quoted text and a fix.

The only optional network step is the reference lookup (`--online`), which asks public bibliographic databases
whether each cited paper exists, was retracted, or is often cited alongside yours (see the
[privacy table](#your-paper-stays-private) for exactly what is sent).

"Copy for AI" in the web page does not send anything either: it puts the report on your clipboard, and you decide
whether to paste it into a chat.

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
blindlint notation paper/                  # the notation table: every symbol, its meaning, where it is defined
blindlint venues robotics                  # search the built-in venues (name, alias, full name or field)
blindlint rules                            # every check, with its ID
```

### In Overleaf, VS Code and Git hooks

- **Overleaf**: a bookmarklet checks the open project in one click, on any plan; Git-enabled projects also work as
  `blindlint check https://www.overleaf.com/project/<id>`.
- **VS Code**: an extension shows findings as you save, on the line they are about.
- **pre-commit**: a hook stops commits that would leak your name or break the page limit.

Setup for each: [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md).

### Web UI

Prefer clicking to typing? Run

```bash
blindlint ui
```

Your browser opens a page on `http://127.0.0.1:8765`, the same page as the [online demo](https://longvandt.github.io/blindlint/).
The server only listens on your own computer, and the file is deleted as soon as it has been checked.

Everything fits on one screen: five short steps on the left (only the paper is required) and the nine checks on
the right, each showing whether it will run with what you have filled in. Click **?** next to a step, or click a
check, and a side panel explains it in plain words.

<p align="center">
  <img src="docs/img/ui.png" alt="The web page: five short steps on the left, and on the right a grid of the nine checks with their status" width="820">
</p>
<p align="center">
  <img src="docs/img/ui-guide.png" alt="After clicking ? next to step 3 'About you': a side panel explains what to type, gives an example, and lists the checks it turns on" width="820">
</p>

Prefer a video? [Watch the 30-second walkthrough with sound (MP4)](docs/img/demo.mp4).

### Example

Here is the output on [`examples/leaky-paper.pdf`](examples/leaky-paper.pdf), a made-up ICLR submission
(build it with `python examples/make_demo.py`):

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

Exit status is 1 when errors are found (`--fail-on warning` to be stricter, `--fail-on never` to only report),
so it fits in a Makefile or a pre-submit script. `--format json` gives machine-readable output.

## Numbers that match your results

A paper goes through many drafts while experiments keep running. Somewhere along the way the table gets the new
numbers and the abstract keeps the old ones, or 0.9215 is typed as 92.1. blindlint can check every number against
the result file it came from.

**1. Define two commands** in your preamble (`blindlint numbers latex` prints them). They print nothing extra, so
the PDF looks exactly the same:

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

`\pfnum[options]{key}{value}` prints `value`. blindlint looks `key` up, multiplies by `scale` (use `scale=100`
when the file stores 0.934 and the paper prints 93.4), rounds to the number of decimals you printed, and compares.
`93.4` must be what 93.449 rounds to; `93.40` would ask for two decimals. Options: `scale=100` (or `percent`) and
`tol=0.05` for an extra absolute tolerance.

**3. Run the check** as usual. Exit status is 1 on errors, so CI fails when the paper drifts from the results:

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

### Result files and keys

| File | Keys |
|---|---|
| JSON, e.g. `results.json` or W&B `wandb-summary.json` | nested objects become dotted keys: `{"test": {"acc": 0.93}}` → `results.test.acc`. Lists of objects with a `name`, `id`, `model`, `method` or `run` field are keyed by it: `results.baselines.bert.acc` |
| JSON Lines (`.jsonl`), one record per step | `loss` is the last value; `loss.max`, `loss.min`, `loss.first`, `loss.last` |
| CSV/TSV with a `step` or `epoch` column (W&B history export) | same as JSON Lines, per column: `history.val/acc.max` |
| TensorBoard "Download CSV" (`Wall time,Step,Value`) | the file name is the key: `run1`, `run1.max` |
| other CSV tables (W&B runs export, your own tables) | `<first column or Name>.<column>`: `runs.ours.acc` |
| two-column CSV `key,value` | the key as written |
| TensorBoard event files (`events.out.tfevents.*`), read without TensorFlow | each scalar tag: `seed1.eval/acc`, `seed1.eval/acc.max`; the prefix is the run folder |

Every file's keys start with its name (`results.json` → `results.`). You can leave the prefix out when the rest of
the key is unique, so `\pfnum{test.acc}{…}` works as long as only one file has `test.acc`, and a unique ending
such as `bert.acc` also works. To see what blindlint reads:

```bash
blindlint numbers keys results/ --grep acc
```

Result files can also come from the command line (`--results runs/`) or the config file, which is handy in CI:

```toml
[numbers]
results = ["results/main.json", { path = "runs/", prefix = "runs" }]
tolerance = 0.0          # extra absolute tolerance on top of rounding
require_tables = false   # true: flag untraced table numbers even in a paper without \pfnum
```

In the web UI, drop the `.tex` file and add the result files in the "Result files" field; `\pfresults` paths are
matched by file name.

### Without any setup

Two checks run on every paper. NUM006 compares numbers in the abstract with the rest of the paper (PDF or LaTeX)
and warns when the abstract has, say, 93.5 and the body only has 93.42. It ignores relative claims such as "by 2.3
points" or "4.7x faster", and numbers with fewer than three digits. NUM007 looks at LaTeX tables and warns when a
column of two-decimal numbers has one with a single decimal, which is usually a dropped trailing zero or a number
copied from another table. Header rows and hyperparameter tables are skipped.

On the 59 papers from the [accuracy test](#accuracy), NUM006 found 15 numbers worth checking in the abstracts,
matched all of them in the body, and raised no warnings. NUM007 raised 17 warnings in 10 of the 59 LaTeX sources;
each one, read by hand, is a real mixed-precision value such as 48.8 in a column of 60.61, 54.51, 28.83.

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

Each venue records its page limit, whether review is double-blind, sections that must be present (ACL's
Limitations, the NeurIPS checklist), the edition the numbers come from, a link to the official call and the date
someone checked it. 182 were checked against the official page (on 2026-12-04 and 2026-12-05; 14 through an
archived copy); the 5 generic workshop entries are marked **unverified** in every output until someone checks them. Venues are named without a year (`iclr2027` and `"ICLR 2027"` also
work), and each holds the latest call that was checked. Calls change every year, so read the official page before
you rely on a number. A venue last checked more than 12 months ago, or whose rules come from an earlier year's
call, is marked **may be out of date** in the report and the web page; `blindlint venues --stale` lists them. A
venue that is missing or out of date is a small TOML file to add or fix:
[CONTRIBUTING.md](CONTRIBUTING.md#adding-or-fixing-a-venue). For anything else, use `--max-pages N`.

The same data is published as JSON for other tools, one file per venue with a JSON Schema:
[`venues/`](venues/).

Some venues cap the whole PDF (AAAI: 7 pages of content, 9 in total; ICRA: 8 including references) or count
appendices toward the limit (SIGIR, ICSE); PAGE003 and the per-venue settings handle both. Journals that count
words instead of pages (Nature: about 4,300 words and a 200-word summary; PNAS: 250-word abstract) are checked by
WORD001 and WORD002. Workshop entries are generic, because every workshop writes its own call. At a single-blind
venue (VLDB, MobiSys) the anonymity checks are switched off.

How pages are counted: the main text ends at the first heading, on its own line, that the venue does not count
(References, Appendix, Limitations, …). The report names the heading it used. Unusual layouts can fool it, so
treat a pass as a strong hint rather than a guarantee.

## Config file

Put a `blindlint.toml` next to your paper so you do not repeat yourself (and so your name stays out of CI logs):

```toml
venue = "acl-long"
identity = ["Jane Doe", "Example University", "janedoe"]
allow_urls = ["github.com/huggingface/transformers"]  # links that are not yours
ignore = []                                            # rule IDs to skip

[numbers]
results = ["results/"]                                 # result files for \pfnum, relative to this file
```

## GitHub Action

Check the PDF your LaTeX build produces on every push, with findings shown as annotations:

```yaml
- uses: longvandt/blindlint@v0.1.0
  with:
    paths: build/paper.pdf
    venue: neurips
    results: results/          # optional: check \pfnum numbers in a .tex against these files
    fail-on: error
    online: true   # optional: also look every reference up
```

## Checks

"Measured" is the share of findings that were correct when read by hand, on the 59-paper set described under
[Accuracy](#accuracy) (and its notation counterpart), with the number of findings read. Small samples such as 2/2
say little. **Experimental** means not measured yet: the rule passes its tests, but how often it is wrong on real
papers is unknown.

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
| CITE003 | warning | A real title cited with authors who are not on it: all of them, or invented co-authors next to real ones (`--online`) | measured, see [Accuracy](#reference-checks) |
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

NUM006 and NUM007 need no setup and also work on PDFs (NUM006) or LaTeX tables (NUM007). The others are opt-in:
see [Numbers that match your results](#numbers-that-match-your-results).

## Accuracy

Tested on 59 papers accepted at ICLR 2025, NeurIPS 2024 and ICML 2024. Each was checked twice: the camera-ready
PDF from arXiv, which shows the authors, and the same LaTeX source rebuilt in the template's review mode. Every
finding on the review-mode builds was read and labelled by hand. The numbers below are precision (how many findings
are correct), not how often submissions leak: the review-mode builds come from camera-ready sources, which often
gained acknowledgements and code links after acceptance.

| Check | Result |
|---|---|
| Author block on page 1 (ANON008) | caught on 59 of 59 camera-ready PDFs, 0 false alarms on the 59 anonymous builds |
| Author in PDF metadata (ANON001) | 0 false alarms on the anonymous builds |
| Acknowledgements and funding (ANON002) | 113 findings, all correct |
| Identifying links (ANON003) | 42 findings, 34 correct (81%); the rest are links to other people's code or published projects |
| Emails (ANON005) | 1 finding, correct |
| Self-citation (ANON004) | 0 findings, so no false alarms but recall is untested |
| End of main text (PAGE001) | found on 59 of 59 camera-ready PDFs and 58 of 59 anonymous builds |

In 52 of the 59 review-mode builds at least one such item remained, so switching the template to review mode does
not remove them by itself. This does not show that the authors' real submissions leaked, since these items are
often added for the camera-ready version. [`eval/openreview_scan.py`](eval/openreview_scan.py) runs the checks on
real anonymous submissions from OpenReview; its results will be added here once measured.

The notation checks were measured on the LaTeX sources of the same 60 papers plus three PhD theses (the largest has
10 files and 1 MB of LaTeX). Every warning was read and labelled by hand; "unsure" counts as half.

| Notation check | Warnings | Precision |
|---|---|---|
| Used before defined (NOT001) | 67 | 63% (30 real, 13 false, 24 unsure) |
| One symbol, two meanings (NOT003) | 8 | 50% (3 real, 3 false, 2 unsure) |
| One meaning, two symbols (NOT004) | 2 | 2 of 2 real |
| Mixed styles (NOT005) | 23 | 91% (19 real, 4 unsure) |
| Mixed transpose (NOT006) | 5 | 5 of 5 real |
| `\mathbf` on Greek (NOT008) | 4 | 4 of 4 real |

The style checks are reliable. The two that read meaning from prose are not: they surface real problems (a symbol
used three sections before it is introduced, `\lambda_{\max}` meaning an eigenvalue in one chapter and a search
bound in another) but about a third of what they report is noise, mostly assumptions such as
"$\|\nabla F\| \le G$" that introduce a constant without saying so. Treat them as a reading list, not a verdict.
Details: [eval/notation_results.md](eval/notation_results.md).

Method, per-paper results and the labels: [eval/](eval/results.md). To rerun it: `python eval/evaluate.py collect`,
`build`, then `run` (needs TeX Live; downloads about 2 GB of PDFs and sources from arXiv, which is not committed).

### Reference checks

Measured with [`eval/references.py`](eval/references.py) on the public sets that other reference checkers report,
with blindlint frozen before the final runs (one run each, 2026-12-06, from a cloud machine without API keys).
Development used only HALLMARK's dev split and the nine papers below; GPTZero's list and HALLMARK's test split were
not looked at while the rules were written.

| Set | Invented references flagged | Correct references flagged |
|---|---|---|
| [GPTZero's list](https://gptzero.me/news/neurips/): 151 invented references found in NeurIPS 2025 papers and [ICLR 2026](https://gptzero.me/news/iclr-2026/) submissions, as printed | 143 (94.7%) | (all invented) |
| [HALLMARK](https://github.com/rpatrik96/hallmark) v1.2.3 test split: 831 BibTeX entries, 14 kinds of invention | 488 of 519 (94.0%) | 11 of 312 (3.5%), as HALLMARK labels them |
| Bibliographies of 9 papers accepted at ICLR, NeurIPS and ICML (494 references checked, every flag read by hand) | (none invented) | 7 flags: 5 real errors in the papers, 2 false alarms |

- **HALLMARK's "correct" entries are not all correct.** At least 4 of the 11 are errors blindlint was right to flag,
  each checkable with one lookup: two DOIs that belong to other papers (Mip-NeRF, ICCV 2021; Masked Autoencoders, CVPR 2022), LLaMA cited as an
  ICLR paper, and MiniGPT-4 cited as CVPR (it appeared at ICLR 2024). The figure above counts them as false alarms.
- **The real errors in published papers:** an author's name misspelt, two entries that drop an author without
  "and others", "Attention Is All You Need" credited to Vaswani alone, and an ICCV paper cited as CVPR. The two
  false alarms: a model card no database indexes, and a title with "Action" for "Actions". These nine papers were
  also used to find the false alarms fixed during development, so this row is optimistic.
- **Misses** on HALLMARK are mostly venues that do not exist, cited for real papers whose venue the databases do
  not list (15), and titles changed by a word or two that still pass as the same paper (7). On GPTZero's list, 4
  misses were matched to a real paper and 4 rest on author lists from Semantic Scholar or OpenAlex alone, which
  blindlint reports as notes because those two databases sometimes drop authors.
- **Not measured:** non-English references, books, and how often databases being down changes the answer (61 of
  the 831 test references had at least one database that did not answer; Semantic Scholar without a key often
  refuses).

Every run, with each reference's outcome, is in [`eval/references_runs/`](eval/references_runs/); the labels for
the nine papers are in [`eval/references_real_labels.csv`](eval/references_real_labels.csv). To rerun:
`python eval/references.py fetch`, then `run gptzero`, `run hallmark-test`, `run badalova` and `run real` (about 95 minutes,
answers cached for a month).

### Next to other tools

[Badalova & Mayr (2026)](https://doi.org/10.5281/zenodo.21457492) checked 104 references from three documents by
hand (71 verified, 33 problematic) and ran five reference checkers on them; their data is public (CC BY 4.0).
[paper-preflight](https://github.com/amos689/paper-preflight) published its own run on the same references, as
BibTeX ([`evals/badalova_mayr.bib`](https://github.com/amos689/paper-preflight/blob/e3c490b97fa1088558b91cf414765c69fb34980a/evals/badalova_mayr.bib), MIT).
blindlint read that same file on 2026-12-06. A reference counts as flagged on a warning or an error, the rule
paper-preflight uses. Disclosure: the first run, with code frozen before blindlint had seen these references, exposed
one bug (arXiv IDs left as placeholders in BibTeX, `eprint = {2305.XXXX}`, were skipped instead of flagged); the row
above is after the general fix, so it is not fully held out. The first run ([`badalova-frozen.json`](eval/references_runs/badalova-frozen.json))
had recall 81.8% with the same 5 false flags.

| Tool | Flagged | Problematic flagged | Verified flagged | Precision [95% CI] | Recall | False flags per 100 verified | Source of the numbers |
|---|---|---|---|---|---|---|---|
| CheckIfExist | 65 | 31 | 34 | 47.7% [36.0, 59.6] | 93.9% | 47.9 | the study |
| HalluCiteChecker | 38 | 18 | 20 | 47.4% [32.5, 62.7] | 54.5% | 28.2 | the study |
| Hallucinator | 57 | 29 | 28 | 50.9% [38.3, 63.4] | 87.9% | 39.4 | the study |
| HalRef | 77 | 24 | 53 | 31.2% [21.9, 42.2] | 72.7% | 74.6 | the study |
| RefChecker | 68 | 32 | 36 | 47.1% [35.7, 58.8] | **97.0%** | 50.7 | the study |
| paper-preflight 0.1.2 candidate | 40 | 29 | 11 | 72.5% [57.2, 83.9] | 87.9% | 15.5 | [its own run](https://github.com/amos689/paper-preflight/blob/e3c490b97fa1088558b91cf414765c69fb34980a/evals/results/badalova-mayr.md), 2026-10-03 |
| **blindlint** | 36 | 31 | 5 | **86.1% [71.3, 93.9]** | 93.9% | **7.0** | [`badalova.json`](eval/references_runs/badalova.json) |

The study labels a reference verified when the work exists, even if the reference gets it wrong. paper-preflight's
write-up moves 5 such references with a real error (a wrong author, a dropped title word, a broken DOI) to
problematic. With that same correction, blindlint with the fix flags 33 of 38 problematic and 3 of 66 verified:
precision 91.7% [78.2, 97.1], recall 86.8%, 4.5 false flags per 100 verified (paper-preflight reports 85.0%, 89.5%
and 9.1).

- **Where others do better.** RefChecker (97.0%) catches more of the problematic references, at seven times
  blindlint's false flags; CheckIfExist matches blindlint's recall. blindlint's two misses matched a real paper.
- **blindlint's 5 flags on verified references:** two are real errors the study counts as verified (a DOI missing
  its leading "1", "TriviaQA" without "Dataset"), one cites three authors who are not on the paper ("Ensemble
  Distribution Distillation", ICLR 2020), and two are false alarms (a Zenodo DOI and a NeurIPS workshop paper in PMLR).
- **Limits.** 104 references, chosen to contain problems, so recall here is not typical. One run from a cloud
  machine without API keys; Semantic Scholar refused requests for 1 reference. The five tools' numbers are the study's,
  measured earlier with their versions at the time; paper-preflight's are its own. blindlint did not run any of them.

On the sets above, paper-preflight reports [142 of 151 on GPTZero's list](https://github.com/amos689/paper-preflight)
(blindlint 143) and, on HALLMARK's test split, recall 93.5% with 1.9% false alarms (blindlint 94.0% and 3.5%, of
which at least 4 are HALLMARK label errors).

**How these numbers stay honest.** GPTZero's list and HALLMARK's test split were each measured once, after the code
was frozen; since their misses have now been read, later versions rerun them only to catch regressions, reported
apart from the figures above. New rules are written against new development data, and each release is scored on a
held-out set gathered after its code is frozen (for example, references from papers posted after that date),
printed as totals only.

## More checks

These run too, but they are further from the main job, and most of them are experimental (see the
[Checks](#checks) table).

### Math notation

The notation checks (NOT…) read LaTeX, because a PDF keeps no math structure. Point them at the main file or the
project folder; `\input`, `\include`, `\subfile` and `\import` are followed in reading order, and your own macros
(`\newcommand{\vx}{\bm{x}}`, including those in a local `.sty` or the ICLR `math_commands.tex`) are expanded before
symbols are compared. A 1 MB, 10-chapter PhD thesis is checked in under three seconds.

A symbol counts as defined by sentences such as "let $x$ denote the input", "where $\eta$ is the learning rate",
"we denote the loss by $L$", "the learning rate $\eta$", "$x \in \mathbb{R}^d$", `x := …`, a display equation
`L = …`, a row of a notation table, or `\nomenclature{$x$}{…}`. A definition right after an equation ("…, where
$x$ is …") is on time. Index letters (`x_i`), symbols bound in the same formula (`\sum_i`, `\max_\theta`,
`\forall x`, `dx`), `$k$-means`-style names and upright labels (`\mathrm{s}`) are not counted as uses.

```bash
blindlint notation thesis/ --format latex -o notation.tex   # a longtable to \input into your thesis
blindlint notation paper/ --format markdown --all          # also list symbols nobody defines
blindlint notation paper/ --sort appearance --format csv   # in reading order, for a spreadsheet
```

The table groups symbols as Latin, Greek, bold, calligraphic and blackboard, and takes each meaning from the
sentence that introduces the symbol. Read it before you use it: the meaning is a phrase cut from your text, not a
summary. In the web UI and the browser demo, drop a `.zip` of your LaTeX project to get the notation checks and
the table next to the other findings.

For a PDF, only NOT003 and NOT004 run, from explicit sentences such as "let d denote the dimension"; give the
checker the LaTeX source when you have it.

### Ghost citations

A reference to a paper that was never written, for example one invented by a language model, is easy to miss
in a long reference list. `--online` checks each reference:

1. An identifier that was never filled in (`arXiv:2401.xxxxx`, `10.xxxx/…`, `example.com`) is reported at once.
2. A DOI must be registered (asked at doi.org, so DataCite DOIs such as arXiv's count too; a version suffix such as
   `…v1` on an arXiv DOI is dropped) and Crossref's record for it must have the same title.
3. An arXiv ID must exist on arXiv and be the same paper, in the version cited (titles change between versions).
4. Otherwise the title is searched in Crossref (with the whole citation), dblp (through its SPARQL endpoint, since
   its search API answers scripts with a bot wall), Semantic Scholar, OpenAlex and arXiv. A record matches when the
   title is at least 88% similar.
5. Every version found (preprint, proceedings, journal, in every database) is then compared with the reference:
   each cited author must be on one of them (CITE003), a BibTeX entry must not leave authors out without
   `and others` (CITE010), its title must be one a version has, apart from case, punctuation or a subtitle
   (CITE011), the year must be within one of a version's (CITE004), and the venue must be one the paper appeared at
   (CITE012). The check stops early only when the first record agrees on all of these.
6. A web page, repository or dataset that no database knows is fetched: a 404 or 410 is reported (CITE013).

```text
$ blindlint check refs.bib --online
refs.bib
  error   CITE001  line 26, @article{baddoi}  DOI 10.9999/this.does.not.exist.2020 is not registered anywhere
  warning CITE002  line 14, @inproceedings{fake2024}  Reference not found in Crossref, Semantic Scholar, OpenAlex, arXiv
  warning CITE003  line 20, @article{wrongauthors}  “Deep Residual Learning for Image Recognition” (He et al., 2016, Crossref)
                                      exists, but none of its authors (Kaiming He, Xiangyu Zhang, Shaoqing Ren, Jian Sun) are in this reference
```

Inputs: a LaTeX project (only entries you actually `\cite`, from `\bibliography{}`/`\addbibresource{}` or
`thebibliography`), a `.bib` file, a reference list pasted into a `.txt` file (numbered, or one per paragraph), or
the References section of a PDF (numbered and author–year styles; reading
references out of a PDF is a heuristic, so the LaTeX source gives the most precise results). Web pages, software and
`@misc` entries without a DOI or arXiv ID are skipped.

What is sent, and to whom: reference titles, authors and years, to the databases above, with a user agent that
names this tool and nothing else. The paper is never sent. Answers are cached for 30 days in
`~/.cache/blindlint/http` (`--no-cache` to skip). Requests are spaced per database (one per second for
Crossref, one every three seconds for arXiv) and retried politely on HTTP 429, so a 50-reference paper takes about
a minute the first time and seconds after that.

Optional settings in `blindlint.toml`:

```toml
online = true                    # same as --online
contact = "you@example.org"      # joins Crossref's faster "polite" pool; only sent if you set it
ignore_refs = ["smith2020book"]  # keys or title fragments that are genuine but not indexed
citation_sources = ["crossref", "dblp", "semanticscholar", "openalex", "arxiv"]
```

`SEMANTIC_SCHOLAR_API_KEY` and `OPENALEX_API_KEY` in the environment are used when set; both services work
without a key but share a small anonymous quota. "Not found" is a reason to look, not proof: very new preprints,
books and workshop papers are sometimes missing from every database.

In the browser demo, tick "Check my references online" (step 5). The page asks Crossref, dblp, Semantic Scholar,
OpenAlex and doi.org directly from your browser; arXiv does not allow requests from other websites, and dead links
are not checked there, so the command line checks a little more.

#### Retracted references (CITE006, CITE007)

After the lookups, the DOIs of the references that were found are checked against Crossref, whose metadata
includes the [Retraction Watch](https://retractionwatch.com/) database since 2023 as well as notices that
publishers deposit themselves. One request covers 40 references. Retractions, withdrawals and removals are errors
(CITE006); an expression of concern is a warning (CITE007). The message names the year and links the notice.
OpenAlex's own retraction flag is also used for references whose DOI Crossref does not hold. arXiv preprints
carry no retraction notices and are not checked.

```text
  error   CITE006  line 1, @article{wakefield1998}  This reference was retracted: a retraction was issued in 2010
                   (Retraction Watch); notice: https://doi.org/10.1016/s0140-6736(10)60175-4
```

#### Related work you may have missed (CITE008)

From the references that were found, OpenAlex gives two signals: papers that many of your references cite
(co-citation: the foundations of your topic) and papers that cite many of your references (coupling: often recent
work on the same problem). The top five that you do not cite yet are listed, each with its reason:

```text
  info    CITE008  references  Related work you may have missed: “Visual Prompt Tuning” (Jia et al., 2022),
                   cited by 7 of your 54 references and cites 10 of them
```

Only the identifiers of your references are sent, never the paper. Papers that cite nearly all of your references
are left out (that is usually your own preprint), and so are other versions of papers you cite.

How good is it? `eval/related.py` hides each reference of the 59 eval papers in turn and checks whether the
suggestions made from the others bring it back: 10.4% of hidden references come back in the top 5 and 15.1% in the
top 10 (co-citation alone: 9.2% and 13.4%). For a paper with 50 references, about 5 of them would have been
suggested had the authors forgotten them. Details in [eval/related.md](eval/related.md). The suggestions lean
towards well-known papers; that is the point (reviewers know them too), but read them as suggestions.

### Self-citation (CITE009)

Give your names with `--identity` (or `identity` in `blindlint.toml`, or the names field in the web UI) and the
references that list one of you are counted, matching the forms reference lists use ("Jane Doe", "J. Doe",
"Doe, J.", "Doe J"). Affiliations and handles in `identity` are ignored here. This check runs offline.

The norm comes from `eval/selfcite.py`, which applies the same matching to published papers' reference lists from
OpenAlex ([eval/selfcite.md](eval/selfcite.md)):

| sample | median | 90th percentile | 95th percentile |
|---|---|---|---|
| 59 ICLR 2025, NeurIPS 2024, ICML 2024 papers | 6.6% | 16.7% | 25.4% |
| 395 random computer-science papers, 2023-2024 | 3.4% | 18.8% | 26.7% |

Above the 95th percentile of the ML papers (and at least 4 self-citations) is a warning; above the 90th is a note
with the hint; otherwise a note states your rate next to the median. Common family names matched by initial
("W. Zhang") can be counted when they are someone else, so the finding lists which references it counted.

Keep `identity` terms in `blindlint.toml` in a private repo rather than in workflow inputs, since logs show them.

### Readiness score and report

Every check ends with a readiness score from 0 to 100, so you can see at a glance how close the paper is
to submittable and which fixes matter most. It is plain arithmetic, not a model, and every lost point is listed:

| Each rule that finds problems | Points off |
|---|---|
| error | 12, plus 4 for each repeat of the same rule, at most 24 |
| warning | 3, plus 1 for each repeat, at most 6 |
| note | 0 |

Any error means **Not ready**, because errors are the problems that can get a paper desk-rejected (names on
page 1, too many pages). With no errors, 90 or more is **Ready to submit** and 75 or more is **Almost ready**.
Repeats cost less than the first finding, since ten leaked e-mails are one thing to fix.

The score only covers what was checked. The report says what was not: page limits when no venue was given,
notation when you checked a PDF instead of the LaTeX source, the whole-paper name search when you gave no `--identity`.

The web UI shows the whole report on the page: the score, every rule that cost points, what was and was not
checked, and every finding with its fix. Three buttons take it elsewhere: **Copy for AI** copies the report as
Markdown with a short request in front ("help me fix these, biggest first, say if one is a false alarm"), so you
can paste it into ChatGPT, Claude or Gemini; **Copy as Markdown** copies just the report; **Download .md** saves it.

On the command line, `--format markdown` prints the same report (`--for-ai` adds the request) and
`--report report.md` writes it to a file next to the normal output. `--format json` adds the score under
`"readiness"`; `--no-score` hides the score line.

<img src="docs/img/report.png" alt="Report on the web page for the demo paper: score 41 of 100, Not ready, the rules that lowered it, and copy buttons" width="600">

## In-browser demo

The demo site is the same Python package running in [Pyodide](https://pyodide.org). Build it yourself with

```bash
python -m blindlint.web site/   # writes site/index.html and site/py.zip
```

and serve `site/` from any static host. `.github/workflows/pages.yml` publishes it to GitHub Pages on every push
to `main`.

## Roadmap

- **numbers**: next, claims such as "improves by 2.3 points" checked against the two
  numbers they come from, and a mode that writes `\pfnum` around existing table numbers for you.
- **citations**: next, venue and page checks against DBLP.
- **accuracy**: results on real OpenReview submissions, and a test set with ACL and CVPR templates.

Design notes and prior art: [docs/DESIGN.md](docs/DESIGN.md). New rules plug in through an entry point, so modules
can live in separate packages.

## Contributing

```bash
pip install -e ".[dev]"
pytest
```

Bug reports with a false positive or a missed leak are the most useful thing you can send. A minimal LaTeX
snippet or a one-page PDF that reproduces it is perfect. See [CONTRIBUTING.md](CONTRIBUTING.md) for the pull request
flow, adding a venue and writing a rule.

## License

[MIT](LICENSE)
