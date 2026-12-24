"""Checks the parser against counts and words taken from the real pages without the parser."""
import html
import re
from collections import Counter

import pytest

from chm2md.api_parser import parse_reference

pytestmark = pytest.mark.xdist_group("golden_api")

SCRIPT = re.compile(r"<script[^>]*>([^<]*)</script>")


@pytest.fixture(scope="module")
def types(golden):
    return parse_reference(golden)


@pytest.fixture(scope="module")
def pages(golden, types):
    """The <main> part of each page, with script links replaced by their label."""

    def label(m):
        args = re.findall(r"'([^']*)'", m[1])
        return args[-1] if args and "activateLink" in m[1] else ""

    texts = {n: (golden / t.source).read_text("cp1252") for n, t in types.items()}
    return {n: SCRIPT.sub(label, t[t.index("<main") : t.index("</main>")]) for n, t in texts.items()}


def test_every_type_and_member_is_found(golden, types, pages):
    files = [p for k in ("interface", "enum", "typedef") for p in golden.glob(f"generated/interfaces/*/{k}_*.htm")]
    assert len(types) == len(files) == 1505
    assert sum(len(t.members) for t in types.values()) == 10363
    for name, page in pages.items():
        listed = re.findall(r'<a href="#([^"]+)"><b>', page.split("id='objdesc'")[0])
        assert sorted(m.name for m in types[name].members) == sorted(listed), name


def test_every_signature_parameter_is_found(types, pages):
    expected = sum(p.count("class='param'") for p in pages.values())
    assert sum(bool(p.type) for t in types.values() for m in t.members for p in m.params) == expected > 5000


def test_every_example_and_return_is_found(types, pages):
    found = Counter(
        re.sub(r"s?\d*$", "", label)
        for t in types.values()
        for owner in [t, *t.members]
        for label, _ in owner.sections
    )
    # The index table repeats a few examples.
    text = "".join(re.sub(r"(?s)<section id='idxsum'.*?</section>", "", p) for p in pages.values())
    for label, pattern in {"Example": r"Examples?\s*\d*", "Return": "Returns", "See also": "See also"}.items():
        expected = len(re.findall(rf"<dt[^>]*>\s*<b>\s*{pattern}\s*:?\s*</b>", text))
        assert found[label] == expected > 100, label


def test_inheritance_reaches_the_root(types):
    pad = types["Pad"].bases
    assert pad[:4] == ["Prism", "SketchBasedShape", "Shape", "AnyObject"] and pad[-1] == "IUnknown"
    objects = [t for t in types.values() if t.source.split("/")[-1].startswith("interface_")]
    assert [t.name for t in objects if t.name != "IUnknown" and t.bases[-1:] != ["IUnknown"]] == []


def test_no_word_is_lost(types, pages):
    # Case is ignored, as in VB: some pages spell a parameter differently in text and signature.
    def words(text):
        return Counter(re.findall(r"\w+", text.lower()))

    lost = {}
    for name, t in types.items():
        page = re.sub(r"(?s)<section id='idxsum'.*?</section>|<!.*?>|<dd&gt;", "", pages[name])
        parts = [t.name, t.kind, t.definition, t.summary, t.description, *(x for s in t.sections for x in s)]
        parts += [x for v in t.values for x in (v.name, v.name, v.description)]
        for m in t.members:
            parts += [m.signature, m.description, *(x for s in m.sections for x in s)]
            parts += [x for p in m.params for x in (p.name, p.description)]
        found = words(re.sub(r"\]\(ref:[^)]*\)", "", " ".join(parts)))
        # The source glues some words to an inline tag, so a word counts as lost only if it is
        # missing both with those tags read as a space and with them read as nothing.
        missing = None
        for gap in ("", " "):
            source = re.sub(r"</?(?:tt|code|b|i|em|strong|font|span)\b[^<>]*>", gap, page)
            source = html.unescape(re.sub(r"</? ?[A-Za-z][^<>]*>", " ", source))
            gone = words(source) - found
            missing = gone if missing is None else missing & gone
        # Headings that became structure.
        for heading in ("parameters", "properties", "methods", "property", "values", "enum"):
            del missing[heading]
        if missing:
            lost[name] = dict(missing)
    assert lost == {}


def test_no_markup_is_left_behind(types):
    texts = [
        x
        for t in types.values()
        for o in [t, *t.members]
        for x in [o.summary, o.description, *(s[1] for s in o.sections), *(p.description for p in getattr(o, "params", []))]
    ]
    prose = re.sub(r"```.*?```|`[^`\n]*`", "", "\n\n".join(texts), flags=re.S)
    assert re.findall(r"(?<!\\)</?[A-Za-z][^<>\n]*>|&\w+;|[\ue000-\uf8ff\ufffd]|activateLink", prose) == []
    assert all(x.count("```") % 2 == 0 for x in texts)
