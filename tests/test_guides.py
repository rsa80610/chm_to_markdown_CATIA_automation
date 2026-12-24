"""Guide conversion on invented pages that copy the layouts of the real ones."""
import pytest

from chm2md.api_parser import ApiType, Member, ParseError
from chm2md.guides import write_guides

OBJ = "../CAAScrAutomationImages/images/"


def api_type(name, members=(), bases=()):
    return ApiType(name, "object", "DemoItf", f"x/{name}.htm", list(bases), members=[
        Member(m, "Sub", f"Sub {m}()", "", "", "", []) for m in members
    ])


TYPES = {n: api_type(n) for n in ("Root", "Shape", "Box", "Sketch", "Items", "Item")} | {
    "Tool": api_type("Tool", ["Run"]),
    "Circle": api_type("Circle", bases=["Shape", "AnyObject"]),
    "Oval": api_type("Oval", bases=["Shape"]),
}


@pytest.fixture
def convert(tmp_path):
    """Write {path below online/: content}, convert, and return a reader for the output."""

    def run(files):
        for name, content in files.items():
            path = tmp_path / "in/online" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content if isinstance(content, bytes) else content.encode("cp1252"))
        write_guides(tmp_path / "in", tmp_path / "out", TYPES, "V5-TEST")
        return lambda name: (tmp_path / "out" / name).read_bytes().decode("utf-8")

    return run


def body(convert, content, **files):
    page = f"<html><head><title>T</title></head><body>{content}</body></html>"
    text = convert({"Sec/Page.htm": page, **files})("guides/Sec/Page.md")
    return text.split("\n# T\n", 1)[1].strip()


def idl(name, *more):
    args = ", ".join(f"'{a}'" for a in ("IDL", "DemoItf", name, *more))
    return f"""<a href="#" onclick="javascript:CAAlink({args});return false;">"""


def test_use_case_page(convert):
    page = """<html><head><title>Making
 Boxes</title><script src="x.js"></script></head><body>
<table><tr><td><h2>Part Design</h2></td><td><h2><a name="Top"></a>Making a Box</h2></td></tr></table><hr>
<!null ----comment---->
<table><tr><td><img src="../CAAScrBase/images/atarget.gif"></td><td>This macro makes
 a <b>box</b> of 1 &lt;unit&gt; caf\xe9.<ul><li>One<li>Two</ul></td></tr>
<tr><td></td><td><h4>Step</h4><table class="code"><tr><td><pre><font color="#008000">' Set</font>
  x = 1 &amp; "a"


y</pre></td></tr></table><p><img src="images/box.gif" width="4"></p></td></tr></table>
<p>[<a href="#Top">Top</a>]</p><hr><p><i>Copyright \xa9 2004, Dassault Syst\xe8mes. All rights reserved.</i></p></body></html>"""
    read = convert({"Sec/Page.htm": page, "Sec/images/box.gif": b"GIF"})
    assert read("guides/Sec/Page.md") == """\
---
title: "Making a Box"
kind: guide
topic: "Part Design"
section: Sec
release: V5-TEST
source: online/Sec/Page.htm
---

# Making a Box

This macro makes a **box** of 1 \\<unit> café.

- One
- Two

## Step

```vb
' Set
  x = 1 & "a"


y
```

![box](images/box.gif)
"""
    assert read("guides/Sec/images/box.gif") == "GIF"


def test_links(convert):
    other = "<html><head><title>O</title></head><body>x</body></html>"
    text = body(
        convert,
        f"{idl('Tool')}Tool</a>, {idl('Tool', 'Run')}Run</a>, {idl('Tool', 'MethodIndex')}Methods</a>, {idl('Gone')}Gone</a>, "
        "<a href='../Two/Other.htm#Step1'>other</a>, <a href='macros/M.CATScript'>macro</a>, <a href='MSource.htm'>source</a>, "
        "<a href='samples/A.CATPart'>part</a>, <a href='http://x.org/a'>web</a>, <a href='#Step'>step</a>",
        **{"Two/Other.htm": other, "Sec/macros/M.CATScript": "a", "Sec/MSource.htm": "<pre>a</pre>"},
    )
    assert text == (
        "[Tool](../../api/DemoItf/Tool.md), [Run](../../api/DemoItf/Tool.md#run), [Methods](../../api/DemoItf/Tool.md#methods), "
        "Gone, [other](../Two/Other.md), [macro](../../samples/Sec/M.CATScript), [source](../../samples/Sec/M.CATScript), "
        "part, [web](http://x.org/a), step"
    )


