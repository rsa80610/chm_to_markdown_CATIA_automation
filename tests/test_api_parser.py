"""API parser tests on invented pages that copy the markup traps of the real ones."""
import pytest

from chm2md.api_parser import ParseError, parse_reference

HEAD = "<html><body><h1 class='title1'> {0}<font style='font-size:small;'> ({1})</font> </h1><main id='main'>"
MEMBER = "<a id=\"{0}\"></a><dt class='dtmethod'>\n<span class='property'>{1}</span></dt>\n  <dd class='ddmethod'>{2}</dd>\n"


def link(name, label=None):
    return f"""<script type="text/javascript"> activateLink('{name}','{label or name}')</script>"""


def object_page(name, members=(), description="", kind="Object"):
    index = "".join(
        f"<tr><td id='tdleft'><a href=\"#{m}\"><b>{m}</b></a></td><td id='tdright'>  About {m}.\n</td></tr>"
        for m, _, _ in members
    )
    body = "".join(MEMBER.format(*m) for m in members)
    return (
        HEAD.format(name, kind)
        + f"<section id='maindesc'>\n<b><i> A {name}.</i></b><br>{description}<section id='idxsum'>{index}</section>"
        + f"<section id='objdesc'><article id='fctdef' class='defblock'><dl>{body}</article></section></main></body></html>"
    )


def param(name, text):
    return f"<dt><span class='paramitem'> {name}</span></dt>\n   <dd>   {text}\n </ dd>\n"


@pytest.fixture
def parse(tmp_path):
    def run(pages, parents=()):
        root = tmp_path / "generated/interfaces"
        (root / "_index").mkdir(parents=True)
        (root / "DemoItf").mkdir()
        for stem, page in pages.items():
            (root / "DemoItf" / f"{stem}.htm").write_text(page, encoding="cp1252")
        tree = "".join(f'fatherLink["{child}"]="{father}"; \n' for child, father in parents)
        (root / "_index/jsTree.js").write_text(tree)
        return parse_reference(tmp_path)

    return run


@pytest.fixture
def member(parse):
    """Parse one member of an object named Demo; Other exists as a link target."""

    def run(signature, body=""):
        name = signature.split("<")[0].split("(")[0].split()[1]
        pages = {
            "interface_Demo_1": object_page("Demo", [(name, signature, body)]),
            "interface_Other_2": object_page("Other"),
        }
        return parse(pages)["Demo"].members[0]

    return run


def test_function_signature_keeps_chm_parameter_order(member):
    m = member(f"Func AddThing({link('Other')} <span class='param'>iOther</span>,{link('double')} <span class='param'>iX</span>) As {link('Other')} ")
    assert m.signature == "Func AddThing(Other iOther, double iX) As Other"
    assert (m.kind, m.name, m.returns) == ("Func", "AddThing", "Other")
    assert [(p.type, p.name) for p in m.params] == [("Other", "iOther"), ("double", "iX")]
    assert m.summary == "About AddThing."


def test_sub_and_property_signatures(member, tmp_path):
    m = member(f"Property Size() As {link('long')}  (Read Only)")
    assert m.signature == "Property Size As long (Read Only)"
    assert (m.kind, m.returns, m.access, m.params) == ("Property", "long", "Read Only", [])


def test_write_only_property_keeps_its_parameter(member):
    m = member(f"Property Mode({link('long')} <span class='param'>iMode</span>) (Write Only)")
    assert m.signature == "Property Mode(long iMode) (Write Only)"
    assert (m.returns, m.access) == ("", "Write Only")


def test_unreadable_signature_fails_loudly(member):
    with pytest.raises(ParseError, match="interface_Demo_1"):
        member("Event Boom() As long")


