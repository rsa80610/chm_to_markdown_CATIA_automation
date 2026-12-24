"""Checks the files written for the whole golden release."""
import re
from collections import Counter

import pytest

from chm2md.api_markdown import write_api
from chm2md.api_parser import parse_reference
from chm2md.extract import GOLDEN_RELEASE

pytestmark = pytest.mark.xdist_group("golden_api")

FENCE = re.compile(r"^ *```.*?^ *```$", re.S | re.M)


@pytest.fixture(scope="module")
def types(golden):
    return parse_reference(golden)


@pytest.fixture(scope="module")
def output(types, tmp_path_factory):
    out = tmp_path_factory.mktemp("api")
    write_api(types, out, GOLDEN_RELEASE)
    return out


@pytest.fixture(scope="module")
def pages(output):
    return {p: p.read_text("utf-8") for p in output.glob("api/*/*.md")}


def test_one_page_per_type_and_one_heading_per_member(types, pages):
    assert len(pages) == len(types) == 1505
    for path, page in pages.items():
        headings = re.findall(r"^#+ .*$", FENCE.sub("", page), re.M)
        members = [h[4:] for h in headings if h.startswith("### ")]
        assert sorted(members) == sorted(m.name for m in types[path.stem].members), path
        assert len(headings) - len(members) <= 4, path


def test_members_tsv_has_one_complete_row_per_member(output, types):
    rows = [r.split("\t") for r in (output / "members.tsv").read_text("utf-8").splitlines()]
    assert len(rows) == 1 + 10363
    assert {len(r) for r in rows} == {6}
    for name, member, _, signature, _, file in rows[1:]:
        assert f"\n### {member}\n\n```vb\n{signature}\n```\n" in (_page(output, file))


_cache = {}


def _page(output, file):
    if file not in _cache:
        _cache[file] = (output / file).read_text("utf-8")
    return _cache[file]


def test_no_dead_links_or_anchors(pages):
    count, dead = 0, []
    by_path = {p.resolve(): FENCE.sub("", t).lower() for p, t in pages.items()}
    for path, page in pages.items():
        for target in re.findall(r"(?<!\\)\]\(([^)]*)\)", FENCE.sub("", page)):
            count += 1
            file, _, anchor = target.partition("#")
            found = by_path.get((path.parent / file).resolve() if file else path.resolve())
            if found is None or (anchor and f"\n### {anchor}\n" not in found):
                dead.append((path.name, target))
    assert count > 10000
    assert dead == []


def test_every_parsed_word_is_written(types, pages):
    def words(texts):
        return Counter(re.findall(r"\w+", " ".join(re.sub(r"\]\([^)\s]*\)", "]", x) for x in texts)))

    for path, page in pages.items():
        t = types[path.stem]
        parts = [t.definition, t.summary, t.description, *(x for s in t.sections for x in s)]
        parts += [x for v in t.values for x in (v.name, v.description)]
        for m in t.members:
            parts += [m.signature, m.description, *(x for s in m.sections for x in s)]
            parts += [p.description for p in m.params]
        assert words(parts) - words([page]) == Counter(), path


def test_code_fences_are_balanced(pages):
    assert [p.name for p, t in pages.items() if len(re.findall(r"^ *```", t, re.M)) % 2] == []
