# chm2md

**English** | [繁體中文](README.zh-TW.md)

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)
![Platform: Windows](https://img.shields.io/badge/platform-Windows-lightgrey.svg)

Convert the CATIA V5 Automation help file (`.chm`) into Markdown that people, AI assistants and
search tools can read.

> **You need your own copy of the help file.** This repository contains only the converter, not
> Dassault Systèmes documentation. See [License and copyright](#license-and-copyright).

## Contents

- [Why](#why)
- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Usage](#usage)
- [Output](#output)
- [Supported releases](#supported-releases)
- [Troubleshooting](#troubleshooting)
- [Development](#development)
- [Contributing](#contributing)
- [License and copyright](#license-and-copyright)

## Why

The CATIA V5 Automation reference comes as compiled HTML Help, a format that AI assistants and
modern search tools cannot read. Generic converters lose information that matters here: links and
inheritance are written by JavaScript, and the object diagrams are assembled from small pictures.

chm2md understands how this particular help file is built, so that a method name leads to its
signature, parameters and example, and the relationships between objects survive as text.

## Features

- **API reference:** one page per object, collection or enumeration, with signatures, parameters,
  examples and inheritance.
- **Member index:** `members.tsv` lists every property and method, for exact name lookup.
- **Object diagrams as text:** picture-based diagrams become nested lists with links.
- **Guides and samples:** articles, use cases, images and ready-to-run sample macros.
- **Ready for RAG:** metadata at the top of every Markdown page, and one heading per API member.
- **Repeatable:** converting the same file twice gives identical output.

chm2md is not a general CHM converter, and it does not include embeddings, a vector database or a
chatbot.

## Requirements

- Windows, because extraction uses its built-in `hh.exe`
- Python 3.11 or later
- The CATIA V5 Automation help file, `V5Automation.chm`, from your own CATIA V5 installation

## Installation

```powershell
git clone https://github.com/rsa80610/chm_to_markdown_CATIA_automation.git
cd chm_to_markdown_CATIA_automation
python -m venv .venv
.venv\Scripts\python -m pip install .
```

## Usage

```powershell
.venv\Scripts\python -m chm2md V5Automation-V5-6R2025.chm -o output
```

| Argument | Meaning |
|---|---|
| `chm` | The help file to convert |
| `-o`, `--output` | Folder to create. It must be empty or not exist yet |

A conversion takes about a minute. Then open `output/INDEX.md`, which explains how to look things up.

Include the release in the file name, as above. The output is labelled from it, unless the file is
the verified one, which is recognised by its content.

## Output

```text
output/
├── INDEX.md                        how to look things up; lists all types, guides and samples
├── members.tsv                     one row per property or method
├── api/<Framework>/<Object>.md     API reference
├── guides/<Section>/<Page>.md      articles, use cases, object diagrams, settings, release news
└── samples/<Section>/              sample macros
```

An API page looks like this (invented example):

````markdown
---
object: Box
kind: object
framework: DemoInterfaces
inherits: [Shape, AnyObject]
release: V5-6R2025
source: generated/interfaces/DemoInterfaces/interface_Box_1.htm
---

# Box (Object)

## Methods

### SetSize

```vb
Sub SetSize(double iLength)
```

Sets the size of the box.

**Parameters:**
- `iLength`: The length in millimetres.
````

Parameters keep the order used in the help file: type first, then name.

## Supported releases

| Release | Status | Result |
|---|---|---|
| V5-6R2025 | ✅ Verified | Converts: 1,505 API types, 10,363 members, 516 guides. Covered by the automated tests |
| V5-6R2022 | 🟡 Works, with a warning | Converts: 1,501 API types, 10,350 members, 510 guides. Passed the same content checks in a one-off run |
| V5-6R2017 | ❌ Not supported | Stops with an error and writes nothing. Its API pages have an older layout |
| V5R19 | ❌ Not supported | Stops with an error and writes nothing. Its API pages have an older layout |
| Any other release | ⚪ Not tried | Converts with a warning if its layout matches, otherwise stops with an error |

Only the exact V5-6R2025 file used in the tests converts without the "untested release" warning.

The V5-6R2025 documentation can mention members that an older CATIA lacks. Compared with the older
help files listed above, it also lacks about 57 members and 2 object types.

## Troubleshooting

| Message | What to do |
|---|---|
| `output folder is not empty` | Choose another folder, or remove the old output yourself. chm2md never overwrites files |
| `is an untested release` | The conversion continues, but check the result before relying on it |
| `has an unsupported page layout` | Use the help file of a newer release |
| `hh.exe not found` | Run chm2md on Windows |
| `no text known for diagram picture` | A diagram has a picture chm2md does not know. Please open an issue with the message |

## Development

```powershell
.venv\Scripts\python -m pip install -e .[test]
.venv\Scripts\python -m pytest -n 4
```

Tests with invented pages run anywhere. Tests on real help files take several minutes and are
skipped if the files are absent. To run them, put `V5Automation-<release>.chm` in the folder above
the repository, or set `CATIA_CHM_DIR` to the folder that holds them. The full set uses `V5R19`,
`V5-6R2017`, `V5-6R2022` and `V5-6R2025`.

| Module | Role |
|---|---|
| `extract.py` | Unpacks the CHM and checks its release |
| `api_parser.py` | Reads the API pages into Python objects |
| `api_markdown.py` | Writes the API pages and `members.tsv` |
| `guides.py`, `object_tree.py` | Convert guides, samples and object diagrams |
| `index.py`, `__main__.py` | Write `INDEX.md` and provide the command line |

The reasoning behind the design is in the
[design document](docs/superpowers/specs/2026-12-24-chm-to-markdown-design.md).

## Contributing

Bug reports and pull requests are welcome. For a larger change, please open an issue first.

**Reporting a bug:** give the CATIA release, the command, the full error message and the name of the
affected page. Please do not attach the help file or converted pages.

**Sending a pull request:**

1. Fork the repository and create a branch.
2. Add a test that fails without your change.
3. Make the change, and run the tests.
4. In the pull request, say what changed and whether the tests on real help files ran or were skipped.

When you change the README, update both `README.md` and `README.zh-TW.md`. If you can only update one,
say so in the pull request.

**Never commit Dassault Systèmes material**: no help files, converted output, or text copied from
them. Test pages must be invented.

By contributing, you agree that your contribution is licensed under the MIT License.

## License and copyright

The converter is released under the [MIT License](LICENSE).

That license does **not** cover the help files or anything converted from them. They remain the
copyright of Dassault Systèmes, and your agreement with them governs how you may use them. Do not
publish converted output without permission.

This is an independent project, not affiliated with or endorsed by Dassault Systèmes. CATIA is a
trademark of Dassault Systèmes or its subsidiaries.
