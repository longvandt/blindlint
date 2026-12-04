# paper-preflight design

Status: v0.1, December 2026.

## Goal

A linter you run on a paper before you press Submit. It catches the mistakes that get papers desk rejected for
procedure rather than content: leaked author identity, a main text over the page limit, a missing required
section. Later modules add checks that numbers in the paper match the experiment logs and that math notation is
used consistently.

Non-goals: writing or rewriting text, grammar checking, LaTeX formatting (margins, fonts), and anything that
uploads the paper to a server. Everything runs locally.

## Prior art (checked 2026-12-04)

| Tool | What it does | Gap |
|---|---|---|
| [acl-org/aclpubcheck](https://github.com/acl-org/aclpubcheck) (≈1.1k stars) | Format checks for *CL camera-ready PDFs: margins, fonts, page limits | ACL family only, camera-ready, no anonymity checks |
| [google-research/arxiv-latex-cleaner](https://github.com/google-research/arxiv-latex-cleaner) (≈7.2k stars) | Removes comments and unused files from LaTeX before arXiv upload | Cleans source; does not report identity leaks in the PDF |
| Small 2026 projects: `papercheck` (two repos), `submission-check`, `paperkit-engines`, `Paper-Cleaner` (0–7 stars each) | LaTeX linters or Claude Code skills with some anonymity checks | No traction, mostly LaTeX-only or tied to one AI tool, no venue rules with sources |
| Citation checkers: `RefExists`, `diogenes`, `citepilot` | Detect fabricated references | Single purpose; a possible later module or integration |

Research backs the problem: [De-anonymization of authors through arXiv submissions](https://arxiv.org/abs/2007.00177)
and [Hidden Secrets in the arXiv (2026)](https://arxiv.org/abs/2604.20927) document how often submissions and
source files leak identity.

Positioning: venue-agnostic, works on the PDF reviewers actually see as well as on the LaTeX source, every venue
number links to its official source, and it runs in CI with inline annotations.

## Inputs

- **PDF** (primary). Text per page via `pypdf`, the info dictionary, the XMP packet, and link annotations (URLs
  hidden behind `\href` text are invisible in extracted text, so they are read separately).
- **LaTeX** (`main.tex` or a project folder). Follows `\input`/`\include` from the main file, strips `%` comments
  while keeping line numbers. Page rules need a PDF; template-mode rules need the source.

Both become a `Document`, which exposes `chunks()`: text units that remember their file, page or line, so a regex
match maps straight back to a location.

## Rules (v0.1)

| ID | Severity | Input | Check |
|---|---|---|---|
| ANON001 | error | PDF | Author in PDF info or XMP `dc:creator` |
| ANON002 | warning | both | Acknowledgements or funding section; "supported by…", grant numbers, "we thank" |
| ANON003 | warning | both | Links to personal pages, named GitHub/GitLab/HF accounts in a "code is available" context, tracking file hosts |
| ANON004 | warning | both | First-person self-citation ("our previous work [12]", "we previously proposed") |
| ANON005 | error | both | Email addresses, including `{a,b}@lab.org` |
| ANON006 | error | LaTeX | Template in final/preprint mode (`[final]`, `\iclrfinalcopy`, …) |
| ANON007 | error | both | User-supplied identity terms (names, affiliations, handles) anywhere, including metadata and links |
| ANON008 | error | PDF | Names or affiliations above the abstract on page 1 (no identity terms needed) |
| PAGE001 | error | PDF | Main text longer than the venue allows |
| PAGE002 | per venue | both | Required sections missing (ACL "Limitations", NeurIPS checklist) |

Page counting: the main text ends at the first heading, alone on its line, that the venue exempts (References,
Appendix, plus per-venue ones like Limitations or Ethics Statement). If the text before that heading on its page
is short (under 300 letters), that page is not counted. This is a heuristic; it is reported with the heading it
used so the author can check it.

Venues live in `venues.py` under plain names (`iclr`, `neurips`, `acl`), each with `rules_year`, `source` (official URL) and `checked` (date). Numbers in v0.1 were read from
the official ICLR 2027, ICML 2027, CVPR 2027 and ARR pages and the NeurIPS 2026 template on 2026-12-04.

## Output

- `text` (default): grouped by file, severity, rule, location, snippet, fix hint.
- `json`: for scripts and editors.
- `github`: `::error file=…::` workflow commands, so findings show up as annotations on a PR.

Exit code 1 if anything at or above `--fail-on` (default `error`) is found, 2 for usage or load errors.

Configuration in `preflight.toml` (searched from the current directory up): `venue`, `max_pages`, `identity`,
`allow_urls`, `ignore`. Identity terms belong in this file rather than in CI logs.

## Extending: modules and plugins

A rule is a function `(Document, Context) -> Iterable[Finding]` registered with `@rule(id, name, module, severity,
description, kinds)`. Built-in modules are imported from `paper_preflight.rules`. Third-party packages add modules
through the `paper_preflight.rules` entry-point group:

```toml
[project.entry-points."paper_preflight.rules"]
numbers = "my_package.numbers_rules"
```

Planned modules use the same interface:

- **numbers (NUM…)**: the user marks values in LaTeX (`\pfnum{acc.test}{93.4}` or a table macro) and points at log
  files (JSON/CSV/TensorBoard). The rule loads the logs, resolves each key, and fails if the printed value differs
  beyond the stated rounding. Needs `Context` to carry a log path, added as a config section.
- **notation (NOT…)**: parse math spans from LaTeX, build a symbol table from definitions ("let $x$ denote…",
  `\newcommand`), flag symbols used before definition or defined twice with different meanings, and optionally
  emit a notation table.
- **citations (CITE…)**: implemented; see "Citations module" below.

## Citations module (CITE001–005)

The only module that uses the network, and only with `--online` (or `online = true`, or the checkbox in the
web UIs). `Context.online` is false by default and the rules return nothing without it.

Layout, in `paper_preflight/citations/`:

- `bibtex.py`: a dependency-free BibTeX reader (nested braces, `@string`, `#`, LaTeX accents).
- `refs.py`: turns a document into `Reference`s. LaTeX: the `.bib` files named by `\bibliography`/
  `\addbibresource`, restricted to cited keys, plus `\bibitem` lists. PDF: the text after a "References" heading,
  split into entries by `[n]`, `n.` or, for author–year styles, by "previous line ends a sentence and contains a
  year, this line starts with a name and not with In/Proceedings/arXiv…". Title, year, DOI and arXiv ID are
  pulled out with regexes; the title is a best guess and matching also searches the raw text for it.
- `sources.py`: Crossref, DBLP, Semantic Scholar, OpenAlex, arXiv and the doi.org handle API. Each source only
  builds request URLs and parses bodies; none does I/O.
- `verify.py`: `lookup(ref)` is a generator that yields `Request`s and receives `Response`s. The command line
  drives it with urllib (`http.py`: per-source spacing, Retry-After on 429/5xx, 30-day disk cache keyed by URL,
  bot-wall HTML treated as a failure). The browser demo drives the same generator from JavaScript through
  `api.CitationSession`, because Pyodide cannot open sockets and must use `fetch`, and only for sources that send
  CORS headers.
- `match.py`: normalised titles compared with `difflib` (also against every window of the raw reference text of
  about the title's length), author overlap on family names (either order, so swapped Chinese names still match),
  year within ±1.

Decisions per reference: `verified` (some record matches title, an author and the year), `bad_id`/`wrong_id`
(CITE001), `not_found` (CITE002, downgraded to a note for books, theses, reports), `authors` (CITE003: the title
exists, the authors do not), `year` (CITE004), `unchecked` when no source answered (counted in the CITE005
summary, which becomes a warning). A failed source never produces a "not found" on its own: at least one source
must have answered.

Sources and limits as observed on 2026-12-04: Crossref's public pool advertised 1 request/s in its headers (the
docs say 5; a `contact` email moves you to the polite pool), OpenAlex works without a key but meters searches
against a small daily budget, Semantic Scholar's keyless pool often answers 429, DBLP served a bot check to a
cloud IP, and arXiv asks for one request every 3 s. Hence the order Crossref → DBLP → Semantic Scholar →
OpenAlex → arXiv, stopping at the first agreeing record.

## Known limits in v0.1

- PDF text extraction loses layout, so headings are found by "alone on a line" matching; two-column papers and
  small caps can defeat it.
- ANON003 cannot know whether a GitHub account is yours; it flags code links in an "our code is available" context
  and links behind `\href`, and accepts `allow_urls` for false positives.
- It was tested on synthetic PDFs and LaTeX fixtures. Validation on a corpus of real submissions is the next step.
