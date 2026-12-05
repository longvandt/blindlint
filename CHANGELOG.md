# Changelog

All notable changes to paper-preflight. Versions follow [semantic versioning](https://semver.org).

## [Unreleased]

## [0.1.0] - 2026-12-05

First public release. 38 rules in five groups, 187 venues, a CLI, a web page that runs in your browser, and
plugins for the tools papers are written in.

### Checks

- **Anonymity** (ANON001-ANON008): an author name in the PDF metadata, acknowledgements and funding, links to your
  own GitHub or homepage, "in our previous work [12]", emails, a template left in camera-ready mode, an author block
  that is not anonymous, and any name or affiliation you list with `--identity`.
- **Page and word limits** (PAGE001-PAGE003, WORD001-WORD002): main text, total pages and appendix rules per venue;
  word limits for the main text and the abstract (Nature, Science, PNAS-style journals).
- **References** (CITE001-CITE009, opt-in `--online`): references that do not exist (ghost citations), DOIs that
  resolve nowhere, wrong authors or years on a real title, retracted papers, related work you may have missed, and
  your self-citation rate compared with published papers.
- **Numbers** (NUM001-NUM008): numbers in the paper that no longer match your result files (JSON, JSONL, CSV,
  TensorBoard events) through `\pfnum`, and an abstract, text and tables that disagree.
- **Math notation** (NOT001-NOT008): symbols used before they are defined, one symbol with two meanings, mixed
  styles (`\mathbf{x}` and `\bm{x}`); `preflight notation` writes the notation table for you.
- **Readiness score** from 0 to 100 with the findings that cost the most, and a Markdown report you can paste into
  an AI chat (`--format markdown --for-ai`).

### Venues

- 187 conferences, journals and workshops across ML, NLP, vision, robotics, systems, security, HCI, theory, data,
  graphics and science journals, each a TOML file with its source URL and the date it was checked
  ([docs/VENUES.md](docs/VENUES.md)). `preflight venues WORD` searches them.

### Ways to run it

- CLI: `preflight check` on PDFs, `.tex` files, LaTeX folders, `.zip` projects, Git repositories and Overleaf links.
- Web page at <https://longvandt.github.io/paper-preflight>: runs in the browser with Pyodide, so the PDF never
  leaves your computer. `preflight ui` opens the same page locally.
- GitHub Action (`longvandt/paper-preflight@v0.1.0`) with annotations on the PR.
- pre-commit hooks (`paper-preflight`, `paper-preflight-pdf`).
- VS Code extension in `editors/vscode` (also Cursor and VSCodium).
- Overleaf bookmarklet on the web page (works on free plans).

### Accuracy

- Measured on 59 ICLR 2025, NeurIPS 2024 and ICML 2024 papers, camera-ready versus the same source rebuilt in review
  mode ([eval/results.md](eval/results.md)): 52 of the 59 anonymous builds still contained at least one real leak.

[Unreleased]: https://github.com/longvandt/paper-preflight/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/longvandt/paper-preflight/releases/tag/v0.1.0
