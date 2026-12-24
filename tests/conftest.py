import os
import shutil
import tempfile
from pathlib import Path

import pytest

from chm2md.extract import GOLDEN_RELEASE, extract

CHM_DIR = Path(os.environ.get("CATIA_CHM_DIR", Path(__file__).parents[2]))


def real_chm(release):
    chm = CHM_DIR / f"V5Automation-{release}.chm"
    if not chm.is_file():
        pytest.skip(f"{chm} not available")
    return chm


@pytest.fixture(scope="session")
def golden(pytestconfig):
    """The extracted golden CHM, kept in .pytest_cache because extraction takes about 30 s."""
    chm = real_chm(GOLDEN_RELEASE)
    cache = pytestconfig.cache.mkdir("golden")
    done = cache / "extracted"
    if not done.is_dir():
        # Rename only a complete extraction, so an interrupted run cannot leave a partial cache.
        work = Path(tempfile.mkdtemp(dir=cache))
        extract(chm, work / "x")
        (work / "x").rename(done)
        shutil.rmtree(work)
    return done
