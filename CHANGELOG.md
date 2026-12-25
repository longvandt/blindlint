# Changelog

All notable changes to blindlint. Versions follow [semantic versioning](https://semver.org); until 1.0, a minor
version (0.2, 0.3) may change rule codes, options or the config file.

## [Unreleased]

### Changed

- Web page: no score is shown while references are still being checked. A loading card stands in its place, so a high
  score from the quick checks alone cannot be taken for the final one. "No problems found" waits for the references
  too, and a failed reference check is reported above the score instead of below the findings.

## [0.2.4] - 2026-12-25

### Added

- CITE014: a PDF, or LaTeX that cites something, from which no reference could be read gets a warning, and the report
  lists the references as not checked. It used to say "no problems found".
- A reference no database knows (CITE002) names the paper that was probably meant when one by the same authors, in the
  same year, has a similar title: "LIAR: A Benchmark Dataset ..." for "“Liar, Liar Pants on Fire”: A New Benchmark
  Dataset ...". It stays a warning.

### Fixed

- A numbered reference list whose heading cannot be read is found by its labels [1], [2], [3]. PDFs made with some
  Vietnamese LaTeX fonts extract "TÀI LIỆU THAM KHẢO" as "TÀI LI)U THAM KH+O", and the whole list was skipped.
- DOIs and URLs broken by a line break before a word ("10.18653/v1/2023." + "findings-emnlp.900") are read whole
  instead of being reported as unregistered.
- Vietnamese author lists: "và" separates the last author, and "và các cộng sự" is read as "et al.".
- In a PDF or `\bibitem` list, an author who shares only a family name with the paper's authors is reported when the
  title differs too (CITE003).

## [0.2.3] - 2026-12-12

### Added

- TREC and TRECVID papers are looked up in NIST's own publication lists (a new `nist` source): the TREC browser
  (also in the web page) and, from the command line, the TRECVID workshop pages up to 2023. Their author lists are
  checked too.
- References that no database knows are checked by their link: Hugging Face models and datasets and GitHub
  repositories through their APIs (the Hugging Face one also in the web page), any other page from the command
  line by its title. A page with the cited title counts as verified.
- Theses, dissertations and books are recognised from their front matter (in English, Vietnamese and a dozen other
  languages) and get only the reference checks: no anonymity, page-limit, numbers or notation checks, and no
  readiness score. The report says so and why. Override with `--as paper|thesis|book`, `document` in
  `blindlint.toml` or the MCP tool, or one click in the web page. JSON output has `document_types`.

### Fixed

- Line-break hyphens marked `\x02` by some extractors, model ids (`openai/whisper-` + `large-v3`) and URLs broken
  after `_` or a host name's dot are read whole.
- PDF reference lists under a heading in another language are found: "TÀI LIỆU THAM KHẢO" (Vietnamese),
  "Literaturverzeichnis", "Références", "Referências", "Daftar Pustaka", "参考文献" and others. A Vietnamese master's
  thesis with 61 references had 9 checked, those of a paper in its appendix.
- Every reference list in a PDF is read, not only the first: a thesis with the papers it is built on in an appendix
  has each paper's list checked too ("reference [3], list 2"). A list ends at a page that no longer continues it, so
  a letter or title page after the last reference is not glued onto it. "PHỤ LỤC" and other appendix headings end a
  list.
- DOIs and URLs broken by a PDF line break are read whole: "10." + "1007/...", "emnlp-" + "main.213" (the hyphen is
  kept), "10 . 21437 / Interspeech.2022-218", "https:" + "//...".
- Titles of IEEE-style entries without quotes ("V. Srivastav et al., Open asr leaderboard: ..., 2025. arXiv: ...")
  are read instead of "Available: https://...".
- Author names mangled by PDF text extraction are mended before they are compared: "Lewei Y ao", "Terashima-Mar ín",
  "Z. Liet al." (11 false "not among its authors" warnings on one thesis).
- A DOI whose Crossref record has a shortened title ("BLEU", "MakeltTalk") is no longer reported as belonging to a
  different work when every cited author is on the record, in the same year.

## [0.2.2] - 2026-12-09

blindlint is listed in the official MCP Registry, and online reference checks are faster: about 96 s → 41 s for a
24-reference paper in the web page.

### Added

- `server.json` and a release step that lists blindlint in the official
  [MCP Registry](https://registry.modelcontextprotocol.io) as `io.github.longvandt/blindlint`. The registry checks
  that the PyPI description names the server, so this needs a release whose README carries the `mcp-name` line.

### Changed

- Several references are looked up at once (command line, MCP server and web page). Each database still gets one
  request at a time, at the pace it asks for, and the results are the same as one at a time.
- The web page keeps database answers in your browser for a month (Cache API; nothing is uploaded), so checking the
  same paper again only asks about references that changed. A request that takes over 15 s is given up.

### Fixed

- Without an API key, a Semantic Scholar 429 ("too many requests") is no longer retried after a pause; its shared
  anonymous pool refuses most requests, and the web page spent about half of its time waiting to ask again.
- With a `contact` email, Crossref is asked at most 3 times per second, its current limit for the polite pool (was 4).

## [0.2.1] - 2026-12-09

References read from PDFs are cleaner, so the online reference checks look up fewer non-references.

### Fixed

- Reading references from a PDF: running headers and footers ("Published as a conference paper at ICLR 2021", a
  journal's short title or author list) are no longer glued onto a reference or read as a reference of their own, so
  the online checks no longer look them up. Appendix headings such as "A. Object Detection Baselines" and ICLR's small
  capitals now end the list, alphabetic labels like `[ADG+16]` split entries, and wrapped lines that start with a
  number ("7. IEEE, 2017.") no longer turn an author-year list into one giant entry.

## [0.2.0] - 2026-12-08

AI assistants can now run blindlint, and the project can be cited.

### Added

- `blindlint mcp`: an MCP server over stdio with five tools (`check_paper`, `check_latex`, `find_venue`,
  `list_rules`, `notation_table`), so Claude, Codex, Gemini CLI, Cursor and VS Code can run the checks. No new
  dependencies.
- A Claude Code plugin (`/plugin marketplace add longvandt/blindlint`) with the MCP server and a `check-paper` skill,
  and a Gemini CLI extension (`gemini-extension.json`). Setup for each client: [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md#ai-assistants-mcp).
- `CITATION.cff` (GitHub's "Cite this repository" button) and `.zenodo.json`, so each release gets a DOI on Zenodo.
- A conda-forge recipe in [`packaging/conda-forge/`](packaging/conda-forge/), not yet submitted.
- PyPI version badge and a "Citing" section in the README.

### Changed

- Web page: nothing runs until you press "Check my paper". Changing the file or a setting afterwards greys out the
  old report and asks you to check again.
- Web page: "Check my references online" is on by default and is now step 2, marked Recommended.
- Web page: with references on, the fast checks show first; a loading card at the end of the report and a floating
  chip show the reference progress, and "Share the report" appears only when everything is done. If the lookup
  fails, the rest of the report stays.

## [0.1.0] - 2026-12-06

First release. 42 rules, 187 venues, a command line tool, a web page that runs in your browser, and plugins for the
tools papers are written in.

### Main checks

- **Anonymity for double-blind review** (ANON001-ANON008): an author block that is not anonymous, an author name in
  the PDF metadata, acknowledgements and funding, links to your own GitHub or homepage and to file hosts that log
  visitors, "in our previous work [12]", emails, a template left in camera-ready mode, and any name or affiliation
  you list with `--identity`.
- **Venue rules with a source** (PAGE001-PAGE003, WORD001-WORD002): page limits, total page caps, appendix rules,
  required sections and word limits for 187 venues. Each venue is a data file with a link to the official call and
  the date it was checked: 182 checked against the official call (14 of them through an archived copy), 5 generic
  workshop entries unverified. Venues whose rules come from an older call are flagged as possibly out of date. The
  data is also published as JSON with a schema in [`venues/`](venues/).
- **Numbers that match your result files** (NUM001-NUM008): numbers marked with `\pfnum` that drifted from your
  JSON, JSON Lines, CSV or TensorBoard files, and, with no setup, an abstract and body that disagree or a table
  value with fewer decimals than its column.

### More checks

- **References** (CITE001-CITE013, opt-in `--online`): references that do not exist, wrong authors, titles, years or
  venues, DOIs that resolve nowhere, retracted papers, related work you may have missed, and your self-citation rate.
- **Math notation** (NOT001-NOT008): symbols used before they are defined, one symbol with two meanings, mixed
  styles; `blindlint notation` writes the notation table.
- **Readiness score** from 0 to 100 and a Markdown report you can paste into an AI chat
  (`--format markdown --for-ai`).

### Ways to run it

- Command line: `blindlint check` on PDFs, `.tex` files, LaTeX folders, `.zip` projects, Git repositories and
  Overleaf links.
- Web page at <https://longvandt.github.io/blindlint>: runs in the browser with Pyodide, so the PDF never leaves your
  computer. `blindlint ui` opens the same page locally.
- GitHub Action (`longvandt/blindlint@v0.1.0`), pre-commit hooks (`blindlint`, `blindlint-pdf`), a VS Code extension
  in `editors/vscode`, and an Overleaf bookmarklet on the web page.

### Accuracy

Precision measured by hand on 59 ICLR 2025, NeurIPS 2024 and ICML 2024 papers, camera-ready PDFs and the same
sources rebuilt in review mode, and on public reference-checking sets; see [Accuracy](README.md#accuracy). Rules
without a measurement are marked experimental in the [checks table](README.md#checks). Not yet measured on real
anonymous submissions.

[Unreleased]: https://github.com/longvandt/blindlint/compare/v0.2.4...HEAD
[0.2.4]: https://github.com/longvandt/blindlint/releases/tag/v0.2.4
[0.2.3]: https://github.com/longvandt/blindlint/releases/tag/v0.2.3
[0.2.2]: https://github.com/longvandt/blindlint/releases/tag/v0.2.2
[0.2.1]: https://github.com/longvandt/blindlint/releases/tag/v0.2.1
[0.2.0]: https://github.com/longvandt/blindlint/releases/tag/v0.2.0
[0.1.0]: https://github.com/longvandt/blindlint/releases/tag/v0.1.0
