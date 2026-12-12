# Using blindlint where you write

blindlint is one command, `blindlint check`. This page shows how to run it from the places where papers get
written: Overleaf, VS Code, a Git pre-commit hook, GitHub, and AI assistants. Every route runs the same checks and reads the same
`blindlint.toml`, so set the venue and your names once:

```toml
# blindlint.toml, next to main.tex
venue = "iclr"
identity = ["Your Name", "Your University", "your-github-handle"]
```

## Overleaf

Overleaf has no plugin system, so there are three ways in. Pick the first that fits.

### 1. The bookmarklet (any plan, nothing to install)

Open the [web demo](https://longvandt.github.io/blindlint/) and drag the **Check with blindlint** button
to your browser's bookmarks bar. Then, with a project open in Overleaf, click the bookmark.

What happens: the bookmark runs a few lines of JavaScript on the Overleaf page. They download the project source
with your own Overleaf login (the same request as **Menu > Download > Source**), open the demo page in a new tab and
pass the zip to it. The demo checks it inside your browser with Pyodide. The project is never sent to any server other
than Overleaf, and the demo page only accepts a file from the tab that opened it. It works on free plans and on
self-hosted Overleaf (Community Edition and Server Pro), because it does not need Git access.

The bookmarklet checks the LaTeX source. To also check the compiled PDF (its metadata, the page count), download the
PDF from Overleaf and drop it on the same page.

### 2. Overleaf's Git integration (premium plans)

If the project owner has a premium plan, every Overleaf project is a Git repository. Create a Git token in Overleaf
under **Account Settings > Git integration**, then:

```bash
export OVERLEAF_TOKEN=olp_...        # once per shell; never put it in blindlint.toml
blindlint check https://www.overleaf.com/project/<project-id> --venue iclr
```

The project link from your browser's address bar works, and so does the `https://git.overleaf.com/<project-id>` link
from **Menu > Git**. blindlint clones the project into a temporary folder, checks it, and deletes the copy. The token
goes to Git through a one-off credential helper, so it does not appear in the process list or in any file. For
self-hosted Server Pro use the `https://<your-server>/git/<project-id>` link.

With **GitHub sync** (also premium), the project lives in a GitHub repository too, so the
[pre-commit hook](#pre-commit) and the [GitHub Action](#github-actions) work on it.

### 3. Download the source

**Menu > Download > Source** gives you a zip. Check it as it is:

```bash
blindlint check my-paper.zip --venue iclr
```

Or drop the zip on the [web demo](https://longvandt.github.io/blindlint/).

Overleaf's read-only and edit share links (`overleaf.com/read/...`) only open in a browser, so the command line cannot
use them; blindlint says so and points here.

## Git repositories and links

`blindlint check` takes a link anywhere it takes a path:

```bash
blindlint check https://github.com/me/paper                       # the whole repository; main.tex is found for you
blindlint check https://github.com/me/paper/tree/main/submission  # one folder on one branch
blindlint check https://gitlab.com/group/paper/-/tree/main/tex    # GitLab, Bitbucket and Codeberg links work too
blindlint check git@github.com:me/private-paper.git               # SSH, with your usual keys
blindlint check https://example.org/camera-ready.pdf              # a PDF, .zip or .tex on the web
blindlint notation https://github.com/me/thesis                   # the notation table works the same way
```

Private repositories use whatever Git sign-in you already have (SSH keys, a credential helper, `gh auth`). A
`blindlint.toml` inside the fetched project is used when there is none in your current folder. With no path at all,
`blindlint check` checks the current folder.

## VS Code

The extension in [`editors/vscode`](../editors/vscode) runs `blindlint check` whenever you save a `.tex`, `.bib`,
`.sty` or `blindlint.toml` file, and shows the findings as squiggles and in the Problems panel, on the line they are
about, with the hint in the hover. The status bar shows the count of errors and warnings; click it to check again.
Findings about the PDF, which have no source line, go to the **blindlint** output panel.

1. Install the checker: `pip install blindlint`.
2. Install the extension. Until it is on the Marketplace, download `blindlint.vsix` from the latest
   [CI run](https://github.com/longvandt/blindlint/actions/workflows/ci.yml) (the `vscode-extension` artifact)
   or build it with `cd editors/vscode && npm ci && npm run package`, then run
   **Extensions: Install from VSIX...** in VS Code (Cursor and VSCodium too).
3. Open the folder that holds your paper.

Settings (`blindlint.*`): `executable` (full path if `blindlint` lives in a virtual environment), `paper` (the
main file or folder when it is not the workspace root), `venue`, `args` (extra arguments, such as
`["--ignore", "NUM005"]`), `runOnSave`, `showNotes`.

It works next to LaTeX Workshop; the two do not interfere.

## pre-commit

With [pre-commit](https://pre-commit.com), add this to `.pre-commit-config.yaml` in your paper's repository:

```yaml
repos:
  - repo: https://github.com/longvandt/blindlint
    rev: v0.2.3          # `pre-commit autoupdate` moves it to the latest release
    hooks:
      - id: blindlint
        args: [--venue, iclr]                # and a folder, such as `paper/`, if main.tex is not at the top
      # - id: blindlint-pdf            # also check PDFs you commit
```

Then `pre-commit install`. From now on a commit that touches a `.tex`, `.bib`, `.sty`, result file or
`blindlint.toml` checks the whole paper first and stops on errors. Add `--fail-on, warning` to the args to be stricter,
and `git commit --no-verify` skips the check once.

## GitHub Actions

See [GitHub Action](../README.md#github-action) in the README: the action annotates each finding on the line of the pull
request it is about.

## AI assistants (MCP)

`blindlint mcp` runs blindlint as an [MCP](https://modelcontextprotocol.io) server, so an AI assistant can check
your paper while you work on it and then help you fix what it finds. It speaks MCP over stdio and needs no extra
packages. The server runs on your computer and reads the paper from disk, like `blindlint check`; the paper is not
uploaded anywhere. With `online=true` it sends reference titles to the lookup services, as `--online` does.

It gives the assistant five tools: `check_paper` (a file, folder, `.zip`, Git or Overleaf link), `check_latex`
(LaTeX pasted in the chat), `find_venue`, `list_rules` and `notation_table`.

Every setup below starts the server with [uv](https://docs.astral.sh/uv/)'s `uvx blindlint mcp`, which fetches
blindlint on first use. If you installed it with `pip install blindlint`, use `blindlint` as the command and `mcp`
as the only argument instead.

`uvx` keeps the version it fetched first. To move to a new release, run `uvx blindlint@latest --version` once (or
`uv cache clean blindlint`), then restart the assistant. The Claude Code plugin and the Gemini extension ask for the
newest release themselves after you update them (`/plugin marketplace update blindlint`,
`gemini extensions update blindlint`).

### Claude Code

Install the plugin. It adds the MCP server and a `/blindlint:check-paper` skill that asks for the venue and your
names, runs the check and walks you through the fixes:

```
/plugin marketplace add longvandt/blindlint
/plugin install blindlint@blindlint
```

Or add only the server: `claude mcp add blindlint -- uvx blindlint mcp`.

### Claude Desktop, Cursor, Windsurf and other `mcpServers` clients

Add this to the client's MCP config (Claude Desktop: **Settings > Developer > Edit Config**; Cursor:
`~/.cursor/mcp.json`):

```json
{
  "mcpServers": {
    "blindlint": { "command": "uvx", "args": ["blindlint", "mcp"] }
  }
}
```

### VS Code (GitHub Copilot agent mode)

`.vscode/mcp.json` in your paper's folder:

```json
{
  "servers": {
    "blindlint": { "type": "stdio", "command": "uvx", "args": ["blindlint", "mcp"] }
  }
}
```

### OpenAI Codex CLI

```bash
codex mcp add blindlint -- uvx blindlint mcp
```

Reference lookups (`online=true`) can take longer than Codex's default 60-second tool timeout; raise it in
`~/.codex/config.toml` with `tool_timeout_sec = 300` under `[mcp_servers.blindlint]`.

### Gemini CLI

```bash
gemini extensions install https://github.com/longvandt/blindlint
```

The extension adds the MCP server and the same instructions as the Claude Code skill. Or add only the server:
`gemini mcp add blindlint uvx blindlint mcp`.

### ChatGPT, Gemini and Grok on the web

Their web apps only connect to MCP servers on the internet. blindlint does not run one, because that would mean
uploading unpublished papers to a server. Use the [web page](https://longvandt.github.io/blindlint/), which checks
the paper inside your browser, or run `blindlint check paper.pdf --format markdown --for-ai` and paste the report
into the chat: it starts with a request asking the assistant to explain and fix each finding.
