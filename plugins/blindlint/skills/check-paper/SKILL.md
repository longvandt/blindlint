---
name: check-paper
description: Check an academic paper (PDF, LaTeX project, .tex, .zip, .bib, Overleaf or Git link) before double-blind submission with blindlint, then help fix what it finds. Use when someone asks to check, lint or pre-flight a paper, whether it is anonymous, within the venue's page or word limit, or whether its references exist.
---

# Check a paper with blindlint

blindlint finds what gets papers desk-rejected or de-anonymized: author names, affiliations and self-revealing links
in the text, metadata or author block; page and word limits and required sections for 187 venues, each tied to the
official call; numbers that drifted from result files; and, when asked, references that do not exist.

## 1. Collect the inputs

- **The paper.** A path to a PDF, `main.tex`, a LaTeX project folder, a `.zip`, a `.bib`, or a Git or Overleaf link.
  If the user has both the PDF and the source, check both: page limits and metadata need the PDF, line numbers need
  the source.
- **The venue**, e.g. ICLR, NeurIPS, ACL. Look up the key with the `find_venue` tool (or `blindlint venues WORD`).
  For a venue that is not built in, ask for the page limit and pass `max_pages`.
- **The authors' names, affiliations and handles** (`identity`). Without them, blindlint only finds generic leaks.
  Ask once. If a `blindlint.toml` sits next to the paper, it already has them; do not ask again.
- Ask before using `online=true`: it sends reference titles (never the paper) to Crossref, DBLP, Semantic Scholar,
  OpenAlex and arXiv, and takes a minute or more.

## 2. Run the check

Use the `check_paper` tool from the blindlint MCP server, with an absolute path:

```
check_paper(path="/abs/path/paper.pdf", venue="iclr", identity=["Jane Doe", "Example University"])
```

For LaTeX that is only in the chat, use `check_latex(tex=..., ...)`.

If the MCP tools are not available, run the command line instead (install with `pip install blindlint` or use
`uvx blindlint`):

```bash
blindlint check /abs/path/paper.pdf --venue iclr --identity "Jane Doe" --identity "Example University" --format markdown
```

## 3. Report and fix

- Lead with the readiness score and the errors: errors are what gets a paper desk-rejected or de-anonymized.
- Go through "What lowers the score" from the biggest item down. For each finding, say in one sentence why it
  matters and give the exact fix: the LaTeX change, the sentence rewritten, or the option to set.
- If the source is in the workspace and the user agrees, make the edits, then run the check again to confirm.
- Say when a finding looks like a false alarm, and how to silence it (`ignore=["RULE"]` or `--allow-url`).
- Do not invent problems the report does not list, and do not rewrite parts of the paper that are fine.
- If the report says the venue's rules are unverified or may be out of date, tell the user and link the official call.
