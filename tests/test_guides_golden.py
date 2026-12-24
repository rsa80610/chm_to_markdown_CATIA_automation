"""Checks the guides, samples and object trees of the whole golden release."""
import html
import posixpath
import re
from collections import Counter

import pytest

from chm2md.api_markdown import write_api
from chm2md.api_parser import parse_reference
from chm2md.extract import GOLDEN_RELEASE
from chm2md.guides import SKIPPED, write_guides
from chm2md.object_tree import INTRO

pytestmark = pytest.mark.xdist_group("golden_guides")

FENCE = re.compile(r"^ *(?:[-*] +|\d+\. +)*```.*?^ *```$", re.S | re.M)


@pytest.fixture(scope="module")
def output(golden, tmp_path_factory):
    out = tmp_path_factory.mktemp("guides")
    types = parse_reference(golden)
    write_api(types, out, GOLDEN_RELEASE)
    write_guides(golden, out, types, GOLDEN_RELEASE)
    return out


@pytest.fixture(scope="module")
def pages(output):
    """Written guides by the path of their source page."""
    texts = [p.read_text("utf-8") for p in output.glob("guides/**/*.md")]
    return {re.search(r"^source: online/(.*)$", t, re.M)[1]: t for t in texts}


@pytest.fixture(scope="module")
def sources(golden):
    online = golden / "online"
    found = [p for p in online.rglob("*") if p.suffix.lower() in (".htm", ".html")]
    return {p.relative_to(online).as_posix(): p.read_text("cp1252") for p in found}


def test_every_page_is_written_skipped_or_covered_by_its_macro(golden, output, pages, sources):
    macros = {p.stem.lower() for p in output.glob("samples/*/*") if p.suffix.lower() != ".txt"}
    missing = [s for s in sources if s not in pages]
    skipped = [s for s in missing if posixpath.basename(s).split(".")[0] in SKIPPED]
    covered = [s for s in missing if re.sub(r"source\.html?$", "", posixpath.basename(s).lower()) in macros]
    assert sorted(skipped + covered) == sorted(missing)
    assert (len(sources), len(skipped), len(covered)) == (674, 6, 152)


def test_every_macro_is_copied(output):
    names = [p.suffix.lower() for p in output.glob("samples/*/*")]
    assert Counter(names) == {".catscript": 122, ".catvbs": 37, ".txt": 1}


def test_no_dead_links_or_images(output, pages):
    dead, count, texts = [], 0, {}
    for source, page in pages.items():
        folder = output / "guides" / posixpath.dirname(source)
        for target in re.findall(r"(?<!\\)\]\(([^)\s]*)\)", FENCE.sub("", page)):
            if re.match(r"https?:|mailto:", target):
                continue
            count += 1
            file, _, anchor = target.partition("#")
            path = (folder / file).resolve()
            if path not in texts:
                texts[path] = (path.read_text("utf-8").lower() if path.suffix == ".md" else "") if path.is_file() else None
            if texts[path] is None or (anchor and not re.search(rf"^##+ {re.escape(anchor)}$", texts[path], re.M)):
                dead.append((source, target))
    assert count > 7000
    assert dead == []


def visible_words(page):
    page = page[page.lower().find("<body") :]
    page = re.sub(r"(?is)<!--.*?-->|<![^>]*>|<(script|style)\b.*?</\1>", " ", page)
    page = re.sub(r"(?is)<a\b[^>]*href=\"#Top\"[^>]*>.*?</a>", " ", page)
    page = re.sub(r"(?is)(<table class=\"DocHeader\">.*?)<td class=\"quick\">.*?</td>", r"\1 ", page)
    page = re.sub(r"(?s)(?:Copyright\s*)?(?:&copy;|&#169;|©).{0,120}?All\s+rights\s+reserved", " ", page)
    # Legend of colours and arrows.
    page = re.sub(r"<(b|strong)>Legend</\1>", " ", page)
    page = re.sub(r"(?s)(?:yellbox|purpbox|bluebox|rtarrow|uparrow)\.gif\"[^>]*>[^<]*", ".gif\">", page)
    for gap in ("", " "):
        text = re.sub(r"</?(?:a|b|big|code|em|font|i|kbd|nobr|small|span|strong|sub|sup|tt|u)\b[^<>]*>", gap, page, flags=re.I)
        yield Counter(re.findall(r"\w+", html.unescape(re.sub(r"</?[A-Za-z][^<>]*>", " ", text))))


def test_no_word_is_lost(pages, sources):
    lost = {}
    for source, page in pages.items():
        shown = re.sub(r"\]\([^)\s]*\)", "]", page)
        joined, spaced = (words - Counter(re.findall(r"\w+", shown)) for words in visible_words(sources[source]))
        if gone := joined & spaced:
            lost[source] = dict(gone)
    assert lost == {}


def test_every_object_of_a_diagram_is_in_its_tree(pages, sources):
    count = 0
    for source, page in pages.items():
        drawn = Counter(
            m[1]
            for m in re.finditer(r"CAAlink\('IDL', *'\w*', *'(\w+)'[^>]*>\s*<img\b[^>]*AutomationImages/images/(?!par|space)", sources[source])
        )
        if not drawn:
            continue
        listed = Counter(re.findall(r"\[(\w+)\]\(", page)) + Counter(re.findall(r"^ *- (\w+)", page, re.M))
        assert drawn - listed == Counter(), source
        assert INTRO in page, source
        count += sum(drawn.values())
    assert count > 1000


def test_no_markup_is_left_behind(pages):
    prose = {s: re.sub(r"`[^`\n]*`", "", FENCE.sub("", p)) for s, p in pages.items()}
    left = {s: x for s, p in prose.items() if (x := re.findall(r"(?<!\\)</?[A-Za-z][^<>\n]*>|&(?:nbsp|lt|gt|amp|quot);|[\ue000-\uf8ff\ufffd]", p))}
    assert left == {}
    assert [s for s, p in pages.items() if len(re.findall(r"```", p)) % 2] == []
    assert [s for s, p in pages.items() if re.search(r"^ {0,3}#{1,6} *$", FENCE.sub("", p), re.M)] == []


def test_every_copied_image_is_shown(output, pages):
    shown = {
        (output / "guides" / posixpath.dirname(source) / target).resolve()
        for source, page in pages.items()
        for target in re.findall(r"!\[[^\]]*\]\(([^)\s]*)\)", page)
    }
    copied = {p.resolve() for p in output.glob("guides/**/*") if p.is_file() and p.suffix != ".md"}
    assert len(copied) > 400
    assert copied - shown == set()