def test_parameters_are_described_and_nothing_undeclared_is_lost(member):
    m = member(
        f"Sub Go({link('long')} <span class='param'>iA</span>)",
        " Goes.\n<dl><dt> <b>Parameters:</b></dt><dd><dl class='paramlist'>"
        + param("iA", "The\n   first <tt>value</tt>.<br><b>Legal values</b>:<dl><dt>\"X\"</dt><dt>\"Y\"</dt></dl>")
        + param("iGhost", "Not in the signature.")
        + "</dl></dd></dl>",
    )
    assert m.description == "Goes."
    assert (m.params[0].name, m.params[0].description) == (
        "iA",
        'The first `value`.\n**Legal values**:\n- "X"\n- "Y"',
    )
    assert (m.params[1].type, m.params[1].name, m.params[1].description) == ("", "iGhost", "Not in the signature.")


def test_sections_and_code_layout(member):
    m = member(
        "Sub Go()",
        "Goes.<dl><dt class='return'> <b>Returns:</b> </dt>\n<dd> Nothing. <! @sample >\n<dt><b>Example:</b>\n<dd>Run:\n"
        "<pre>\n If a &lt; b Then\n   x.<font color=\"red\">Go</font>\n End If\n</pre>\n<dt><b>Example2</b><dd>Again.</dl>",
    )
    assert m.sections == [
        ("Returns", "Nothing."),
        ("Example", "Run:\n```vb\n If a < b Then\n   x.Go\n End If\n```"),
        ("Example2", "Again."),
    ]


def test_unclosed_code_block_does_not_swallow_the_next_section(member):
    m = member("Sub Go()", "Goes.<dl><dt><b>Example:</b><dd><pre class=\"code\">x.Go\n</dl><dl><dt><b>See also:</b><dd>More.</dl>")
    assert m.sections == [("Example", "```vb\nx.Go\n```"), ("See also", "More.")]


def test_unclosed_code_block_ends_at_a_section_even_if_a_later_block_is_closed(member):
    m = member("Sub Go()", "<dl><dt><b>Example:</b><dd><pre>x.Go\n<dt><b>Example:</b><dd><pre>y.Go</pre></dl>")
    assert m.sections == [("Example", "```vb\nx.Go\n```"), ("Example", "```vb\ny.Go\n```")]


def test_line_breaks_in_code_and_definition_lists_do_not_join_words(member):
    m = member("Sub Go()", "<dl><dt>S_OK</dt><dd>Fine.<dt>E_FAIL</dt><dd>Bad.</dl><pre>Dim a<br>Dim b<br>\nDim c</pre>")
    assert m.description == "- S_OK: Fine.\n- E_FAIL: Bad.\n```vb\nDim a\nDim b\nDim c\n```"


def test_unclosed_code_block_does_not_swallow_the_next_member(parse):
    members = [("A", "Sub A()", "<pre>x.A\n"), ("B", "Sub B()", "Second.<pre>x.B</pre>")]
    a, b = parse({"interface_Demo_1": object_page("Demo", members)})["Demo"].members
    assert (a.description, b.description) == ("```vb\nx.A\n```", "Second.\n```vb\nx.B\n```")


def test_references_become_ref_links_only_when_the_target_exists(member):
    m = member(
        "Sub Go()",
        f"See {link('Other')}, {link('Missing')}, "
        "<script type=\"text/javascript\"> activateLinkAnchor('Other','Size','Other.Size') </script>, "
        "<script type=\"text/javascript\"> activateLinkAnchor('','Stop','Stop') </script> and "
        '<a href="../DemoItf/interface_Other_2.htm">it</a>.',
    )
    assert m.description == (
        "See [Other](ref:Other), Missing, [Other.Size](ref:Other#Size), [Stop](ref:Demo#Stop) and [it](ref:Other)."
    )


def test_link_anchor_that_runs_on_into_the_sentence(member):
    m = member("Sub Go()", "<script type=\"text/javascript\"> activateLinkAnchor('Other','#Size for more. ','Other.Size for more. ') </script>")
    assert m.description == "[Other.Size for more.](ref:Other#Size)"


