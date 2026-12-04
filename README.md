# paper-preflight

Lint your paper before you submit it. `paper-preflight` reads the PDF reviewers will see (and, optionally, your
LaTeX source) and reports what gets papers desk rejected for procedure rather than content: author names left in
the PDF metadata, emails, acknowledgements and grant numbers, "our previous work [12]", links to your GitHub
account or a Dropbox folder, a template left in camera-ready mode, a main text one page too long, a missing
Limitations section.

Everything runs locally. Your paper never leaves your machine.

## Install

```bash
pip install git+https://github.com/longvandt/paper-preflight
```

Python 3.10 or newer.

## Use

```bash
preflight check paper.pdf --venue iclr2027 --identity "Your Name" --identity "Your University"
preflight check paper/                     # a LaTeX project folder (finds main.tex)
preflight check paper.pdf paper/main.tex   # both at once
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
$ preflight check examples/leaky-paper.pdf --venue iclr2027 --identity "Riverbend University"
examples/leaky-paper.pdf
  error   ANON001  PDF metadata       PDF metadata Author is "Mira Castellanos"
                                      hint: In LaTeX, add \hypersetup{pdfauthor={}} and drop the pdfusetitle option, or strip metadata after building, e.g. `exiftool -all:all= paper.pdf`.
  error   ANON005  page 1             Email address: mira.castellanos@riverbend.edu
                                      “…stellanos/sparse-scale. Correspondence: mira.castellanos@riverbend.edu We evaluate sparse attention on long-co…”
                                      hint: Remove author emails from the submission version.
  error   ANON007  page 10            Identifying term "Riverbend University"
                                      “…s/x81k/logs.zip. Experiments ran on the Riverbend University cluster. Acknowledgments This work was…”
                                      hint: Remove or anonymize it in the submission version.
  error   PAGE001  page 10            Main text runs to page 10 before "Acknowledgments"; ICLR 2027 allows 9
                                      hint: 9 pages at submission, 10 at rebuttal and camera-ready. Over-length papers are desk rejected.
  warning ANON003  page 1             Link to the "mcastellanos" account may reveal who you are: https://github.com/mcastellanos/sparse-scale
                                      “…on-token contexts. Code is available at https://github.com/mcastellanos/sparse-scale. Correspondence: mira.castellanos@riverb…”
                                      hint: Share code through https://anonymous.4open.science or the supplementary zip. If this is someone else's project, add it to allow_urls in preflight.toml.
  warning ANON004  page 1             Self-citation in the first person
                                      “…at Scale Anonymous authors Abstract We extend our previous work [7] on block-sparse attention to m…”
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
| PAGE001 | error | Main text over the venue's page limit |
| PAGE002 | per venue | Required sections missing, such as "Limitations" for ACL Rolling Review |

## Venues

| Key | Limit | Not counted |
|---|---|---|
| `iclr2027` | 9 pages | references, appendix, ethics/reproducibility/AI-use statements, acknowledgements |
| `icml2027` | 8 pages | references, impact statement, AI disclosure, appendix |
| `neurips2026` | 9 pages | acknowledgments, references, checklist, appendix |
| `acl-long` / `acl-short` | 8 / 4 pages | Limitations (required), ethics, references, appendix |
| `cvpr2027` | 8 pages | references, LLM usage statement |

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

## GitHub Action

Check the PDF your LaTeX build produces on every push, with findings shown as annotations:

```yaml
- uses: longvandt/paper-preflight@main
  with:
    paths: build/paper.pdf
    venue: neurips2026
    fail-on: error
```

Keep `identity` terms in `preflight.toml` in a private repo rather than in workflow inputs, since logs show them.

## Roadmap

- **numbers**: every number in a results table traced back to an experiment log, with CI failing when they drift.
- **notation**: symbols used before they are defined, or one symbol with two meanings; an auto-generated notation table.
- **citations**: references that do not exist (opt-in, needs the network).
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