def test_macros_are_copied_and_only_unique_source_pages_are_kept(convert, tmp_path):
    page = "<html><body><pre>x = 1</pre></body></html>"
    read = convert({"Sec/macros/M.CATScript": "' caf\xe9\r\n", "Sec/MSource.htm": page, "Sec/OnlySource.htm": page})
    assert read("samples/Sec/M.CATScript") == "' caf\xe9\n"
    assert "# OnlySource\n\n```vb\nx = 1\n```\n" in read("guides/Sec/OnlySource.md")
    assert not (tmp_path / "out/guides/Sec/MSource.md").exists()


def test_data_table_and_layout_table(convert):
    text = body(
        convert,
        "<table><tr><th>Name</th><th>Use</th></tr><tr><td>a|b</td><td>one<br>two</td></tr></table>"
        "<table><tr><td>k</td><td>v</td></tr><tr><td>k2</td><td>v2</td></tr></table>"
        "<table><tr><td><p>Text</p><pre>code</pre></td></tr></table>",
    )
    assert "| Name | Use |\n| --- | --- |\n| a\\|b | one two |" in text
    assert "| k | v |\n| --- | --- |\n| k2 | v2 |" in text
    assert text.endswith("Text\n\n```vb\ncode\n```")


def test_headings_are_renumbered_below_the_title(convert):
    text = body(convert, "<h1>T</h1><h2>A</h2>a<h4>B</h4>b<h2>C</h2>c")
    assert text == "## A\n\na\n\n### B\n\nb\n\n## C\n\nc"


def test_image_map_becomes_links(convert):
    other = "<html><head><title>O</title></head><body>x</body></html>"
    text = body(
        convert,
        '<map name="M"><area href="Other.htm" alt="Part &amp; Co"><area href="#" alt="None"></map><img src="images/m.gif" usemap="#M">',
        **{"Sec/Other.htm": other, "Sec/images/m.gif": b"GIF"},
    )
    assert text.startswith("- [Part & Co](Other.md)")


def row(*cells):
    out = ""
    for c in cells:
        img = f'<img src="{OBJ}{c.lower()}.gif" width="17">'
        out += f"{idl(c)}{img}</a>" if c in TYPES else img
    return out + "<br>"


def test_containment_tree(convert):
    rows = (
        row("Root") + row("parmult", "Items") + row("parlower", "parchild", "Item") + row("parmult", "dractview", "Box")
        + row("parchild", "parline", "parlina", "Tool")
    )
    assert body(convert, f"<table><tr><td>{rows}</td></tr></table>") == """\
Object tree: an indented object is contained in the one above it, unless noted.

- [Root](../../api/DemoItf/Root.md)
  - [Items](../../api/DemoItf/Items.md)
    - [Item](../../api/DemoItf/Item.md)
  - `ActiveView`: [Box](../../api/DemoItf/Box.md)
  - [Tool](../../api/DemoItf/Tool.md) (referenced)"""


def test_inheritance_line_applies_to_every_branch_on_it(convert):
    # The triangle is drawn only once, at the top of a line that several objects hang from.
    rows = row("Shape") + row("parderim", "Circle") + row("parlower", "parchild", "Item") + row("parchild", "Oval")
    text = body(convert, f"<table><tr><td>{rows}</td></tr></table>")
    assert [line.split(")", 1)[1] for line in text.splitlines()[2:]] == ["", " (kind of Shape)", "", " (kind of Shape)"]


def test_reference_beside_an_inheritance_line(convert):
    # Shape refers to Sketch; Oval, further down the line that starts with a triangle, is a kind of Shape.
    rows = row("Shape") + row("parderil", "parchila", "Sketch") + row("parchild", "Oval")
    text = body(convert, f"<table><tr><td>{rows}</td></tr></table>")
    assert text.splitlines()[2:] == [
        "- [Shape](../../api/DemoItf/Shape.md)",
        "  - [Sketch](../../api/DemoItf/Sketch.md) (referenced)",
        "  - [Oval](../../api/DemoItf/Oval.md) (kind of Shape)",
    ]


