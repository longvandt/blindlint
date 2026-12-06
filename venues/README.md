# Venue rules as JSON

Page and word limits, review type and required sections for 187 conferences, journals and workshops, as
published in their official calls for papers. Free to reuse in other tools (MIT license, like the rest of the
repository).

- `<key>.json`: one venue, e.g. [`iclr.json`](iclr.json). `key` is the name people type, without a year.
- [`all.json`](all.json): every venue in one array.
- [`schema.json`](schema.json): JSON Schema (draft 2020-12) describing every field.

Each file says where its numbers come from (`source`, the official call), which edition (`rules_year`) and when
someone last checked them (`checked`; empty means unverified). `archive` is set when the official page could not be
read and an archived copy was checked instead. Calls change every year: treat a file whose `checked` date is more
than a year old, or whose `rules_year` is behind the current year, as possibly out of date. `blindlint venues --stale`
lists those.

These files are generated from the TOML files in
[`src/blindlint/venues/data/`](../src/blindlint/venues/data/) by `blindlint venues --export-json venues/`, and CI
fails if they drift. To fix a venue, edit its TOML file: see
[CONTRIBUTING.md](../CONTRIBUTING.md#adding-or-fixing-a-venue).

Raw URL for scripts: `https://raw.githubusercontent.com/longvandt/blindlint/main/venues/all.json`
