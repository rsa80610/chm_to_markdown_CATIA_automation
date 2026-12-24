"""Expected output for one invented page of each kind."""
from chm2md.api_markdown import write_api
from chm2md.api_parser import ApiType, Member, Param, Value


def api_type(name, kind, bases=(), framework="DemoItf", **fields):
    return ApiType(name, kind, framework, f"generated/interfaces/{framework}/x_{name}_1.htm", list(bases), **fields)


ROOT = api_type("AnyObject", "object", ["IUnknown"], "System", summary="The root.", members=[
    Member("Name", "Property", "Property Name As CATBSTR", "CATBSTR", "", "The name.", [], "The name."),
])
UNKNOWN = api_type("IUnknown", "object", [], "System")
DEMO = api_type("Demo", "object", ["AnyObject", "IUnknown"], summary="A demo.", description="See [Mode](ref:Mode).",
    sections=[("Example", "```vb\nSet d = x\n```")],
    members=[
        Member("Go", "Sub", "Sub Go(Mode iMode, long iN)", "", "", "Goes.", [
            Param("Mode", "iMode", "How:\n- fast\n```vb\n  a\n```"), Param("long", "iN"), Param("", "oX", "Extra."),
        ], "Goes on.\n[Size](ref:Demo#Size), [Name](ref:AnyObject#Name) and [Gone](ref:Demo#Gone).",
            [("Returns", "Nothing."), ("Example", "Run:\n```vb\nd.Go 1, 2\n```")]),
        Member("Size", "Property", "Property Size As long (Read Only)", "long", "Read Only", "The size.", []),
    ])
MODE = api_type("Mode", "enumeration", summary="The mode.", values=[Value("catA", "First."), Value("catB")])
TEXT = api_type("Text", "typedef", definition="typedef any Text", summary="A text.")


def write(tmp_path):
    write_api({t.name: t for t in (UNKNOWN, ROOT, DEMO, MODE, TEXT)}, tmp_path, "V5-TEST")
    return tmp_path


def read(path):
    return path.read_bytes().decode("utf-8")


def test_object_page(tmp_path):
    assert read(write(tmp_path) / "api/DemoItf/Demo.md") == """\
---
object: Demo
kind: object
framework: DemoItf
inherits: [AnyObject]
release: V5-TEST
source: generated/interfaces/DemoItf/x_Demo_1.htm
---

# Demo (Object)

Framework: DemoItf
Inherits: [IUnknown](../System/IUnknown.md) > [AnyObject](../System/AnyObject.md) > Demo

A demo.

See [Mode](Mode.md).

**Example:**
```vb
Set d = x
```

## Inherited members

- [AnyObject](../System/AnyObject.md): `Name`

## Properties

### Size

```vb
Property Size As long (Read Only)
```

The size.

## Methods

### Go

```vb
Sub Go(Mode iMode, long iN)
```

Goes on.
[Size](#size), [Name](../System/AnyObject.md#name) and [Gone](Demo.md).

**Parameters:**
- `iMode`: How:
  - fast
  ```vb
    a
  ```
- `oX`: Extra.

**Returns:** Nothing.

**Example:** Run:
```vb
d.Go 1, 2
```
"""


def test_metadata_leaves_out_com_plumbing_without_anyobject(tmp_path):
    items = api_type("Items", "object", ["IDispatch", "IUnknown"])
    dispatch = api_type("IDispatch", "object", ["IUnknown"], "System")
    write_api({t.name: t for t in (items, dispatch, UNKNOWN)}, tmp_path, "V5-TEST")
    page = read(tmp_path / "api/DemoItf/Items.md")
    assert "inherits:" not in page
    assert "Inherits: [IUnknown](../System/IUnknown.md) > [IDispatch](../System/IDispatch.md) > Items" in page


def test_enumeration_page(tmp_path):
    page = read(write(tmp_path) / "api/DemoItf/Mode.md")
    assert "inherits" not in page
    assert page.endswith("""\
# Mode (Enumeration)

Framework: DemoItf

The mode.

**Values:**
- `catA`: First.
- `catB`
""")


def test_typedef_page(tmp_path):
    assert read(write(tmp_path) / "api/DemoItf/Text.md").endswith("""\
# Text (Typedef)

Framework: DemoItf

```
typedef any Text
```

A text.
""")


def test_members_tsv(tmp_path):
    assert read(write(tmp_path) / "members.tsv") == (
        "object\tmember\tkind\tsignature\tsummary\tfile\n"
        "Demo\tSize\tProperty\tProperty Size As long (Read Only)\tThe size.\tapi/DemoItf/Demo.md\n"
        "Demo\tGo\tSub\tSub Go(Mode iMode, long iN)\tGoes.\tapi/DemoItf/Demo.md\n"
        "AnyObject\tName\tProperty\tProperty Name As CATBSTR\tThe name.\tapi/System/AnyObject.md\n"
    )


def test_parameter_known_only_from_the_text_is_listed(tmp_path):
    params = [Param("long", "iA", ""), Param("", "oB", "")]
    member = Member("Get", "Func", "Func Get(long iA) As boolean", "boolean", "", "", params)
    write_api({"Box": ApiType("Box", "object", "DemoItf", "x/Box.htm", [], members=[member])}, tmp_path, "V5-TEST")
    page = (tmp_path / "api/DemoItf/Box.md").read_text("utf-8")
    assert "**Parameters:**\n- `oB`\n" in page
