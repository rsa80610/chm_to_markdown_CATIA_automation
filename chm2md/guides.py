"""Convert the hand-written pages (articles, use cases, settings, news) and copy the sample macros."""
import json
import posixpath
import re
import shutil
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString
from markdownify import MarkdownConverter

from chm2md.api_parser import STEM, ApiType, ParseError
from chm2md.object_tree import OBJECTS, is_tree, picture, render_tree

ONLINE = "online"
SAMPLE_SUFFIXES = {".catscript", ".catvbs", ".txt"}
SKIPPED = {
    "CAAScrTocAttMasterIndex": "repeats every attribute of the settings pages",
    "CAAScdAutomationHome": "frameset without text",
    "CAAScdAutomationHomeBnr": "banner",
    "CAAScrJSDummy": "placeholder",
    "CAAScrImgDummy": "placeholder",
    "CAADummyFile": "placeholder",
}
DECORATION = ("CAAScrBase/images", "CAAIcons", "AutomationImages")
HEADINGS = ["h1", "h2", "h3", "h4", "h5", "h6"]
BLOCKS = ["pre", "table", "ul", "ol", "p", "div", "img", *HEADINGS]
HTML_TAGS = (
    "a|abbr|address|area|b|base|big|blink|blockquote|body|br|caption|center|cite|code|col|colgroup|dd|div|dl|dt|em|"
    "font|form|frame|frameset|h[1-6]|head|hr|html|i|img|input|kbd|label|lh|li|link|map|meta|nobr|noframes|ol|p|pre|"
    "samp|script|small|span|strike|strong|style|sub|sup|table|tbody|td|tfoot|th|thead|title|tr|tt|u|ul|var"
)
NOT_A_TAG = re.compile(rf"<(?=/?[A-Za-z])(?!/?(?:{HTML_TAGS}|o:p)\b)", re.I)
COPYRIGHT = re.compile(r"\s*(?:Copyright\s*)?©.{0,80}All rights reserved\.?\s*", re.S)
MARKDOWN = MarkdownConverter(
    heading_style="ATX", bullets="-", escape_asterisks=False, escape_underscores=False, escape_misc=False
)
# Private-use characters mark finished Markdown that later steps must not touch.
KEPT = re.compile("(?m)^([^\ue000\n]*)\ue000(\\d+)\ue001[ ]*")


def write_guides(root: Path, out: Path, types: dict[str, ApiType], release: str) -> None:
    """Write `guides/<Section>/<Page>.md` with their images, and `samples/<Section>/<macro>`."""
    online = Path(root) / ONLINE
    files = sorted(p for p in online.rglob("*") if p.is_file())
    site = _Site(online, files, types)
    for source, target in site.samples.items():
        path = Path(out) / target
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text((online / source).read_text("cp1252"), encoding="utf-8", newline="\n")
    for source, target in site.pages.items():
        page = _Page(site, source, target)
        path = Path(out) / target
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(page.convert(release), encoding="utf-8", newline="\n")
        for image in page.images:
            copy = Path(out) / "guides" / image
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(online / image, copy)


class _Site:
    """Where every page and macro goes. Lookups ignore case, as Windows and the links do."""

    def __init__(self, online, files, types):
        self.online, self.types = online, types
        self.files = {}
        self.samples, self.pages, self.targets = {}, {}, {}
        macros = {}
        for p in files:
            rel = p.relative_to(online).as_posix()
            self.files[rel.lower()] = rel
            if p.suffix.lower() in SAMPLE_SUFFIXES:
                section = rel.split("/")[0]
                self.samples[rel] = self.targets[rel.lower()] = f"samples/{section}/{p.name}"
                if p.suffix.lower() != ".txt":
                    macros[section, p.stem.lower()] = self.samples[rel]
        for p in files:
            rel = p.relative_to(online).as_posix()
            if p.suffix.lower() not in (".htm", ".html") or p.stem in SKIPPED:
                continue
            stem = p.stem.lower()
            macro = macros.get((rel.split("/")[0], stem.removesuffix("source"))) if stem.endswith("source") else None
            if macro and not _is_only_code(p):
                macro = None
            if not macro:
                self.pages[rel] = f"guides/{posixpath.splitext(rel)[0]}.md"
            self.targets[rel.lower()] = macro or self.pages[rel]


