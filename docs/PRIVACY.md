# Your paper stays private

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
- **Check it yourself.** MIT-licensed, about 10,000 lines of plain Python. Read [`ui.py`](../src/blindlint/ui.py) and
  the [network code](../src/blindlint/citations/http.py), or [host the web page yourself](../README.md#host-the-web-page-yourself)
  with your own copy of Pyodide (`--pyodide-url`).

## How a check runs

 A PDF is read with [`pypdf`](https://pypdf.readthedocs.io) (text, links, metadata); LaTeX is
read as source, following `\input`/`\include` and expanding your macros. Layout rules find the author block,
references, appendix and acknowledgements, so the page count covers only the main text. Each check is a small
function with an ID in [`src/blindlint/rules/`](../src/blindlint/rules/); venue rules come from one data file per
venue ([`venues/data/`](../src/blindlint/venues/data/)); the score is plain arithmetic
([table](../README.md#readiness-score-and-report)).
