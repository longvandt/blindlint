# paper-preflight

Lint your paper before you submit it. `paper-preflight` reads the PDF reviewers will see (and, optionally, your
LaTeX source) and reports what gets papers desk rejected for procedure rather than content: author names left in
the PDF metadata, emails, acknowledgements and grant numbers, "our previous work [12]", links to your GitHub
account or a Dropbox folder, a template left in camera-ready mode, a main text one page too long, a missing
Limitations section. On LaTeX sources it also checks the math notation: symbols used before they are defined, one
symbol with two meanings, `\mathbf{x}` here and `\bm{x}` there, and it writes the notation table for you.

Everything runs locally. Your paper never leaves your machine.

**Try it without installing anything:** [longvandt.github.io/paper-preflight](https://longvandt.github.io/paper-preflight/).
The checker runs inside your browser with [Pyodide](https://pyodide.org), so the PDF is never uploaded.

## Install

```bash
pip install git+https://github.com/longvandt/paper-preflight
```

Python 3.10 or newer.

## Use

```bash
preflight check paper.pdf --venue iclr --identity "Your Name" --identity "Your University"
preflight check paper/                     # a LaTeX project folder (finds main.tex)
preflight check paper.pdf paper/main.tex   # both at once
preflight notation paper/                  # the notation table: every symbol, its meaning, where it is defined
preflight venues robotics                  # search the built-in venues (name, alias, full name or field)
preflight rules                            # every check, with its ID
```

### Web UI

Prefer clicking to typing? Run

```bash
preflight ui
```

Your browser opens a page on `http://127.0.0.1:8765` where you drop a PDF, pick the venue, and see the findings.
The server only listens on your own computer, and the file is deleted as soon as it has been checked.

<img src="docs/img/ui.png" alt="paper-preflight web UI showing findings for the demo paper" width="600">

### Example

Here is the output on [`examples/leaky-paper.pdf`](examples/leaky-paper.pdf), a made-up ICLR submission
(build it with `python examples/make_demo.py`):

```text
$ preflight check examples/leaky-paper.pdf --venue iclr
examples/leaky-paper.pdf
  error   ANON001  PDF metadata       PDF metadata Author is "Mira Castellanos"
                                      hint: In LaTeX, add \hypersetup{pdfauthor={}} and drop the pdfusetitle option, or strip metadata after building, e.g. `exiftool -all:all= paper.pdf`.
  error   ANON005  page 1             Email address: mira.castellanos@riverbend.edu
                                      “…stellanos/sparse-scale. Correspondence: mira.castellanos@riverbend.edu We evaluate sparse attention on long-co…”
                                      hint: Remove author emails from the submission version.
  error   ANON008  page 1             Page 1 seems to list author names and affiliations instead of an anonymous author block
                                      “Mira Castellanos, Tomas Okafor | Riverbend University”
                                      hint: Compile with the venue's review/anonymous option so the author block reads "Anonymous Authors". If these lines are not names, add ANON008 to ignore.
  error   PAGE001  page 10            Main text runs to page 10 before "Acknowledgments"; ICLR allows 9
                                      hint: 9 pages at submission, 10 at rebuttal and camera-ready. Over-length papers are desk rejected.
  warning ANON003  page 1             Link to the "mcastellanos" account may reveal who you are: https://github.com/mcastellanos/sparse-scale
                                      “…on-token contexts. Code is available at https://github.com/mcastellanos/sparse-scale. Correspondence: mira.castellanos@riverb…”
                                      hint: Share code through https://anonymous.4open.science or the supplementary zip. If this is someone else's project, add it to allow_urls in preflight.toml.
  warning ANON004  page 1             Self-citation in the first person
                                      “…Okafor Riverbend University Abstract We extend our previous work [7] on block-sparse attention to m…”
                                      hint: Refer to your own work in the third person: "Smith et al. [12] showed", not "our previous work [12]".
  warning ANON002  page 10            "Acknowledgments" section in the submission
                                      “…an on the Riverbend University cluster. Acknowledgments This work was supported by the National…”
                                      hint: Remove acknowledgements and grant numbers from the submission version; add them back at camera-ready.
  warning ANON002  page 10            Funding or thanks that may identify the authors
                                      “…end University cluster. Acknowledgments This work was supported by the National Science Foundation under g…”
                                      hint: Remove acknowledgements and grant numbers from the submission version; add them back at camera-ready.
  warning ANON003  page 10            File-sharing or short link can track reviewers: https://www.dropbox.com/s/x81k/logs.zip
                                      “…ort accuracy and memory use. Full logs: https://www.dropbox.com/s/x81k/logs.zip. Experiments ran on the Riverbend Univer…”
                                      hint: Venues such as ACL and ICLR forbid links that log visitors. Put the files in the supplementary material or use https://anonymous.4open.science.

4 error(s), 5 warning(s) in 1 file(s)
tip: add your names and affiliations with --identity or in preflight.toml to catch them anywhere.
```

Exit status is 1 when errors are found (`--fail-on warning` to be stricter, `--fail-on never` to only report),
so it fits in a Makefile or a pre-submit script. `--format json` gives machine-readable output.

## Checks

| ID | | What it catches |
|---|---|---|
| ANON001 | error | Author name in the PDF metadata or XMP (hyperref's `pdfusetitle` does this) |
| ANON002 | warning | Acknowledgements or funding sections, "supported by…", grant numbers, "we thank…" |
| ANON003 | warning | Links to your GitHub/GitLab/Hugging Face account, personal pages, or file hosts that log visitors (Dropbox, Google Drive), including links hidden behind `\href` text |
| ANON004 | warning | First-person self-citation: "our previous work [12]", "we previously proposed X [3]", "this builds on our prior work" |
| ANON005 | error | Email addresses, including `{alice,bob}@lab.org` |
| ANON006 | error | LaTeX template in final/preprint mode: `[final]{neurips_2026}`, `\iclrfinalcopy`, `[accepted]{icml2027}` |
| ANON007 | error | Your own names, affiliations or handles anywhere: text, links, metadata |
| ANON008 | error | Author names or affiliations printed above the abstract on page 1, found without any `--identity` terms |
| PAGE001 | error | Main text over the venue's page limit |
| PAGE002 | per venue | Required sections missing, such as "Limitations" for ACL Rolling Review |
| PAGE003 | error | Whole PDF over the venue's total page cap, references included (AAAI, IJCAI, ICRA, S&P, …) |
| NOT001 | warning | A symbol used paragraphs before the sentence that introduces it ("let $x$ denote…" comes later) |
| NOT002 | note | Symbols used but never introduced, listed in one note (standard ones like `\mathbb{R}`, `\mathbb{E}`, `O(·)` are skipped) |
| NOT003 | warning | One symbol, two meanings: "$d$ denotes the dimension" and later "$d$ denotes the distance" |
| NOT004 | warning | One meaning, two symbols: the learning rate is $\eta$ in one section and $\alpha$ in another |
| NOT005 | warning | One letter in two bold styles (`\mathbf{x}` upright, `\bm{x}` italic) or one operator in two fonts (`\mathrm{softmax}` and italic *softmax*) |
| NOT006 | warning | Transpose written two ways (`^\top` and `^T`); `\epsilon` and `\varepsilon` both used (note) |
| NOT007 | warning | A notation macro redefined in the middle of the document, e.g. chapters of a thesis with their own `\renewcommand{\vx}` |
| NOT008 | warning | `\mathbf{\theta}`, which prints a normal θ: `\mathbf` does nothing to lowercase Greek letters |

## Math notation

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
preflight notation thesis/ --format latex -o notation.tex   # a longtable to \input into your thesis
preflight notation paper/ --format markdown --all          # also list symbols nobody defines
preflight notation paper/ --sort appearance --format csv   # in reading order, for a spreadsheet
```

The table groups symbols as Latin, Greek, bold, calligraphic and blackboard, and takes each meaning from the
sentence that introduces the symbol. Read it before you use it: the meaning is a phrase cut from your text, not a
summary. In the web UI and the browser demo, drop a `.zip` of your LaTeX project to get the notation checks and
the table next to the other findings.

For a PDF, only NOT003 and NOT004 run, from explicit sentences such as "let d denote the dimension"; give the
checker the LaTeX source when you have it.

## Accuracy

Tested on 59 papers accepted at ICLR 2025, NeurIPS 2024 and ICML 2024. Each was checked twice: the camera-ready
PDF from arXiv, which shows the authors, and the same LaTeX source rebuilt in the template's review mode, which is
what the authors would have submitted. Every finding on the review-mode builds was read and labelled by hand.

| Check | Result |
|---|---|
| Author block on page 1 (ANON008) | caught on 59 of 59 camera-ready PDFs, 0 false alarms on the 59 anonymous builds |
| Author in PDF metadata (ANON001) | 0 false alarms on the anonymous builds |
| Acknowledgements and funding (ANON002) | 113 findings, all real |
| Identifying links (ANON003) | 42 findings, 34 real (81%); the rest are links to other people's code or published projects |
| Emails (ANON005) | 1 finding, real |
| Self-citation (ANON004) | 0 findings, so no false alarms but recall is untested |
| End of main text (PAGE001) | found on 59 of 59 camera-ready PDFs and 58 of 59 anonymous builds |

Switching the template to review mode was not enough for 52 of the 59 papers: the anonymous build still had an
acknowledgements section, a link to the authors' GitHub, or an email.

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

## Venues

68 venues across machine learning, NLP, vision, AI, robotics, speech, data mining, IR, databases, systems,
networking, security, software engineering, HCI, graphics and theory: **[full list](docs/VENUES.md)**.

```bash
preflight venues                    # all of them, grouped by field
preflight venues web conference     # search: name, alias, full name or field; typos are fine ("neurps")
preflight venues --field security   # one field
preflight check paper.pdf --venue emnlp   # aliases work: emnlp, naacl, arr -> acl; oakland -> sp
```

Each venue records its page limit, whether review is double-blind, sections that must be present (ACL's
Limitations, the NeurIPS checklist), the edition the numbers come from, a link to the official call and the date
someone checked it. 53 were checked against the official page on 2026-12-04; the rest are marked **unverified**
in every output until someone checks them. Venues are named without a year (`iclr2027` and `"ICLR 2027"` also
work), and each holds the latest call that was checked. Calls change every year, so read the official page before
you rely on a number. A venue that is missing or out of date is a small TOML file to add or fix:
[CONTRIBUTING.md](CONTRIBUTING.md#adding-or-fixing-a-venue). For anything else, use `--max-pages N`.

Some venues cap the whole PDF (AAAI: 7 pages of content, 9 in total; ICRA: 8 including references) or count
appendices toward the limit (SIGIR, ICSE); PAGE003 and the per-venue settings handle both. At a single-blind
venue (VLDB, MobiSys) the anonymity checks are switched off.

How pages are counted: the main text ends at the first heading, on its own line, that the venue does not count
(References, Appendix, Limitations, …). The report names the heading it used. Unusual layouts can fool it, so
treat a pass as a strong hint rather than a guarantee.

## Config file

Put a `preflight.toml` next to your paper so you do not repeat yourself (and so your name stays out of CI logs):

```toml
venue = "acl-long"
identity = ["Jane Doe", "Example University", "janedoe"]
allow_urls = ["github.com/huggingface/transformers"]  # links that are not yours
ignore = []                                            # rule IDs to skip
```

## In-browser demo

The demo site is the same Python package running in [Pyodide](https://pyodide.org). Build it yourself with

```bash
python -m paper_preflight.web site/   # writes site/index.html and site/py.zip
```

and serve `site/` from any static host. `.github/workflows/pages.yml` publishes it to GitHub Pages on every push
to `main`.

## GitHub Action

Check the PDF your LaTeX build produces on every push, with findings shown as annotations:

```yaml
- uses: longvandt/paper-preflight@main
  with:
    paths: build/paper.pdf
    venue: neurips
    fail-on: error
```

Keep `identity` terms in `preflight.toml` in a private repo rather than in workflow inputs, since logs show them.

## Roadmap

- **numbers**: every number in a results table traced back to an experiment log, with CI failing when they drift.
- **citations**: references that do not exist (opt-in, needs the network).
- A larger test set (OpenReview submissions, ACL and CVPR templates).

Design notes and prior art: [docs/DESIGN.md](docs/DESIGN.md). New rules plug in through an entry point, so modules
can live in separate packages.

## Contributing

```bash
pip install -e ".[dev]"
pytest
```

Bug reports with a false positive or a missed leak are the most useful thing you can send. A minimal LaTeX
snippet or a one-page PDF that reproduces it is perfect.

## License

MIT
