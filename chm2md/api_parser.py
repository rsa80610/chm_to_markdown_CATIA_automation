"""Read the API reference pages of an extracted CHM into plain data.

Text fields are Markdown. A reference to another type is a link such as `[Pad](ref:Pad)` or
`[Pad.X](ref:Pad#X)`, because file locations are not this module's business.

The pages are parsed with regular expressions, not an HTML parser: they are machine generated and
regular, except for tags that are never closed or closed as `</ dd>`, which HTML parsers nest wrongly.
"""
import html
import re
from dataclasses import dataclass, field
from pathlib import Path

INTERFACES = "generated/interfaces"


class ParseError(Exception):
    """A page does not look as expected."""


@dataclass
class Param:
    type: str  # empty if the page describes the parameter but the signature lacks it
    name: str
    description: str = ""


@dataclass
class Member:
    name: str
    kind: str  # Property, Func or Sub
    signature: str
    returns: str
    access: str  # "Read Only", "Write Only" or empty
    summary: str
    params: list[Param]
    description: str = ""
    sections: list[tuple[str, str]] = field(default_factory=list)  # Returns, Example, See also...


@dataclass
class Value:
    name: str
    description: str = ""


@dataclass
class ApiType:
    name: str
    kind: str  # object, collection, enumeration or typedef
    framework: str
    source: str
    bases: list[str]  # nearest first
    definition: str = ""  # typedefs only
    summary: str = ""
    description: str = ""
    sections: list[tuple[str, str]] = field(default_factory=list)
    members: list[Member] = field(default_factory=list)
    values: list[Value] = field(default_factory=list)


STEM = re.compile(r"(interface|enum|typedef)_(.+)_\d+$")
BR = re.compile(r"</?br\b[^>]*>[ \t]*\n?")
SCRIPT = re.compile(r"<script[^>]*>([^<]*)</script>")
PRE_OPEN = re.compile(r"<pre\b[^>]*>")
# <pre> is often not closed: the next <pre> or definition term then ends it, or else its parent's end.
PRE_INTERRUPTED = re.compile(r"<dt\b|<pre\b")
PRE_PARENT_END = re.compile(r"</ ?d[dl]\b")
INLINE_CODE = re.compile(r"<(tt|code)>((?:(?!<(?:tt|code)>|<dt|</ ?dd).)*?)</\1>", re.S)
HREF = re.compile(r'<a\s[^>]*?href="([^"]*)"[^>]*>(.*?)</a>', re.S)
# <get>, <executable> and the like are text, so only real tags are removed.
TAG = re.compile(
    r"</? ?(?:a|article|b|blink|br|center|code|dd|div|dl|dt|em|font|h\d|hr|i|img|lh|li|ol|p|pre|section|"
    r"span|strong|sub|sup|table|tbody|td|th|tr|tt|u|ul)\b[^<>]*>",
    re.I,
)
MARKER = re.compile(
    r"<dt[^>]*>\s*(?:"
    r"<b>\s*(Parameters|Returns|Examples?\s*\d*|See also|Deprecated|Throws|Note|Warning|Values)\s*:?\s*</b>\s*:?"
    r"|<span class='paramitem'>([^<]*)</span>)(?:\s*</dt>)?(?:\s*<dd>)?"
)
SIGNATURE = re.compile(r"(Property|Func|Sub) (\w+) ?\(([^()]*)\)(?: As (\w+))?(?: \((Read Only|Write Only)\))?")
INDEX_ROW = re.compile(r'<a href="#([^"]+)"><b>[^<]*</b></a>\s*</td><td[^>]*>(.*?)</td>', re.S)

# Private-use characters stand in for things that later steps must not touch.
KEPT_OPEN, KEPT_CLOSE, NEWLINE = "\ue000", "\ue001", "\ue002"


def parse_reference(root: Path) -> dict[str, ApiType]:
    """Parse every API page below `root`, the folder a CHM was extracted to."""
    base = Path(root) / INTERFACES
    pages = {m[2]: (m[1], p) for p in sorted(base.glob("*/*.htm")) if (m := STEM.match(p.stem))}
    tree = (base / "_index/jsTree.js").read_text("cp1252")
    father = {
        STEM.match(child)[2]: STEM.match(parent)[2]
        for child, parent in re.findall(r'fatherLink\["([^"]+)"\]="([^"]+)"', tree)
    }
    types = {}
    for name, (prefix, path) in pages.items():
        try:
            types[name] = _parse_page(name, prefix, path, Path(root), _bases(name, father), pages.keys())
        except ParseError as e:
            raise ParseError(f"{path}: {e}") from None
    return types


