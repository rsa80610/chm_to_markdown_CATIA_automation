"""Extract a CHM and check that it is a release this converter supports."""
import hashlib
import re
import shutil
import subprocess
import warnings
from pathlib import Path

GOLDEN_RELEASE = "V5-6R2025"
GOLDEN_SHA256 = "92a62eff5dc8336ce629a4e62762fa779daa18ac3118ac9b111cb05403249d6b"
HH_TIMEOUT_SECONDS = 300


class ExtractError(Exception):
    """The CHM could not be extracted."""


class UnsupportedRelease(Exception):
    """The CHM uses a page layout this converter cannot read."""


def extract(chm: Path, dest: Path) -> None:
    """Extract every file of `chm` into `dest`, which must be empty or not exist yet."""
    chm, dest = Path(chm).resolve(), Path(dest).resolve()
    if not chm.is_file():
        raise ExtractError(f"CHM not found: {chm}")
    with chm.open("rb") as f:
        if f.read(4) != b"ITSF":
            raise ExtractError(f"{chm} is not a CHM file")
    if dest.exists() and any(dest.iterdir()):
        raise ExtractError(f"Destination is not empty: {dest}")
    dest.mkdir(parents=True, exist_ok=True)
    # hh.exe silently extracts nothing if a path contains a space, so give it only plain relative names.
    local_copy = dest / "_input.chm"
    shutil.copyfile(chm, local_copy)
    try:
        subprocess.run(
            ["hh.exe", "-decompile", ".", local_copy.name], cwd=dest, timeout=HH_TIMEOUT_SECONDS
        )
    except FileNotFoundError:
        raise ExtractError("hh.exe not found: extraction needs Windows") from None
    except subprocess.TimeoutExpired:
        raise ExtractError(f"hh.exe did not finish within {HH_TIMEOUT_SECONDS} s") from None
    finally:
        local_copy.unlink()
    # hh.exe reports failures only by writing nothing, so check the result, not the exit code.
    if not (dest / "generated/interfaces").is_dir():
        raise ExtractError(f"hh.exe extracted no CATIA Automation reference from {chm}")


def check_release(chm: Path, extracted: Path) -> str:
    """Return the release. Accept the golden file, warn on others with its layout, refuse older layouts."""
    with Path(chm).open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() == GOLDEN_SHA256:
            return GOLDEN_RELEASE
    page = next(Path(extracted).glob("generated/interfaces/*/interface_*.htm"), None)
    if page is None or b"id='maindesc'" not in page.read_bytes():
        raise UnsupportedRelease(
            f"{chm} has an unsupported page layout. This converter is built for {GOLDEN_RELEASE}; "
            "older releases such as V5R19 and V5-6R2017 do not work."
        )
    warnings.warn(
        f"{chm} is an untested release: this converter is only verified on {GOLDEN_RELEASE}.",
        stacklevel=2,
    )
    # The pages do not state their release reliably, so take it from the file name.
    named = re.search(r"V5(?:-6)?R\d+", Path(chm).stem)
    return named[0] if named else "unknown"
