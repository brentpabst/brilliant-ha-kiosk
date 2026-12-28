#!/usr/bin/env python3
"""Build a review-only, deterministic fork integration ZIP; no publish or live access."""

from __future__ import annotations

import hashlib
import json
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = "custom_components/brilliant_kiosk"


def git(*args: str) -> str:
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def main() -> None:
    if git("status", "--porcelain", "--", COMPONENT, "LICENSE", "NOTICE"):
        raise SystemExit("Commit the reviewed integration source before packaging")
    revision = git("rev-parse", "HEAD")
    manifest = json.loads((ROOT / COMPONENT / "manifest.json").read_text(encoding="utf-8"))
    version = manifest["version"]
    if "+harborline." not in version or not all(
        char.isalnum() or char in ".+-" for char in version
    ):
        raise SystemExit("Expected a distinct Harborline integration version")
    paths = git("ls-files", "--", COMPONENT, "LICENSE", "NOTICE").splitlines()
    output = ROOT / "dist" / f"brilliant-kiosk-integration-{version}.zip"
    output.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in paths:
            item = ROOT / path
            if not item.is_file() or item.is_symlink():
                raise SystemExit(f"Unexpected integration file: {path}")
            info = zipfile.ZipInfo(path, date_time=(2000, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, item.read_bytes())
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    output.with_suffix(".zip.sha256").write_text(f"{digest}  {output.name}\n", encoding="utf-8")
    output.with_suffix(".release.json").write_text(
        json.dumps(
            {
                "source_revision": revision,
                "version": version,
                "name": output.name,
                "sha256": digest,
                "size": output.stat().st_size,
                "files": len(paths),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(output)


if __name__ == "__main__":
    main()