def test_tree_columns_hang_from_the_row_above_and_link_to_other_diagrams(convert):
    other = "<html><head><title>O</title></head><body>x</body></html>"
    more = f'<a href="Other.htm"><img src="{OBJ}rtarrow.gif" alt="Box Diagram"></a>'
    page = (
        f"<table><tr><td colspan=2>{row('Root')}</td></tr><tr><td>{row('parchild', 'Box').replace('<br>', more)}</td>"
        f"<td>{row('parchild', 'Tool')}</td></tr></table>"
    )
    assert body(convert, page, **{"Sec/Other.htm": other}).splitlines()[2:] == [
        "- [Root](../../api/DemoItf/Root.md)",
        "  - [Box](../../api/DemoItf/Box.md) ([Box Diagram](Other.md))",
        "  - [Tool](../../api/DemoItf/Tool.md)",
    ]


def test_unknown_tree_picture_fails_loudly(convert):
    with pytest.raises(ParseError, match="mystery"):
        body(convert, f"<table><tr><td>{row('Root')}{row('parchild', 'mystery')}</td></tr></table>")


def test_code_table_keeps_lines_outside_pre(convert):
    text = body(
        convert,
        "<table class=code><tr><td><pre>  a\n...</pre> End Sub <p>b.Update<br>\n\t\t<font>c</font>\n d</p><pre></pre></td></tr></table>",
    )
    assert text == "```vb\n  a\n...\nEnd Sub\nb.Update\nc d\n```"


def test_blank_formatting_and_stray_table_text_keep_words_apart(convert):
    text = body(convert, "<p>new<i> </i>Case</p><table><tr><td>a</td> stray <td>b</td></tr><tr><td>c</td><td>d</td></tr></table>")
    assert text.startswith("new Case\n") and "| a stray | b |" in text


def test_quick_reference_is_dropped_only_from_the_page_header(convert):
    quick = "<tr><td class=quick>Quick Reference</td></tr>"
    text = body(convert, f"<table class=DocHeader><tr><td>x</td></tr>{quick}</table><table>{quick}</table>")
    assert text.count("Quick Reference") == 1


def test_the_api_reference_decides_what_is_a_kind_of_what(convert):
    # Drawn as contained although it inherits; drawn as inheriting although it does not; type not in the reference.
    rows = row("Shape") + row("parmult", "Oval") + row("parderiv", "Box") + "<br>" + row("Shape")
    rows += f'<img src="{OBJ}parderiv.gif">{idl("Gone")}<img src="{OBJ}gone.gif"></a><br>'
    text = body(convert, f"<table><tr><td>{rows}</td></tr></table>")
    assert [line.split("- ", 1)[1].split(" ", 1)[1:] for line in text.splitlines()[2:]] == [
        [], ["(kind of Shape)"], ["(drawn as a kind of Shape, but the API reference disagrees)"], [], ["(kind of Shape)"]
    ]


def test_legend_label_and_heading_icons(convert):
    legend = f'<p><b>Legend</b></p><p><img src="{OBJ}yellbox.gif"> Collection</p>'
    text = body(convert, f'{legend}<h4><img src="images/i.gif">Head</h4>x', **{"Sec/images/i.gif": b"GIF"})
    assert text == "## Head\n\n![i](images/i.gif)\n\nx"


def test_heading_with_only_an_image_keeps_the_image(convert):
    text = body(convert, '<h4><img src="images/i.gif"></h4><h4></h4>x', **{"Sec/images/i.gif": b"GIF"})
    assert text == "![i](images/i.gif)\n\nx"


def test_hash_signs_in_text_are_not_headings(convert):
    assert body(convert, "<p>####### <br># BOX #<br>#1 a#b</p>").splitlines()[1].strip() == "\\# BOX \\#"


def test_source_page_with_an_explanation_is_kept(convert):
    page = "<html><head><title>T</title></head><body><p>Read this</p><pre>x = 1</pre></body></html>"
    read = convert({"Sec/macros/M.CATScript": "x = 1", "Sec/MSource.htm": page})
    assert "Read this" in read("guides/Sec/MSource.md")
