"""Write INDEX.md, the entry point to everything else."""
import json
import re
from itertools import groupby
from pathlib import Path

from chm2md.api_parser import ApiType
from chm2md.extract import GOLDEN_RELEASE

HEADER_FIELD = re.compile(r'^(title|topic): (".*")$', re.M)


def write_index(out: Path, types: dict[str, ApiType], release: str, source: str) -> None:
    """Write `INDEX.md` for the API types and for the guides and samples already below `out`."""
    out = Path(out)
    members = sum(len(t.members) for t in types.values())
    if release == GOLDEN_RELEASE:
        limits = "About 57 members and 2 object types that were removed before this release are absent."
    else:
        limits = f"The converter is only verified on {GOLDEN_RELEASE}; this output is not verified."
    lines = [
        '---\ntitle: "CATIA V5 Automation documentation"\nkind: index',
        f"release: {release}\nsource: {source}\n---\n",
        "# CATIA V5 Automation documentation\n",
        f"This describes release {release}. An older CATIA may lack some of the members. {limits}",
        "The guides named *What's New* list what each release added.\n",
        "Copyright Dassault Systèmes. Converted from the help file; do not redistribute.\n",
        "## How to look something up\n",
        "- **A method or property:** search `members.tsv` for its name. Each row gives the object, signature,",
        "  summary and file; the file has one `### Member` heading per member.",
        "- **An object, collection or enumeration:** open `api/<Framework>/<Name>.md`, using the list below.",
        "- **How to do a task, or how objects relate:** see the guides below.",
        "- **A complete macro:** see the samples below. Use case guides link to theirs.\n",
        f"## API reference\n\n{len(types)} types with {members} members, by framework:\n",
    ]
    by_framework = sorted(types.values(), key=lambda t: (t.framework, t.name))
    for framework, group in groupby(by_framework, key=lambda t: t.framework):
        names = [t.name for t in group]
        lines.append(f"- **{framework}** ({len(names)}): {', '.join(names)}")
    lines.append("\n## Guides")
    guides = sorted(p.relative_to(out).as_posix() for p in out.glob("guides/**/*.md"))
    for section, group in groupby(guides, key=lambda g: g.split("/")[1]):
        links, topics = [], set()
        for guide in group:
            header = (out / guide).read_text("utf-8").split("\n---\n", 1)[0]
            fields = {k: json.loads(v) for k, v in HEADER_FIELD.findall(header)}
            title = re.sub(r"([\[\]])", r"\\\1", fields["title"])
            links.append(f"- [{title}]({guide})")
            topics |= {fields["topic"]} if "topic" in fields else set()
        lines.append(f"\n### {section}" + (f" ({', '.join(sorted(topics))})" if topics else "") + "\n")
        lines += links
    lines.append("\n## Samples\n")
    samples = sorted(p.relative_to(out).as_posix() for p in out.glob("samples/*/*"))
    for folder, group in groupby(samples, key=lambda s: s.rpartition("/")[0]):
        lines.append(f"- **{folder}**: {', '.join(s.rpartition('/')[2] for s in group)}")
    (out / "INDEX.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
