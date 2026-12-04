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
| PAGE003 | error | PDF | Whole PDF longer than the venue's total cap, references included |

Page counting: the main text ends at the first heading, alone on its line, that the venue exempts (References,
Appendix, plus per-venue ones like Limitations or Ethics Statement). If the text before that heading on its page
is short (under 300 letters), that page is not counted. This is a heuristic; it is reported with the heading it
used so the author can check it.

Venues are data, one TOML file per venue in `src/paper_preflight/venues/data/`, so people can add one without
writing Python. The loader checks each file against a strict schema (unknown keys, bad types, missing `source`,
duplicate aliases all fail), and CI runs `preflight venues --validate` and checks that `docs/VENUES.md` matches
`preflight venues --markdown`. Each file has `rules_year`, `review` (double-blind, single-blind or open), `source`
(official URL) and `checked` (date); a file without `checked` is shown as unverified everywhere. Optional
`max_total_pages` caps the whole PDF (PAGE003), and `appendix_counts` stops appendices from ending the main text.
A single-blind venue switches off the anonymity module. Search (`preflight venues QUERY`, the web picker, and
"did you mean" on a wrong `--venue`) ranks exact key or alias, then prefix, then phrase or all-words match over
names, full names and fields, then close spellings.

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
- **citations (CITE…)**: resolve `.bib` entries against Crossref/OpenAlex/arXiv to flag references that do not
  exist. Opt-in because it needs the network.

## Known limits in v0.1

- PDF text extraction loses layout, so headings are found by "alone on a line" matching; two-column papers and
  small caps can defeat it.
- ANON003 cannot know whether a GitHub account is yours; it flags code links in an "our code is available" context
  and links behind `\href`, and accepts `allow_urls` for false positives.
- It was tested on synthetic PDFs and LaTeX fixtures. Validation on a corpus of real submissions is the next step.
