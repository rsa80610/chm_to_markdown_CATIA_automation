# chm2md

Converts the Dassault Systèmes CATIA V5 Automation help file (CHM) into Markdown that an AI can
search and quote. The design is in
[docs/superpowers/specs](docs/superpowers/specs/2026-12-24-chm-to-markdown-design.md).

## Usage

    pip install .
    python -m chm2md V5Automation-V5-6R2025.chm -o output

This takes about a minute. The output folder must be empty or not exist yet. Start at
`output/INDEX.md`; it explains how to look things up.

| Output | Content |
|---|---|
| `INDEX.md` | Lookup guide, and lists of all types, guides and samples |
| `members.tsv` | One row per method or property: object, signature, summary, file |
| `api/<Framework>/<Object>.md` | One page per type, one heading per member |
| `guides/<Section>/<Page>.md` | Articles, use cases, object trees, settings and release news |
| `samples/<Section>/` | Sample macros |

## Version limitation

The converter is built for, and verified on, **V5-6R2025** only.

| Input | Result |
|---|---|
| The verified V5-6R2025 file | Converts |
| Another file with the same page layout, e.g. V5-6R2022 | Converts, with an "untested release" warning |
| Older layouts, e.g. V5R19 and V5-6R2017 | Refused |

The output describes R2025. It can mention members an older CATIA lacks, and it omits about 57
members and 2 object types that were removed before R2025.

## Requirements

Windows (extraction uses its built-in `hh.exe`) and Python 3.11 or later.

## Tests

    pip install -e .[test]
    pytest -n 4

Tests on real help files look for `V5Automation-<release>.chm` in the folder above the repo, or in
`CATIA_CHM_DIR`, and are skipped if absent. The extracted V5-6R2025 file is kept in
`.pytest_cache` (git-ignored) so later runs are fast.

## Copyright

The help files and anything converted from them are copyright Dassault Systèmes. Both are
git-ignored; do not commit them.
