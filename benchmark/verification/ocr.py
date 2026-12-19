"""Read each distinct archived Chromium screenshot once with Tesseract."""

import argparse
import json
from pathlib import Path
from hashlib import sha256
import subprocess


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--screens", type=Path, default=Path("benchmark/logs/screens"))
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    results = {}
    for path in sorted(args.screens.glob("*.png")):
        raw = path.read_bytes()
        if path.stem != sha256(raw).hexdigest():
            raise ValueError(path.name)
        run = subprocess.run(
            ["tesseract", "stdin", "stdout", "--psm", "6", "-l", "eng"],
            input=raw,
            capture_output=True,
            check=True,
            timeout=20,
        )
        results[path.stem] = "\n".join(
            s.strip() for s in run.stdout.decode().splitlines() if s.strip()
        )
    if not results:
        p.error("No PNGs found")
    with args.out.open("x", encoding="utf8") as f:
        f.write(json.dumps(results, indent=2) + "\n")
    print(len(results), "screens read")


if __name__ == "__main__":
    main()
