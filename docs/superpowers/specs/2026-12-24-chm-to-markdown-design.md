# CATIA V5 Automation CHM to Markdown: design

Status: approved 2026-12-24.

## Goal

Turn the CATIA V5 Automation help file (CHM) into Markdown that an AI can search and quote
accurately. The output must also be a clean input for a later RAG project.

**Success:** no API member, object relationship or macro is lost, and one lookup leads from a
method name to its signature, parameters and example.

**Not in this project:** embeddings, vector database, MCP server, merging several releases,
rewriting Dassault Systèmes' text.

## Decisions

| Topic | Decision | By |
|---|---|---|
| Input | V5-6R2025 only, as the golden input | User |
| Other releases | Not supported; limitation stated in README, output and at run time | User |
| Parameters | CHM order: `Sketch iSketch` | User |
| RAG | Separate project | User |
| Testing | Test at every milestone and breaking change; commit only when passing | User |
| Repo contents | Converter and tests only; CHMs and converted text are git-ignored (DS copyright) | Default, not objected to |
| Page size | One file per object, one `###` heading per member | Default, shown in preview |

## Approaches considered

1. **CATIA-aware converter (chosen).** Parses API pages into fields, then writes Markdown.
2. Generic conversion (e.g. pandoc). Less code, but loses types and inheritance (written by
   JavaScript) and the object trees (drawn with images).
3. Straight into a database. Ties the parsing to one RAG stack and is hard to review by eye.

## Version limitation

| Input | Behaviour |
|---|---|
| The golden V5-6R2025 file (SHA-256 below) | Converts; full count checks apply |
| Other file with the same page layout (e.g. R2022) | Converts with an "untested release" warning |
| Older layout (R19, R2017) | Stops with a clear error |

SHA-256: `92a62eff5dc8336ce629a4e62762fa779daa18ac3118ac9b111cb05403249d6b`

Consequences to state in the README and INDEX.md:
- The docs describe R2025. Code based on them may call members missing from an older CATIA.
- Compared with the R19, R2017 and R2022 files, about 57 members and 2 object types are absent
  from R2025.
- The "What's New" pages, converted as guides, list additions by release.

## Output

    output/
      INDEX.md      navigation, release, limitation, copyright notice
      members.tsv   object, member, kind, signature, summary, file
      api/<Framework>/<Object>.md
      guides/<Section>/<Page>.md + images/
      samples/<Section>/*.CATScript, *.catvbs

Every Markdown file starts with front matter, which RAG tools can use as filters:

    ---
    object: Pad
    kind: object
    framework: PartInterfaces
    inherits: [Prism, SketchBasedShape, Shape, AnyObject]
    release: V5-6R2025
    source: generated/interfaces/PartInterfaces/interface_Pad_13505.htm
    ---

Otherwise the pages look like the reviewed preview, minus version notes.

## Findings from the full R2025 trial

| Finding | Handling |
|---|---|
| 1,505 types and 10,363 members parsed; 3 typedefs failed | Add a typedef template |
| 1 dead link in 11,460 API links | Resolve or degrade to plain text |
| 65 pages contain object trees drawn with images | Rebuild as nested lists from the connector images |
| 177 "Source" pages show macros; 34 have no matching macro file | Skip duplicates, keep the 34 |
| Attribute master index is 1.5 MB of repeated entries | Skip; settings pages hold the content |
| 15 of 674 guide pages failed (no title, odd markup) | Handle: fall back to file name, skip banners |
| A few unescaped tags such as `<b>` in the text | Escape or convert |

## Milestones

Each milestone ends with its tests passing, then one commit. Nothing failing is committed. If a
later change could break earlier work, the whole suite runs again before committing.

| # | Build | Tests that must pass |
|---|---|---|
| 1 | Extract with `hh.exe`; version check; .gitignore; README | Golden file accepted; older layout refused; failed extraction reported |
| 2 | API parser: signatures, parameters, examples, inheritance | Small invented HTML fixtures; 1,505 types and 10,363 members on the golden file |
| 3 | API Markdown and members.tsv | Expected output for one page of each kind; no dead API links |
| 4 | Guides, images, samples, object trees | Expected output for a use case and a tree page; every page converted or on the skip list |
| 5 | INDEX.md and command line | Whole run: no lost vocabulary, leftover HTML, bad characters or dead links; two runs give identical output |

Fixtures are written by hand so no Dassault Systèmes text enters git. Golden-file tests are
skipped, visibly, when the CHM is absent.

## Technology

Python 3, `beautifulsoup4`, `markdownify`, `pytest`. Windows only, because of `hh.exe`.
Usage: `python -m chm2md V5Automation-V5-6R2025.chm -o output`

## Handover to the RAG project

- One chunk per `###` member, prefixed with its object name, framework and summary.
- Enumerations and object overviews are one chunk each; guides split on headings.
- Front matter becomes metadata filters.
- Retrieval must combine keyword and vector search: names such as `AddNewPad` need exact matching.
