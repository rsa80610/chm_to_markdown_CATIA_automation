"""Write the parsed API reference as Markdown pages plus one searchable index of members."""
import posixpath
import re
from pathlib import Path

from chm2md.api_parser import ApiType, Member

REF = re.compile(r"\]\(ref:(\w+)(?:#([^)]*))?\)")
# Bases that nearly every object shares; as metadata they would only be noise.
COM_PLUMBING = {"IUnknown", "IDispatch", "CATBaseUnknown", "CATBaseDispatch"}
TSV_COLUMNS = ("object", "member", "kind", "signature", "summary", "file")


def write_api(types: dict[str, ApiType], out: Path, release: str) -> None:
    """Write `api/<Framework>/<Type>.md` for every type, and `members.tsv`, below `out`."""
    rows = [TSV_COLUMNS]
    for t in sorted(types.values(), key=_file):
        path = Path(out) / _file(t)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_page(t, types, release), encoding="utf-8", newline="\n")
        rows += [(t.name, m.name, m.kind, m.signature, m.summary, _file(t)) for m in _properties(t) + _methods(t)]
    tsv = "".join("\t".join(row) + "\n" for row in rows)
    (Path(out) / "members.tsv").write_text(tsv, encoding="utf-8", newline="\n")


def _file(t):
    return f"api/{t.framework}/{t.name}.md"


def _properties(t):
    return [m for m in t.members if m.kind == "Property"]


def _methods(t):
    return [m for m in t.members if m.kind != "Property"]


def _page(t, types, release):
    def link(name):
        return f"[{name}]({_target(t, types[name])})"

    header = f"# {t.name} ({t.kind.capitalize()})\n\nFramework: {t.framework}"
    if t.bases:
        header += "\nInherits: " + " > ".join([link(b) for b in reversed(t.bases)] + [t.name])
    blocks = [_front_matter(t, release), header]
    if t.definition:
        blocks.append(f"```\n{t.definition}\n```")
    blocks += [t.summary, t.description]
    if t.values:
        blocks.append(_items("Values", t.values))
    blocks += _sections(t.sections)
    inherited = [
        f"- {link(b)}: " + ", ".join(f"`{m.name}`" for m in types[b].members) for b in t.bases if types[b].members
    ]
    if inherited:
        blocks += ["## Inherited members", "\n".join(inherited)]
    for title, members in (("Properties", _properties(t)), ("Methods", _methods(t))):
        if members:
            blocks.append(f"## {title}")
        for m in members:
            blocks += _member(m)
    page = "\n\n".join(b for b in blocks if b) + "\n"
    return REF.sub(lambda m: f"]({_target(t, types[m[1]], m[2])})", page)


def _front_matter(t, release):
    lines = [f"object: {t.name}", f"kind: {t.kind}", f"framework: {t.framework}"]
    bases = [b for b in t.bases if b not in COM_PLUMBING]
    if bases:
        lines.append(f"inherits: [{', '.join(bases)}]")
    lines += [f"release: {release}", f"source: {t.source}"]
    return "\n".join(["---", *lines, "---"])


def _member(m: Member):
    described = [p for p in m.params if p.description or not p.type]  # the signature shows the rest
    return [
        f"### {m.name}",
        f"```vb\n{m.signature}\n```",
        m.description or m.summary,
        _items("Parameters", described) if described else "",
        *_sections(m.sections),
    ]


def _items(title, items):
    lines = [f"**{title}:**"]
    for i in items:
        text = i.description.replace("\n", "\n  ")
        lines.append(f"- `{i.name}`" + (f": {text}" if text else ""))
    return "\n".join(lines)


def _sections(sections):
    return [f"**{label}:**" + ("\n" if text.startswith("```") else " ") + text for label, text in sections]


def _target(page, t, member=None):
    """Relative link from `page` to `t`, with an anchor if `t` has that member."""
    anchor = f"#{member.lower()}" if member and any(m.name == member for m in t.members) else ""
    if anchor and t is page:
        return anchor
    return posixpath.relpath(_file(t), f"api/{page.framework}") + anchor
