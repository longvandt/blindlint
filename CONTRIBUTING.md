# Contributing to paper-preflight

Thanks for helping. Bug reports, venue updates and new rules are all welcome.

## Reporting a problem

The most useful report is a false positive (a warning on something that is fine) or a miss (a leak or limit
violation that preflight did not catch). Please include:

- the command you ran and the venue you chose,
- the output of `preflight --version` (or the commit you installed from),
- a minimal LaTeX snippet or a one-page PDF that reproduces it.

Please do not attach a real paper under review. Cut it down to the few lines that trigger the problem, and replace
names and affiliations with placeholders.

## Proposing a change

You do not need write access to this repository. The usual GitHub flow works:

1. Fork the repository to your account and clone your fork.
2. Create a branch: `git checkout -b fix-acl-page-limit`.
3. Make the change, with a test (see below).
4. Push the branch to your fork and open a pull request against `main`.

`main` is protected: every change goes through a pull request, and CI (tests on Python 3.10 to 3.13, lint, and a run
of the GitHub Action on the demo paper) has to pass before it can merge.

## Development setup

```bash
python -m pip install -e ".[dev]"
pytest -q                                   # tests
ruff check src tests examples               # lint
ruff format src tests examples              # format (CI runs `ruff format --check`)
```

Try your change on the demo paper:

```bash
preflight check examples/leaky-paper.pdf --venue iclr
```

Tests build small PDFs on the fly with `reportlab`, so you rarely need to commit a binary file. Look at
`tests/test_anonymity.py` and `tests/test_pages_and_cli.py` for examples.

## Adding or updating a venue

Venues live in `src/paper_preflight/venues.py`. Calls for papers change every year, so each entry records where its
numbers come from:

- `max_pages`: the main-text limit at submission time.
- `exempt_headings`: sections that may sit between the main text and the references without counting
  (for example "Ethics Statement").
- `required_sections`: sections the venue requires, such as ACL's "Limitations".
- `source`: the link to the official call for papers or author guidelines.
- `checked`: the date you checked the numbers against `source` (YYYY-MM-DD).
- `rules_year`: the edition the numbers come from.

Please always link the official page, not a blog post or a template README, and say in the pull request what changed
compared with the previous edition. Add a test in `tests/test_pages_and_cli.py` if the venue introduces something new,
such as a new exempt heading.

## Adding a rule

A rule is a function that takes a `Document` and a `Context` and yields `Finding`s, registered with the `@rule`
decorator from `paper_preflight.registry`. Built-in rules live in `src/paper_preflight/rules/`; see `anonymity.py`
and `pages.py` for the pattern.

- Rule ids are a module prefix and a number, such as `ANON009` or `PAGE003`. Do not reuse or renumber existing ids,
  because people disable rules by id in their config.
- Every finding should say what was found, where, and how to fix it, in plain words.
- Prefer missing a rare case to warning on correct papers. False positives are what make people stop using a linter.
- Add tests for both a case that should fire and a near miss that should not.

Larger modules can live in their own package: expose a module under the `paper_preflight.rules` entry-point group and
importing it will register its rules. `docs/DESIGN.md` explains the architecture.

## Licence

By contributing you agree that your contributions are released under the [MIT License](LICENSE).
