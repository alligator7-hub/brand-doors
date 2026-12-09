#!/usr/bin/env python3
"""Copy the static site into _site/ for GitHub Pages.

The deploy workflow runs this, and the smoke check runs it too, so the
artifact contents have one definition. scripts/, .github/, and .git stay
out of the published tree. .nojekyll is always written because Pages
artifact upload drops dotfiles unless include-hidden-files is set.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEST = ROOT / "_site"

EXCLUDED_DIRS = {".git", ".github", "_site", "scripts"}
EXCLUDED_FILES = {".gitignore"}


def stage() -> Path:
    if DEST.exists():
        shutil.rmtree(DEST)
    DEST.mkdir()

    for dirpath, dirnames, filenames in os.walk(ROOT):
        current = Path(dirpath)
        relative_dir = current.relative_to(ROOT)
        dirnames[:] = [name for name in dirnames if name not in EXCLUDED_DIRS]
        if relative_dir.parts and relative_dir.parts[0] in EXCLUDED_DIRS:
            continue
        for name in filenames:
            if name in EXCLUDED_FILES:
                continue
            source = current / name
            target = DEST / source.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)

    (DEST / ".nojekyll").write_bytes(b"")
    return DEST


def main() -> int:
    staged = stage()
    count = sum(1 for path in staged.rglob("*") if path.is_file())
    print(f"staged {count} files in {staged.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
