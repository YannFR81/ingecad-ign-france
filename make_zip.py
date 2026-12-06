# SPDX-License-Identifier: GPL-3.0-or-later
"""Build dist/ign_france-<version>.zip: exactly one top folder, ign_france/,
source only (no __pycache__, no .pyc), with the licence inside, as the
IngeCAD extension catalog requires. Fixed timestamps and modes, so the same
source always gives the same zip and the same SHA-256, which it prints.

    python make_zip.py
"""
from __future__ import annotations

import hashlib
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PLUGIN = ROOT / "ign_france"
STAMP = (2026, 1, 1, 0, 0, 0)


def version() -> str:
    match = re.search(r'^\s*version="([^"]+)",$', (PLUGIN / "__init__.py").read_text(encoding="utf-8"),
                      re.MULTILINE)
    if not match:
        raise SystemExit("cannot read the version from ign_france/__init__.py")
    return match.group(1)


def add(zf: zipfile.ZipFile, name: str, data: bytes) -> None:
    info = zipfile.ZipInfo(name, date_time=STAMP)
    info.external_attr = 0o644 << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    zf.writestr(info, data)


def main() -> None:
    out = ROOT / "dist" / f"ign_france-{version()}.zip"
    out.parent.mkdir(exist_ok=True)
    files = sorted(p for p in PLUGIN.rglob("*")
                   if p.is_file() and "__pycache__" not in p.parts and p.suffix not in (".pyc", ".pyo"))
    with zipfile.ZipFile(out, "w") as zf:
        for path in files:
            add(zf, path.relative_to(ROOT).as_posix(), path.read_bytes())
        add(zf, "ign_france/LICENSE", (ROOT / "LICENSE").read_bytes())
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    print(f"{out.relative_to(ROOT)}: {len(files) + 1} files")
    print(f"sha256 = \"{digest}\"")


if __name__ == "__main__":
    main()
