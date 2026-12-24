"""Rebuild the object diagrams, which the guides draw row by row from small pictures.

A row is a run of 17-pixel cells (blank, vertical line or branch) followed by the picture of an
object. The lines are UML: a triangle means "is a kind of", an arrow "refers to", and a plain line
"contains".
"""
import posixpath
from dataclasses import dataclass

from bs4 import NavigableString, Tag

BLANK, LINE, TRIANGLE_LINE = "blank", "line", "triangle line"
BRANCH, LAST, TRIANGLE_BRANCH, TRIANGLE_LAST, ARROW_BRANCH, ARROW_LAST = "+", "L", "%", "^", ">+", ">L"
CELLS = {
    "space": [BLANK],
    "space2": [BLANK, BLANK],
    "parlower": [LINE],
    "parderil": [TRIANGLE_LINE],
    "parmult": [BRANCH],
    "parchild": [LAST],
    "parchildHigh": [LAST],
    "parderim": [TRIANGLE_BRANCH],
    "parderimH": [TRIANGLE_BRANCH],
    "parderiv": [TRIANGLE_LAST],
    "parderiv1": [TRIANGLE_LAST],
    "parmula": [ARROW_BRANCH],
    "parchila": [ARROW_LAST],
}
BRANCHES = {BRANCH, LAST, TRIANGLE_BRANCH, TRIANGLE_LAST, ARROW_BRANCH, ARROW_LAST}
CONTINUES = {LINE, TRIANGLE_LINE, BRANCH, TRIANGLE_BRANCH, ARROW_BRANCH}
HORIZONTAL = {"parline", "parline2", "parshare"}
ARROW = "parlina"
# webppchild is a property name, but its picture is missing from the CHM.
IGNORED = {"yellbox", "purpbox", "bluebox", "uparrow", "webppchild"}
MORE = "rtarrow"
MARK = {"astrix": "◆"}
# Text of the pictures that no link or alt text explains, read from the pictures.
PROPERTIES = {
    "dractsheet": "ActiveSheet", "dractview": "ActiveView", "drrefview": "ReferenceView",
    "drrefcmp": "RefComponent", "dmippprevious": "PreviousResources", "dmippnext": "NextResources",
    "dmippprevchildact": "ChildrenActivities", "dmippprecact": "PrecedenceActivities",
    "dmippposprecact": "PossiblePrecedenceActivities", "dmippnextcfact": "NextCFActivities",
    "dmippprevcfact": "PreviousCFActivities", "dmippnextprfact": "NextPRFActivities",
    "dmippprevprfact": "PreviousPRFActivities", "mnufinslevel": "InsertionLevel", "dmippprc": "Processes",
    "dmipppro": "Products", "dmippres": "Resources", "propprism1limit": "FirstLimit",
    "propprism2limit": "SecondLimit", "prop1parmsets": "Direct", "prop2parmsets": "All",
    "mnufppprograms": "Programs", "mnufppdesignfeat": "DesignFeature", "mnufpptargetop": "TargetOperation",
    "mnufinitfilegen": "InitFileGenerator", "mnufgetoutstream": "GetOutputStream", "planeXY": "PlaneXY",
    "planeYZ": "PlaneYZ", "planeZX": "PlaneZX", "psttechobj": "TechnologicalObject", "getitem": "GetItem",
}
ARROW_PROPERTIES = {"drrefcmp", "mnufppdesignfeat"}
OBJECTS = {
    "doc": "Document", "docWithmethod": "Document", "partdocWithmethod": "PartDocument",
    "applicat": "Application", "applong": "Application", "docs": "Documents", "sketshap": "SketchBasedShape",
    "sketch": "Sketch", "prism": "Prism", "limit": "Limit", "product": "Product", "drpgset": "DrawingPageSetup",
    "drview": "DrawingView", "drviewl": "DrawingView", "drviews": "DrawingViews", "drsheet": "DrawingSheet",
    "drsheets": "DrawingSheets", "draftdoc": "DrawingDocument", "wrkscen": "Scene", "group": "Group",
    "annview": "AnnotatedView", "mark2d": "Marker2D", "mark3d": "Marker3D", "hyperlink": "Hyperlink",
    "productscene": "ProductScene", "inertia": "Inertia", "section": "Section", "clash": "Clash",
    "distance": "Distance", "part": "Part", "partlong": "Part", "windows": "Windows", "viewer3d": "Viewer3D",
    "webappli": "WebApplication", "constrs": "Constraints", "constrnt": "Constraint", "hole": "Hole",
}
CONNECTORS = CELLS.keys() | HORIZONTAL | {ARROW}
INTRO = "Object tree: an indented object is contained in the one above it, unless noted."


