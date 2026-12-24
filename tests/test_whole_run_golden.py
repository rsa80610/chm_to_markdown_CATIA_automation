"""Runs the command line twice on the golden CHM and checks everything it wrote."""
import html
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from chm2md.extract import GOLDEN_RELEASE
from conftest import real_chm

pytestmark = pytest.mark.xdist_group("whole_run")

FENCE = re.compile(r"^ *(?:[-*] +|\d+\. +)*```.*?^ *```$", re.S | re.M)


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    """Two outputs, made at the same time with different hash seeds."""
    chm = real_chm(GOLDEN_RELEASE)
    outs = [tmp_path_factory.mktemp("run") / "out put" for _ in range(2)]
    processes = [
        subprocess.Popen(
            [sys.executable, "-m", "chm2md", str(chm), "-o", str(out)],
            cwd=Path(__file__).parents[1],
            env={**os.environ, "PYTHONHASHSEED": str(seed)},
            stderr=subprocess.PIPE,
        )
        for seed, out in enumerate(outs, 1)
    ]
    results = [(p.communicate()[1], p.returncode) for p in processes]
    assert results == [(b"", 0)] * 2
    return outs


@pytest.fixture(scope="module")
def pages(runs):
    return {p.resolve(): p.read_text("utf-8") for p in runs[0].rglob("*.md")}


def test_two_runs_give_identical_output(runs):
    first, second = ({p.relative_to(out).as_posix(): p.read_bytes() for p in out.rglob("*") if p.is_file()} for out in runs)
    assert first.keys() == second.keys()
    assert [name for name in first if first[name] != second[name]] == []


def test_output_is_complete(runs, pages):
    out = runs[0]
    assert sorted(p.name for p in out.iterdir()) == ["INDEX.md", "api", "guides", "members.tsv", "samples"]
    assert len(pages) == 1 + 1505 + 516
    assert [p.name for p, t in pages.items() if not re.match(rf"---\n(?:.+\n)*release: {GOLDEN_RELEASE}\n(?:.+\n)*---\n", t)] == []


def test_index_lists_every_type_guide_and_macro(runs):
    out = runs[0]
    index = (out / "INDEX.md").read_text("utf-8")
    listed = {(f, n) for f, names in re.findall(r"^- \*\*(\w+)\*\* \(\d+\): (.*)$", index, re.M) for n in names.split(", ")}
    assert listed == {(p.parent.name, p.stem) for p in out.glob("api/*/*.md")}
    assert set(re.findall(r"\]\((guides/[^)]*)\)", index)) == {p.relative_to(out).as_posix() for p in out.glob("guides/**/*.md")}
    macros = {f"{f}/{n}" for f, names in re.findall(r"^- \*\*(samples/\w+)\*\*: (.*)$", index, re.M) for n in names.split(", ")}
    assert macros == {p.relative_to(out).as_posix() for p in out.glob("samples/*/*")}


def test_no_dead_links_or_anchors(pages):
    headings = {p: {h.lower() for h in re.findall(r"^#+ (.*)$", FENCE.sub("", t), re.M)} for p, t in pages.items()}
    dead, count, exists = [], 0, {}
    for path, page in pages.items():
        for target in re.findall(r"(?<!\\)\]\(([^)\s]*)\)", FENCE.sub("", page)):
            if re.match(r"https?:|mailto:", target):
                continue
            count += 1
            file, _, anchor = target.partition("#")
            key = (path.parent, file or path.name)
            if key not in exists:
                found = (path.parent / file).resolve() if file else path
                exists[key] = found if found.is_file() else None
            found = exists[key]
            if found is None or (anchor and anchor not in headings[found]):
                dead.append((path.name, target))
    assert count > 18000
    assert dead == []


def test_no_leftover_html_or_bad_characters(runs, pages):
    bad = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\ue000-\uf8ff\ufffd]")
    assert [p.name for p, t in pages.items() if bad.search(t)] == []
    texts = [runs[0] / "members.tsv", *(runs[0] / "samples").glob("*/*")]
    assert [p.name for p in texts if bad.search(p.read_text("utf-8"))] == []
    left = {}
    for p, t in pages.items():
        prose = re.sub(r"`[^`\n]*`", "", FENCE.sub("", t))
        if found := re.findall(r"(?<!\\)</?[A-Za-z][^<>\n]*>|&(?:nbsp|lt|gt|amp|quot|#\d+);", prose):
            left[p.name] = found
    assert left == {}


def test_no_vocabulary_is_lost(golden, runs):
    def words(text):
        return set(re.findall(r"\w+", text.lower()))  # some API pages spell a name in two cases

    written = set()
    for p in runs[0].rglob("*"):
        if p.suffix in (".md", ".tsv") or p.parent.parent.name == "samples":
            written |= words(p.read_text("utf-8"))
    lost = {}
    sources = [p for p in golden.glob("generated/interfaces/*/*_*.htm") if not p.parent.name.startswith("_")]
    online = golden / "online"
    # Pages without a guide only list the code of a macro in samples/, sometimes an older draft of it.
    sources += [p for p in online.rglob("*.htm*") if (runs[0] / "guides" / p.relative_to(online)).with_suffix(".md").is_file()]
    assert len(sources) == 1505 + 516
    for p in sources:
        page = p.read_text("cp1252")
        page = re.sub(r"(?is)<head\b.*?</head>|<!--.*?-->|<![^>]*>|<(script|style)\b.*?</\1>", " ", page)
        # Navigation bar, copyright line and picture legend are dropped on purpose.
        page = re.sub(r"(?is)<nav\b.*?</nav>|(?:copyright\s*)?(?:&copy;|&#169;|©).{0,120}?all\s+rights\s+reserved", " ", page)
        page = re.sub(r"Click arrow to (?:expand|return to previous) chart", " ", page)
        # A tag may split a word or separate two; accept either reading.
        joined, spaced = (words(html.unescape(re.sub(r"</?[A-Za-z][^<>]*>", gap, page))) for gap in ("", " "))
        if gone := (joined & spaced) - written:
            lost[p.name] = sorted(gone)
    assert lost == {}
