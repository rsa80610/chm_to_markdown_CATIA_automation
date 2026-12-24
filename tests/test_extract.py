"""Extraction and version check.

Tests on real help files are skipped when the CHMs are absent. They are looked up in the
folder above the repo, or in the folder named by the CATIA_CHM_DIR environment variable.
"""
import os
from pathlib import Path

import pytest

from chm2md.extract import ExtractError, UnsupportedRelease, check_release, extract

CHM_DIR = Path(os.environ.get("CATIA_CHM_DIR", Path(__file__).parents[2]))


def real_chm(release):
    chm = CHM_DIR / f"V5Automation-{release}.chm"
    if not chm.is_file():
        pytest.skip(f"{chm} not available")
    return chm


def page_tree(root, page):
    folder = root / "generated/interfaces/DemoInterfaces"
    folder.mkdir(parents=True)
    (folder / "interface_Demo_1.htm").write_text(page)
    return root


def test_golden_file_extracts_completely_without_warning(tmp_path, recwarn):
    chm = real_chm("V5-6R2025")
    # hh.exe silently extracts nothing if it is given a path with a space.
    dest = tmp_path / "out put 測試"
    extract(chm, dest)
    check_release(chm, dest)
    assert not recwarn.list
    assert len([p for p in dest.rglob("*") if p.is_file()]) == 3919
    assert len(list(dest.glob("generated/interfaces/*/interface_*.htm"))) == 1165


def test_same_layout_release_converts_with_warning(tmp_path):
    chm = real_chm("V5-6R2022")
    extract(chm, tmp_path / "out")
    with pytest.warns(UserWarning, match="untested release"):
        check_release(chm, tmp_path / "out")


@pytest.mark.parametrize("release", ["V5R19", "V5-6R2017"])
def test_older_layout_is_refused(tmp_path, release):
    chm = real_chm(release)
    extract(chm, tmp_path / "out")
    with pytest.raises(UnsupportedRelease, match="V5-6R2025"):
        check_release(chm, tmp_path / "out")


def test_layout_check_without_real_files(tmp_path):
    other = tmp_path / "other.chm"
    other.write_bytes(b"not the golden file")
    new = page_tree(tmp_path / "new", "<section id='maindesc'>Demo</section>")
    old = page_tree(tmp_path / "old", "<h1>Demo<font size=-1> (Object)</font></h1>")
    with pytest.warns(UserWarning, match="untested release"):
        check_release(other, new)
    with pytest.raises(UnsupportedRelease):
        check_release(other, old)


def test_missing_input_is_reported(tmp_path):
    with pytest.raises(ExtractError, match="not found"):
        extract(tmp_path / "missing.chm", tmp_path / "out")


def test_non_chm_input_is_reported(tmp_path):
    fake = tmp_path / "fake.chm"
    fake.write_bytes(b"hello")
    with pytest.raises(ExtractError, match="not a CHM"):
        extract(fake, tmp_path / "out")


def test_corrupt_chm_is_reported(tmp_path):
    corrupt = tmp_path / "corrupt.chm"
    corrupt.write_bytes(b"ITSF" + b"\0" * 5000)
    with pytest.raises(ExtractError, match="hh.exe"):
        extract(corrupt, tmp_path / "out")


def test_non_empty_destination_is_left_alone(tmp_path):
    chm = tmp_path / "a.chm"
    chm.write_bytes(b"ITSF")
    dest = tmp_path / "out"
    dest.mkdir()
    (dest / "mine.txt").write_text("keep")
    with pytest.raises(ExtractError, match="not empty"):
        extract(chm, dest)
    assert (dest / "mine.txt").read_text() == "keep"
