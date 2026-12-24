"""Command line: python -m chm2md V5Automation-V5-6R2025.chm -o output"""
import argparse
import shutil
import sys
import tempfile
import warnings
from pathlib import Path

from chm2md.api_markdown import write_api
from chm2md.api_parser import ParseError, parse_reference
from chm2md.extract import ExtractError, UnsupportedRelease, check_release, extract
from chm2md.guides import write_guides
from chm2md.index import write_index


def convert(chm: Path, out: Path) -> None:
    """Convert `chm` into the folder `out`."""
    with tempfile.TemporaryDirectory() as work:
        extracted = Path(work) / "x"
        extract(chm, extracted)
        release = check_release(chm, extracted)
        types = parse_reference(extracted)
        write_api(types, out, release)
        write_guides(extracted, out, types, release)
        write_index(out, types, release, chm.name)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m chm2md", description="Convert the CATIA V5 Automation help file (CHM) to Markdown."
    )
    parser.add_argument("chm", type=Path, help="help file, e.g. V5Automation-V5-6R2025.chm")
    parser.add_argument("-o", "--output", type=Path, required=True, help="folder to create; must be empty or not exist")
    args = parser.parse_args(argv)
    warnings.formatwarning = lambda message, *_: f"Warning: {message}\n"
    try:
        if args.output.exists() and any(args.output.iterdir()):
            raise ExtractError(f"output folder is not empty: {args.output}")
        with tempfile.TemporaryDirectory() as work:
            # Copy only a complete result, so a failed run leaves nothing that looks finished.
            convert(args.chm, Path(work) / "out")
            shutil.copytree(Path(work) / "out", args.output, dirs_exist_ok=True)
    except (ExtractError, UnsupportedRelease, ParseError, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    print(f"Done. Start at {args.output / 'INDEX.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