def test_text_that_only_looks_like_a_tag_is_kept(member):
    assert member("Sub Go()", "Call &lt;b&gt; then <executable> now, 1 < 2.").description == (
        r"Call \<b> then \<executable> now, 1 < 2."
    )


def test_malformed_definition_tag_does_not_eat_its_text(member):
    m = member("Sub Go()", "<dl><dt>0</dt><dd&gt;Not used</dd><dt>1</dt><dd>Used</dd></dl>")
    assert m.description == "- 0: Not used\n- 1: Used"


def test_summary_stops_before_an_example_that_runs_on(parse):
    page = object_page("Demo", [("Go", "Sub Go()", "")]).replace("About Go.", "Goes <!-- @sample --><dt><b>Example:</b> x.")
    assert parse({"interface_Demo_1": page})["Demo"].members[0].summary == "Goes"


def test_table_rows_stay_separate(member):
    m = member("Sub Go()", "Modes:<table><tr><td>catA</td> <td>First</td></tr>\n<tr><td > catB </td><td > Second </td></tr></table>")
    assert m.description == "Modes:\n- catA: First\n- catB: Second"


def test_uppercase_tags_work_like_lowercase_ones(member):
    m = member("Sub Go()", "<table><tr><TH>code</TH><TH>meaning</TH></tr></table>One<BR>Two <LI>Three")
    assert m.description == "- code: meaning\nOne\nTwo\n- Three"


def test_inheritance_runs_from_nearest_to_root(parse):
    pages = {f"interface_{n}_{i}": object_page(n) for i, n in enumerate(["Root", "Mid", "Leaf"])}
    types = parse(pages, [("interface_Mid_1", "interface_Root_0"), ("interface_Leaf_2", "interface_Mid_1")])
    assert types["Leaf"].bases == ["Mid", "Root"]
    assert types["Root"].bases == []


def test_object_page_fields(parse):
    demos = parse({"interface_Demos_1": object_page("Demos", description=" Holds caf\xe9s.", kind="Collection")})["Demos"]
    assert (demos.kind, demos.framework) == ("collection", "DemoItf")
    assert demos.source == "generated/interfaces/DemoItf/interface_Demos_1.htm"
    assert (demos.summary, demos.description) == ("A Demos.", "Holds caf\xe9s.")


def test_enum_values_with_and_without_descriptions(parse):
    page = (
        HEAD.format("DemoMode", "Enumeration")
        + "<section id='maindesc'><section id='objdef'><dl><dt class='dt1'>enum <b>DemoMode</b> {<pre class='light'>\n  catA,\n  catB\n</pre>}\n"
        "</dt><dd class='dd1'><b><i> The mode.</i></b><br><dl class='desclist'><dt> <b>Values:</b></dt><dd><dl class='valuelist'>"
        + param("catA", "First\n   mode")
        + "</dl></dd></dl></dd></dl></section></section></main></body></html>"
    )
    mode = parse({"enum_DemoMode_1": page})["DemoMode"]
    assert (mode.kind, mode.summary, mode.description) == ("enumeration", "The mode.", "")
    assert [(v.name, v.description) for v in mode.values] == [("catA", "First mode"), ("catB", "")]


def test_typedef(parse):
    page = (
        "<html><body><h1 class='title1'>DemoText Typedef </h1> <p align='right'>in Demo</p><main id='main'><section id='maindesc'><section id='objdef'><dl>"
        "<dt class='dt1'>\ntypedef sequence<WCHAR> DemoText</dt><dd class='dd1'>\n<b><i>  A string.</i></b><br>\n</dd></section></section></main></body></html>"
    )
    text = parse({"typedef_DemoText_1": page})["DemoText"]
    assert (text.kind, text.summary) == ("typedef", "A string.")
    assert text.definition == "typedef sequence<WCHAR> DemoText"
