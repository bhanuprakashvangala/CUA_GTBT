"""Export a source tree without Git history or machine-specific ZIP metadata."""

from argparse import ArgumentParser
from pathlib import Path
from subprocess import check_output
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[2]


def export(destination):
    """Read blobs directly from the committed tree, excluding untracked files."""
    entries = check_output(["git", "ls-tree", "-rz", "--full-tree", "HEAD"], cwd=ROOT)
    files = {}
    for item in entries.split(b"\0"):
        if not item:
            continue
        header, name = item.split(b"\t", 1)
        mode, kind, obj = header.split()
        if kind != b"blob" or mode not in (b"100644", b"100755"):
            raise ValueError("Bundle expects ordinary files only")
        files[name.decode()] = obj.decode()
    if not {
        "src/ledgergate/__init__.py",
        "benchmark/logs/events.jsonl",
        "README.md",
    } <= set(files):
        raise ValueError("The committed tree does not contain the full release")
    with ZipFile(destination, "x") as archive:
        for name, obj in sorted(files.items()):
            data = check_output(["git", "cat-file", "blob", obj], cwd=ROOT)
            info = ZipInfo("LedgerGate/" + name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=ZIP_DEFLATED)
    with ZipFile(destination) as archive:
        if archive.testzip() or archive.comment or len(archive.filelist) != len(files):
            raise ValueError("Archive verification failed")
    print(f"Verified {len(files)} files")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    export(parser.parse_args().output)