class _Page:
    def __init__(self, site, source, target):
        self.site, self.source, self.target = site, source, target
        self.images = []
        self.kept = []

    def convert(self, release):
        html = (self.site.online / self.source).read_text("cp1252")
        html = re.sub(r"<!--.*?-->|<![^>]*>|<(script|style)\b.*?</\1>", "", html, flags=re.S | re.I)
        soup = BeautifulSoup(NOT_A_TAG.sub("&lt;", html), "lxml")
        body = soup.body or soup
        self.soup = soup
        title = _text(soup.title) if soup.title else ""
        title = title or posixpath.splitext(posixpath.basename(self.source))[0]
        topic, heading = self._remove_navigation(body)
        title = heading or title
        self._keep_trees(body)
        self._convert_links(body)
        self._convert_images(body)
        self._keep_code(body)
        self._normalise(body, title)
        self._keep_tables(body)
        text = self._insert_kept(self._markdown(body))
        header = ["---", f"title: {json.dumps(title, ensure_ascii=False)}", "kind: guide"]
        if topic:
            header.append(f"topic: {json.dumps(topic, ensure_ascii=False)}")
        header += [f"section: {self.source.split('/')[0]}", f"release: {release}", f"source: {ONLINE}/{self.source}", "---"]
        return "\n".join(header) + f"\n\n# {title}\n\n{text}\n"

    def _remove_navigation(self, body):
        """Drop page furniture; return the product area and title that use cases show at the top."""
        topic = heading = ""
        for table in body("table"):
            heads = [_text(h) for h in table("h2")]
            if table.find("a", attrs={"name": "Top"}) and len(heads) == 2 and _text(table) == " ".join(heads):
                topic, heading = heads
                table.decompose()
                break
        for tag in body(["p", "td", "i", "font", "div"]):
            if not tag.decomposed and COPYRIGHT.fullmatch(tag.get_text()):
                tag.decompose()
        for a in body("a", href="#Top"):
            a.decompose()
        for cell in body.select("table.DocHeader td.quick"):
            cell.decompose()
        for tag in body("hr"):
            tag.decompose()
        # Legend of colours and arrows that the text version does not have.
        for label in body(["b", "strong"]):
            if _text(label) == "Legend":
                label.decompose()
        for img in body("img"):
            if picture(img) in ("yellbox", "purpbox", "bluebox", "rtarrow", "uparrow") and not img.find_parent("a"):
                while isinstance(img.next_sibling, NavigableString):
                    img.next_sibling.extract()
                img.decompose()
        return topic, heading

    def _keep(self, tag, markdown):
        self.kept.append(markdown)
        block = self.soup.new_tag("p")
        block.string = f"\ue000{len(self.kept) - 1}\ue001"
        tag.replace_with(block)

    def _insert_kept(self, text):
        def insert(m):
            before, block = m[1], self.kept[int(m[2])]
            if re.fullmatch(r"\s*(?:(?:[-*]|\d+\.) +)*", before):
                return before + block.replace("\n", "\n" + " " * len(before))
            return f"{before.rstrip()}\n\n{block}\n\n"

        while KEPT.search(text):
            text = KEPT.sub(insert, text)
        # Tidy up everything except code.
        parts = re.split(r"(^ *(?:[-*] +|\d+\. +)*```.*?^ *```$)", text, flags=re.S | re.M)
        for i in range(0, len(parts), 2):
            parts[i] = re.sub(r"[ \t]+$", "", parts[i], flags=re.M)
            parts[i] = re.sub(r"\n{3,}", "\n\n", parts[i])
        return "".join(parts).strip()

    # Links

    def _relative(self, target):
        return posixpath.relpath(target, posixpath.dirname(self.target))

    def _api_target(self, name, member=""):
        t = self.site.types.get(name)
        if not t:
            return None
        anchor = {"PropertyIndex": "properties", "MethodIndex": "methods"}.get(member)
        if anchor and not any((m.kind == "Property") == (anchor == "properties") for m in t.members):
            anchor = None
        if any(m.name == member for m in t.members):
            anchor = member.lower()
        return self._relative(f"api/{t.framework}/{name}.md") + (f"#{anchor}" if anchor else "")

    def _link_target(self, a):
        """Where a link leads in the output, or None if there is nothing there."""
        call = re.search(r"CAAlink\(([^)]*)\)", a.get("onclick", ""))
        if call:
            args = [x.strip() for x in re.findall(r"'([^']*)'", call[1])] + [""] * 4
            return self._api_target(args[2], args[3])
        href = a.get("href", "").strip()
        if re.match(r"https?:|mailto:", href, re.I):
            return href
        path = href.partition("#")[0].replace("\\", "/")
        if not path:
            return None
        api = STEM.match(posixpath.splitext(posixpath.basename(path))[0])
        if api and api[2] in self.site.types:
            return self._api_target(api[2])
        target = self.site.targets.get(self._source_path(path).lower())
        return self._relative(target) if target else None

    def _source_path(self, path):
        return posixpath.normpath(posixpath.join(posixpath.dirname(self.source), path))

    def _convert_links(self, body):
        for area_map in body("map"):
            links = [(a.get("alt"), self._link_target(a)) for a in area_map("area")]
            lines = [f"- [{alt}]({target})" for alt, target in links if alt and target]
            if lines:
                self._keep(area_map, "\n".join(lines))
        for a in body("a"):
            target = self._link_target(a)
            if target and _text(a):
                a.attrs = {"href": target}
            else:
                a.unwrap()

    def _convert_images(self, body):
        for img in body("img"):
            source = self.site.files.get(self._source_path(img.get("src", "")).lower())
            if not source or any(d in source for d in DECORATION):
                img.decompose()
                continue
            if source not in self.images:
                self.images.append(source)
            alt = img.get("alt") or posixpath.splitext(posixpath.basename(source))[0]
            img.attrs = {"src": self._relative(f"guides/{source}"), "alt": " ".join(alt.split())}

    # Blocks

    def _keep_trees(self, body):
        def object_link(a, name):
            call = re.search(r"CAAlink\(([^)]*)\)", a.get("onclick", "")) if a else None
            args = [x.strip() for x in re.findall(r"'([^']*)'", call[1])] if call else []
            label = args[2] if len(args) > 2 else OBJECTS.get(name)
            if not label:
                raise ParseError(f"{self.source}: no text known for diagram picture {name!r}")
            target = self._link_target(a) if a else None
            target = target or self._api_target(label)
            return label, f"[{label}]({target})" if target else label

        def inherits(name, base):
            types = self.site.types
            return base in types[name].bases if name in types and base in types else None

        for table in body("table"):
            if not table.decomposed and is_tree(table):
                self._keep(table, render_tree(table, object_link, self._link_target, inherits))
        for block in body(["p", "div"]):
            if not block.decomposed and is_tree(block) and not any(is_tree(b) for b in block(["p", "div"])):
                self._keep(block, render_tree(block, object_link, self._link_target, inherits))

    def _keep_code(self, body):
        for tag in body(["table", "pre"]):
            if tag.decomposed or tag.parent is None:
                continue
            if tag.name == "table" and not ("code" in tag.get("class", []) and tag("pre")):
                continue
            code = "\n".join(line.rstrip() for line in self._code_text(tag).replace("\xa0", " ").splitlines()).strip("\n")
            if code.strip():
                self._keep(tag, f"```vb\n{code}\n```")
            else:
                tag.decompose()

    @staticmethod
    def _code_text(tag):
        """Text of a code block. Some hold lines outside <pre>, where only tags break lines."""
        for br in tag("br"):
            br.replace_with("\n" if br.find_parent("pre") else "\ue002")
        if tag.name == "pre":
            return tag.get_text()
        for text in tag.find_all(string=True):
            if not text.find_parent("pre"):
                text.replace_with(re.sub(r"\s+", "\ue003", text))
        for block in tag(["pre", "p", "div", "tr", "td"]):
            block.insert(0, "\ue004")
            block.append("\ue004")
        text = re.sub("\ue003*\ue004[\ue003\ue004]*", "\n", tag.get_text())
        return re.sub("\ue003+", " ", re.sub("\ue003*\ue002\ue003*", "\n", text))

    def _keep_tables(self, body):
        for table in reversed(body("table")):  # inner tables first
            for text in [t for row in table("tr") for t in row.find_all(string=True, recursive=False) if t.strip()]:
                if cell := text.find_previous_sibling(["td", "th"]) or text.find_next_sibling(["td", "th"]):
                    cell.append(text.extract())
            rows = [row(["td", "th"]) for row in table("tr")]
            rows = [r for r in rows if r]
            columns = max(map(len, rows), default=0)
            has_blocks = any("\ue000" in c.get_text() or c(["table", "img", *HEADINGS]) for r in rows for c in r)
            is_data = table("th") or not any(c(BLOCKS) for r in rows for c in r)
            if columns < 2 or len(rows) < 2 or has_blocks or not is_data:
                for tag in table(["thead", "tbody", "tfoot", "tr", "td", "th", "caption"]):
                    tag.name = "div"
                    tag.attrs = {}
                table.name = "div"
                continue
            lines = ["| " + " | ".join([self._cell(c) for c in r] + [""] * (columns - len(r))) + " |" for r in rows]
            lines.insert(1, "|" + " --- |" * columns)
            self._keep(table, "\n".join(lines))

    def _cell(self, cell):
        for tag in cell(["br", "p", "div", "li"]):
            tag.insert_before(" ")
            if tag.name != "br":
                tag.insert_after(" ")
                tag.unwrap()
            else:
                tag.decompose()
        for tag in cell(["ul", "ol"]):
            tag.unwrap()
        cell.name = "div"
        return " ".join(self._markdown(cell).split()).replace("|", "\\|")

    def _normalise(self, body, title):
        for bold in body(["b", "strong"]):
            if bold.find(style=re.compile(r"font-weight:\s*(400|normal)")):
                bold.unwrap()
        for tag in body(["b", "strong", "i", "em"]):
            if not _text(tag):  # markdownify would drop the space inside
                tag.unwrap()
        for h in body(HEADINGS):
            if not _text(h):
                h.name = "p"
        heads = body(HEADINGS)
        if heads and _text(heads[0]).lower() == title.lower():
            heads.pop(0).decompose()
        levels = sorted({h.name for h in heads})
        for h in heads:
            h.name = f"h{levels.index(h.name) + 2}"
            for img in h("img"):
                h.insert_after(img.wrap(self.soup.new_tag("p")).extract())
        for text in body.find_all(string=True):
            clean = re.sub(r"\s+", " ", text)
            clean = re.sub(r"<(?=/?[A-Za-z])", r"\\<", clean)
            clean = re.sub(r"(?<!\S)(#{1,6})(?!\S)", r"\\\1", clean)
            if clean != text:
                text.replace_with(NavigableString(clean))

    @staticmethod
    def _markdown(tag):
        return re.sub(r"\[\s*\]", "", MARKDOWN.convert_soup(tag))


def _is_only_code(path):
    soup = BeautifulSoup(path.read_text("cp1252"), "lxml")
    for tag in soup(["head", "pre"]):
        tag.decompose()
    return not soup.get_text(strip=True)


def _text(tag):
    return " ".join(tag.get_text(" ").split())
