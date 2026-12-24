"""The index and the command line, on invented files."""
import pytest

from chm2md import __main__ as cli
from chm2md.api_parser import ApiType, Member, ParseError
from chm2md.extract import ExtractError, UnsupportedRelease
from chm2md.index import write_index

TYPES = {
    n: ApiType(n, "object", f, f"x/{n}.htm", [], members=[Member("Run", "Sub", "Sub Run()", "", "", "", [])])
    for n, f in (("Zed", "AItf"), ("Box", "BItf"), ("Ant", "BItf"))
}


def test_index(tmp_path):
    for name, topic in (("One", 'topic: "Part Design"\n'), ("Two", "")):
        page = tmp_path / f"guides/Sec/{name}.md"
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(f'---\ntitle: "{name} [a] \\"q\\""\nkind: guide\n{topic}---\n\ntitle: "no"\n', "utf-8")
    (tmp_path / "samples/Sec").mkdir(parents=True)
    (tmp_path / "samples/Sec/M.CATScript").write_text("x")
    write_index(tmp_path, TYPES, "V5-TEST", "Demo.chm")
    text = (tmp_path / "INDEX.md").read_text("utf-8")
    assert text.startswith("---\ntitle: \"CATIA V5 Automation documentation\"\nkind: index\nrelease: V5-TEST\nsource: Demo.chm\n---\n")
    assert "Dassault Systèmes" in text and "not verified" in text and "57 members" not in text
    assert "3 types with 3 members" in text
    assert text.index("**AItf** (1): Zed") < text.index("**BItf** (2): Ant, Box")
    assert (
        "### Sec (Part Design)\n\n"
        '- [One \\[a\\] "q"](guides/Sec/One.md)\n- [Two \\[a\\] "q"](guides/Sec/Two.md)\n'
    ) in text
    assert "**samples/Sec**: M.CATScript" in text


def test_index_of_the_golden_release_states_what_is_missing(tmp_path):
    write_index(tmp_path, TYPES, "V5-6R2025", "Demo.chm")
    text = (tmp_path / "INDEX.md").read_text("utf-8")
    assert "57 members" in text and "not verified" not in text


def fake_convert(monkeypatch, error=None):
    def convert(chm, out):
        (out / "api").mkdir(parents=True)
        (out / "api/a.md").write_text("new")
        if error:
            raise error

    monkeypatch.setattr(cli, "convert", convert)


def test_output_is_written_and_reported(tmp_path, monkeypatch, capsys):
    fake_convert(monkeypatch)
    assert cli.main(["a.chm", "-o", str(tmp_path / "x/out")]) == 0
    assert (tmp_path / "x/out/api/a.md").read_text() == "new"
    assert "out" in capsys.readouterr().out


@pytest.mark.parametrize("error", [ExtractError("bad"), UnsupportedRelease("bad"), ParseError("bad")])
def test_a_failed_run_reports_one_line_and_leaves_no_output(tmp_path, monkeypatch, capsys, error):
    fake_convert(monkeypatch, error)
    assert cli.main(["a.chm", "-o", str(tmp_path / "out")]) == 1
    assert capsys.readouterr().err == "Error: bad\n"
    assert not (tmp_path / "out").exists()


def test_existing_files_are_never_overwritten(tmp_path, monkeypatch, capsys):
    fake_convert(monkeypatch)
    (tmp_path / "mine.txt").write_text("keep")
    assert cli.main(["a.chm", "-o", str(tmp_path)]) == 1
    assert "not empty" in capsys.readouterr().err
    assert [p.name for p in tmp_path.iterdir()] == ["mine.txt"]


def test_output_that_is_a_file_is_reported(tmp_path, capsys):
    (tmp_path / "f").write_text("keep")
    assert cli.main(["a.chm", "-o", str(tmp_path / "f")]) == 1
    assert capsys.readouterr().err.startswith("Error: ")


def test_missing_chm_is_reported(tmp_path, capsys):
    assert cli.main([str(tmp_path / "no.chm"), "-o", str(tmp_path / "out")]) == 1
    assert "not found" in capsys.readouterr().err