def _bases(name, father):
    bases = []
    while name in father:
        name = father[name]
        if name in bases:
            raise ParseError(f"circular inheritance at {name}")
        bases.append(name)
    return bases


def _parse_page(name, prefix, path, root, bases, known):
    page = path.read_text("cp1252")
    title = re.search(r"<h1 class='title1'>(?:(?!</h1>).)*?(\w+)\)?(?:</font>)?\s*</h1>", page, re.S)
    if not title or "<main" not in page:
        raise ParseError("no title or main section")
    main = page[page.index("<main") : page.index("</main>")]
    api = ApiType(name, title[1].lower(), path.parent.name, path.relative_to(root).as_posix(), bases)
    text = _TextReader(name, known)
    if prefix == "interface":
        intro, _, details = main.partition("<section id='objdesc'>")
        intro, _, index = intro.partition("<section id='idxsum'>")
        intro = intro.partition("<section id='maindesc'>")[2]
        # Some index rows run on into the member's example.
        summaries = {n: _plain(re.split(r"<!|<dt", s)[0]) for n, s in INDEX_ROW.findall(index)}
        for chunk in details.split("<dt class='dtmethod'>")[1:]:
            api.members.append(_parse_member(chunk.partition("</article>")[0], summaries, text))
    else:
        definition, _, intro = main.partition("<dd class='dd1'>")
        if prefix == "typedef":
            api.definition = " ".join(html.unescape(definition.rpartition("<dt class='dt1'>")[2].replace("</dt>", "")).split())
        else:
            listed = re.search(r"<pre[^>]*>(.*?)</pre>", definition, re.S)
            if not listed:
                raise ParseError("no enumeration values")
            api.values = [Value(v) for v in _plain(listed[1]).replace(" ", "").split(",") if v]
    summary = re.match(r"\s*<b><i>(.*?)</i></b>\s*(?:<br>)?", intro, re.S)
    if summary:
        api.summary = _plain(summary[1])
        intro = intro[summary.end() :]
    api.description, items, api.sections = text.split(intro)
    _describe(api.values, items, Value)
    return api


def _parse_member(chunk, summaries, text):
    head, _, body = chunk.partition("</dt>")
    signature = _plain(SCRIPT.sub(_script_label, head))
    m = SIGNATURE.fullmatch(signature)
    if not m:
        raise ParseError(f"unreadable signature: {signature!r}")
    kind, name, arguments, returns, access = m.groups(default="")
    params = [Param(*a.strip().rpartition(" ")[::2]) for a in arguments.split(",") if a.strip()]
    listed = ", ".join(f"{p.type} {p.name}".strip() for p in params)
    signature = f"{kind} {name}"
    if params or kind != "Property":
        signature += f"({listed})"
    signature += (f" As {returns}" if returns else "") + (f" ({access})" if access else "")
    member = Member(name, kind, signature, returns, access, summaries.get(name, ""), params)
    member.description, items, member.sections = text.split(body)
    _describe(params, items, lambda name, description: Param("", name, description))
    return member


def _describe(declared, items, new):
    """Attach the described items to the declared ones; keep those that were not declared."""
    open_items = {d.name.lower(): d for d in declared}
    for name, description in items:
        target = open_items.pop(name.lower(), None)
        if target:
            target.description = description
        else:
            declared.append(new(name, description))


def _plain(fragment):
    return " ".join(html.unescape(TAG.sub(" ", fragment)).split())


def _script_label(m):
    args = re.findall(r"'([^']*)'", m[1])
    return args[-1] if args else ""


