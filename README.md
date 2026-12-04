# paper-preflight

Lint your paper before you submit it. `paper-preflight` reads the PDF reviewers will see (and, optionally, your
LaTeX source) and reports what gets papers desk rejected for procedure rather than content: author names left in
the PDF metadata, emails, acknowledgements and grant numbers, "our previous work [12]", links to your GitHub
account or a Dropbox folder, a template left in camera-ready mode, a main text one page too long, a missing
Limitations section.

With `--online` it also looks every reference up in Crossref, DBLP, Semantic Scholar, OpenAlex and arXiv, and
flags references that do not exist, DOIs that lead nowhere, and real titles cited with the wrong authors.

Everything else runs locally. Your paper never leaves your machine; online checks send only reference titles.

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
preflight check paper/ --online            # also look every cited reference up (ghost citations)
preflight check refs.bib --online          # or just a .bib file
preflight venues                           # built-in venues and their sources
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
| ANON004 | warning | First-person self-citation: "our previous work [12]", "we previously proposed", "this extends our…" |
| ANON005 | error | Email addresses, including `{alice,bob}@lab.org` |
| ANON006 | error | LaTeX template in final/preprint mode: `[final]{neurips_2026}`, `\iclrfinalcopy`, `[accepted]{icml2027}` |
| ANON007 | error | Your own names, affiliations or handles anywhere: text, links, metadata |
| ANON008 | error | Author names or affiliations printed above the abstract on page 1, found without any `--identity` terms |
| PAGE001 | error | Main text over the venue's page limit |
| PAGE002 | per venue | Required sections missing, such as "Limitations" for ACL Rolling Review |
| CITE001 | error | A DOI or arXiv ID that does not exist, or that belongs to a different paper (`--online`) |
| CITE002 | warning | A reference no database knows (`--online`; a note only for books, theses and reports) |
| CITE003 | warning | A real title cited with none of its real authors (`--online`) |
| CITE004 | note | Title and authors match, but the year is off by more than one (`--online`) |
| CITE005 | note | Summary: how many references were checked and verified (`--online`) |

## Ghost citations

Reviewers and program chairs now find references to papers that were never written, usually produced by a
language model or copied from one. `--online` checks each reference:

1. A DOI must be registered (asked at doi.org, so DataCite DOIs such as arXiv's count too) and Crossref's record
   for it must have the same title.
2. An arXiv ID must exist on arXiv and be the same paper.
3. Otherwise the title is searched in Crossref (with the whole citation), DBLP, Semantic Scholar, OpenAlex and
   arXiv, stopping at the first record whose title matches (fuzzy, 88% similarity) and that shares at least one
   author and the year (±1, since preprints and proceedings differ).

```text
$ preflight check refs.bib --online
refs.bib
  error   CITE001  line 26, @article{baddoi}  DOI 10.9999/this.does.not.exist.2020 is not registered anywhere
  warning CITE002  line 14, @inproceedings{fake2024}  Reference not found in Crossref, Semantic Scholar, OpenAlex, arXiv
  warning CITE003  line 20, @article{wrongauthors}  “Deep Residual Learning for Image Recognition” (He et al., 2016, Crossref)
                                      exists, but none of its authors (Kaiming He, Xiangyu Zhang, Shaoqing Ren, Jian Sun) are in this reference
```

Inputs: a LaTeX project (only entries you actually `\cite`, from `\bibliography{}`/`\addbibresource{}` or
`thebibliography`), a `.bib` file, or the References section of a PDF (numbered and author–year styles; reading
references out of a PDF is a heuristic, so the LaTeX source gives the most precise results). Web pages, software and
`@misc` entries without a DOI or arXiv ID are skipped.

What is sent, and to whom: reference titles, authors and years, to the databases above, with a user agent that
names this tool and nothing else. The paper is never sent. Answers are cached for 30 days in
`~/.cache/paper-preflight/http` (`--no-cache` to skip). Requests are spaced per database (one per second for
Crossref, one every three seconds for arXiv) and retried politely on HTTP 429, so a 50-reference paper takes about
a minute the first time and seconds after that.

Optional settings in `preflight.toml`:

```toml
online = true                    # same as --online
contact = "you@example.org"      # joins Crossref's faster "polite" pool; only sent if you set it
ignore_refs = ["smith2020book"]  # keys or title fragments that are genuine but not indexed
citation_sources = ["crossref", "dblp", "semanticscholar", "openalex", "arxiv"]
```

`SEMANTIC_SCHOLAR_API_KEY` and `OPENALEX_API_KEY` in the environment are used when set; both services work
without a key but share a small anonymous quota. "Not found" is a reason to look, not proof: very new preprints,
books and workshop papers are sometimes missing from every database.

In the browser demo, tick "Check that every reference exists". The page asks Crossref, Semantic Scholar,
OpenAlex and doi.org directly from your browser; DBLP and arXiv do not allow requests from other websites, so
the command line checks more sources.

## Venues

| Key | Limit | Not counted |
|---|---|---|
| `iclr` | 9 pages (2027 call) | references, appendix, ethics/reproducibility/AI-use statements, acknowledgements |
| `icml` | 8 pages (2027 call) | references, impact statement, AI disclosure, appendix |
| `neurips` | 9 pages (2026 call; 2027 not out yet) | acknowledgments, references, checklist, appendix |
| `acl` / `acl-short` (aliases `arr`, `emnlp`, `naacl`) | 8 / 4 pages | Limitations (required), ethics, references, appendix |
| `cvpr` | 8 pages (2027 call) | references, LLM usage statement |

Venues are named without a year. Each one holds the rules from the latest call for papers we have checked, and
`preflight venues` shows which year that is. Typing a year (`iclr2027`, `"ICLR 2027"`) also works.
Each venue in [`venues.py`](src/paper_preflight/venues.py) links the official call for papers and the date it was
checked (2026-12-04 for all of the above). NeurIPS 2027 rules were not out yet. Calls change every year, so check
the official page before you rely on a number, and open a PR if one is out of date. For any other venue, use
`--max-pages N`.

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
    online: true   # optional: also look every reference up
```

Keep `identity` terms in `preflight.toml` in a private repo rather than in workflow inputs, since logs show them.

## Roadmap

- **numbers**: every number in a results table traced back to an experiment log, with CI failing when they drift.
- **notation**: symbols used before they are defined, or one symbol with two meanings; an auto-generated notation table.
- **citations**: done in v0.2 (`--online`). Next: venue and page checks against DBLP, and a report of
  retracted papers.
- More venues and a corpus of real submissions for testing.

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
