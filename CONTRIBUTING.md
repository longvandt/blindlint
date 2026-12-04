# Contributing

```bash
pip install -e ".[dev]"
pytest
ruff check src tests examples && ruff format --check src tests examples
```

Bug reports with a false positive or a missed leak are the most useful thing you can send. A minimal LaTeX
snippet or a one-page PDF that reproduces it is perfect.

## Adding or fixing a venue

Every venue is one small TOML file in [`src/paper_preflight/venues/data/`](src/paper_preflight/venues/data/).
The file name is the key people type (`--venue iclr` reads `iclr.toml`). No Python is needed.

1. Open the official call for papers or author guide of the latest edition. Do not copy numbers from a deadline
   tracker or an older call.
2. Copy a similar venue's file, or start from this one:

   ```toml
   name = "AAAI"                       # short name shown in reports
   full_name = "AAAI Conference on Artificial Intelligence"
   fields = ["ai", "ml"]               # first one decides the group it is listed under
   rules_year = "2027"                 # edition the numbers come from
   review = "double-blind"             # double-blind, single-blind or open
   max_pages = 7                       # main text, before references; leave out if there is no page limit
   max_total_pages = 9                 # optional: cap on the whole PDF, references included
   appendix_counts = true              # optional: appendices count toward max_pages (default false)
   exempt_headings = ["Ethics Statement"]  # optional: sections after the main text that do not count
   aliases = ["aaai-conf"]             # optional: other names people type, lowercase, no year
   source = "https://aaai.org/conference/aaai/aaai-27/submission-instructions/"
   checked = "2026-12-04"              # the day you read `source`; leave out if you did not
   notes = "7 pages of content and 9 in total; pages 8 and 9 may hold only references."

   [[required_sections]]               # optional, repeatable
   heading = "Limitations"
   severity = "error"                  # error, warning or info
   why = "ARR desk rejects papers without a section titled \"Limitations\"."
   ```

   Fields: `ml`, `nlp`, `cv`, `ai`, `robotics`, `speech`, `data-mining`, `ir`, `databases`, `systems`,
   `networking`, `security`, `se`, `hci`, `graphics`, `theory`, `medical`. Set `kind = "journal"` for a journal.

3. If you could not read the official page, leave out `checked` and start `notes` with "Unverified:" and where the
   numbers came from. Unverified venues are labelled as such in the CLI, the web page and the docs.
4. A single-blind venue (`review = "single-blind"`) turns the anonymity checks off, so be sure about it.
5. Check the file and regenerate the venue list:

   ```bash
   preflight venues --validate src/paper_preflight/venues/data/aaai.toml
   preflight venues --markdown > docs/VENUES.md
   pytest tests/test_venues.py
   ```

6. Open a pull request with the link you used. One venue per pull request is easiest to review.

CI runs `preflight venues --validate` on every file and fails if `docs/VENUES.md` is out of date.

How a limit is checked: the main text ends at the first heading, alone on its line, that the venue does not count
(References and Bibliography always; Appendix and Supplementary Material unless `appendix_counts = true`; plus
`exempt_headings`). PAGE001 compares that with `max_pages`, and PAGE003 compares the whole PDF with
`max_total_pages`.