@dataclass
class _Row:
    width: int
    level: int
    name: str


def picture(img):
    """Name of a diagram picture without folder and extension, or None for any other picture."""
    folder, name = posixpath.split(img.get("src", ""))
    return posixpath.splitext(name)[0] if "AutomationImages" in folder else None


def is_tree(tag):
    names = [picture(i) for i in tag("img")]
    return any(n in CONNECTORS for n in names) and not any(is_tree(t) for t in tag("table"))


def render_tree(tag, object_link, page_link, inherits):
    """Return the diagram in `tag` as a nested Markdown list.

    `object_link(a, name)` returns the name and Markdown link for an object picture inside link `a`
    (which may be None); `page_link(a)` returns the target of a link to another page, or None.
    `inherits(name, base)` returns what the API reference says, or None if it does not know a type.
    The reference decides because some diagrams contradict it.
    """
    lines, stack, columns = [], [], []
    for tokens in _rows(tag):
        if tokens is None:
            columns = []  # next table cell: its lines are not connected to those of the previous one
            continue
        _add_row(tokens, lines, stack, columns, object_link, page_link, inherits)
    return "\n".join([INTRO, "", *lines])


def _rows(tag):
    """Yield the pictures and texts of each drawn row, and None between table cells."""
    for cell in tag("td") or [tag]:
        tokens = []
        for node in cell.descendants:
            if isinstance(node, Tag) and node.name in ("br", "p", "div"):
                yield tokens
                tokens = []
            elif isinstance(node, Tag) and node.name == "img" or type(node) is NavigableString and node.strip():
                tokens.append(node)
        yield tokens
        yield None


def _add_row(tokens, lines, stack, columns, object_link, page_link, inherits):
    cells, properties, objects, notes, more, refers = [], [], [], [], [], False
    for token in tokens:
        a = token.find_parent("a")
        if not isinstance(token, Tag):
            notes.append(" ".join(token.split()))
            continue
        name = picture(token)
        if name in CELLS:
            if not (objects or properties or any(c in BRANCHES for c in cells)):
                cells += CELLS[name]
        elif name == ARROW:
            refers = True
        elif name == MORE:
            if a and (target := page_link(a)):
                more.append(f"[{token.get('alt') or 'more'}]({target})")
        elif name in PROPERTIES:
            properties.append(PROPERTIES[name])
            refers |= name in ARROW_PROPERTIES
        elif name in MARK:
            notes.append(MARK[name])
        elif name and name not in HORIZONTAL | IGNORED:
            objects.append(object_link(a, name))
    kinds = _track_lines(cells, columns)
    if not (objects or properties or notes):
        return
    while stack and stack[-1].width >= max(len(cells), 1) and cells:
        stack.pop()
    if not cells:
        stack.clear()
    level = stack[-1].level + 1 if stack else 0
    text = " → ".join(link for _, link in objects)
    if properties:
        text = ", ".join(f"`{p}`" for p in properties) + (f": {text}" if text else "")
    text = " ".join([text, *notes]).strip()
    relation = kinds[-1] if kinds else BRANCH
    name = objects[-1][0] if objects else " ".join(properties or notes)
    parent = stack[-1].name if stack else None
    drawn = relation == TRIANGLE_LINE and parent
    known = inherits(name, parent) if parent and not properties else None
    if known or drawn and known is None:
        text += f" (kind of {parent})"
    elif drawn:
        text += f" (drawn as a kind of {parent}, but the API reference disagrees)"
    elif refers or relation == ARROW_LAST:
        text += " (referenced)"
    if more:
        text += f" ({', '.join(more)})"
    lines.append("  " * level + f"- {text}")
    stack.append(_Row(len(cells), level, name))


def _track_lines(cells, columns):
    """Update what kind of line runs down each column and return the kind of each cell of this row."""
    kinds = []
    for i, cell in enumerate(cells):
        running = columns[i] if i < len(columns) else None
        if cell in (TRIANGLE_LINE, TRIANGLE_BRANCH, TRIANGLE_LAST):
            kinds.append(TRIANGLE_LINE)
        elif cell in (ARROW_BRANCH, ARROW_LAST):
            kinds.append(ARROW_LAST)
        else:
            kinds.append(running or LINE)
    columns[:] = [
        (TRIANGLE_LINE if k == TRIANGLE_LINE else LINE) if c in CONTINUES else None for c, k in zip(cells, kinds)
    ]
    return kinds