class _TextReader:
    """Turns the HTML of one page's descriptions into Markdown."""

    def __init__(self, page_name, known_types):
        self.page_name = page_name
        self.known = known_types

    def split(self, fragment):
        """Return the description, the (name, text) items and the (label, text) sections."""
        kept = []
        s = re.sub(r"<!.*?>", "", fragment, flags=re.S).replace("<dd&gt;", "<dd>")
        s = TAG.sub(lambda m: re.sub(r"\w+", lambda n: n[0].lower(), m[0], count=1), s)
        s = self._keep_code_blocks(s, kept)
        marks = list(MARKER.finditer(s))
        ends = [m.start() for m in marks[1:]] + [len(s)]
        description = self._markdown(s[: marks[0].start()] if marks else s, kept)
        items, sections = [], []
        for m, end in zip(marks, ends):
            text = self._markdown(s[m.end() : end], kept)
            if m[2] is not None:
                items.append((_plain(m[2]), text))
            elif m[1] not in ("Parameters", "Values") or text:
                sections.append((" ".join(m[1].split()), text))
        return description, items, sections

    def _keep_code_blocks(self, s, kept):
        out, pos = [], 0
        while m := PRE_OPEN.search(s, pos):
            interrupted = PRE_INTERRUPTED.search(s, m.end())
            limit = interrupted.start() if interrupted else len(s)
            end = s.find("</pre>", m.end(), limit)
            after = end + len("</pre>")
            if end < 0:
                parent_end = PRE_PARENT_END.search(s, m.end(), limit)
                end = after = parent_end.start() if parent_end else limit
            code = html.unescape(TAG.sub("", SCRIPT.sub(_script_label, BR.sub("\n", s[m.end() : end]))))
            lines = [line.rstrip() for line in code.splitlines()]
            code = "\n".join(lines).strip("\n")
            out += [s[pos : m.start()], NEWLINE + self._keep(f"```vb\n{code}\n```", kept) + NEWLINE if code else " "]
            pos = after
        return "".join(out) + s[pos:]

    @staticmethod
    def _keep(text, kept):
        kept.append(text)
        return f"{KEPT_OPEN}{len(kept) - 1}{KEPT_CLOSE}"

    def _markdown(self, s, kept):
        def inline_code(m):
            code = _plain(SCRIPT.sub(_script_label, m[2]))
            return self._keep(f"`{code}`", kept) if code else " "

        s = INLINE_CODE.sub(inline_code, s)
        s = SCRIPT.sub(self._script_link, s)
        s = HREF.sub(self._href_link, s)
        s = " ".join(s.split())
        s = re.sub(r"\s*</t[dh]>\s*<t[dh][^>]*>\s*", ": ", s)
        s = re.sub(r"</dt>\s*<dd[^>]*>", ": ", s)
        s = re.sub(r"</? ?(?:dd|div)\b[^>]*>", " ", s)
        s = re.sub(r"<(?:li|dt|tr)\b[^>]*>", NEWLINE + "- ", s)
        s = re.sub(r"</?(?:br|p|ul|ol|dl|table|lh)\b[^>]*>", NEWLINE, s)
        s = re.sub(r"<(b|strong)>\s*([^<>]*?)\s*</\1>", lambda m: f"**{m[2]}**" if m[2] else " ", s)
        s = html.unescape(TAG.sub("", s)).replace("\xa0", " ")
        s = re.sub(r"<(?=/?[A-Za-z])", r"\\<", s)
        s = re.sub(r" {2,}", " ", s)
        s = re.sub(rf" *{NEWLINE}[ {NEWLINE}]*", "\n", s)
        s = re.sub(r"(?m)^- *$\n?", "", s).strip()
        # Last, so that nothing above can alter code.
        return re.sub(f"{KEPT_OPEN}(\\d+){KEPT_CLOSE}", lambda m: kept[int(m[1])], s)

    def _script_link(self, m):
        args = re.findall(r"'([^']*)'", m[1])
        if len(args) == 2:
            args.insert(1, "")
        return self._link(*args) if len(args) == 3 else ""

    def _href_link(self, m):
        target, _, anchor = m[1].partition("#")
        page = STEM.match(target.rpartition("/")[2].rpartition(".")[0])
        if target and not page:
            return m[2]
        return self._link(page[2] if page else "", anchor, _plain(m[2]))

    def _link(self, name, anchor, label):
        name = name or self.page_name
        label = label.strip()
        anchor = re.match(r"#?(\w*)", anchor)[1]  # some anchors run on into the sentence
        if name not in self.known or not label:
            return label
        return f"[{label}](ref:{name}{'#' + anchor if anchor else ''})"
