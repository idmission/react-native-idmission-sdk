#!/usr/bin/env python3
"""Writes docs-manifest.json into an SDK documentation folder before it is uploaded.

The docs site (idmission-docs) reads identity/<folder>/docs-manifest.json from the
documentation bucket. When contentHash is the same as the last import, the folder is
skipped. Otherwise every file is checked against its sha256, so a folder that is
still being uploaded by hand is not imported half-way.

Works for any docs folder (Android-SDK-2, iOS-SDK-2, Android-SDK-1, React and Flutter
wrappers, ...). Standard library only.

    python3 scripts/docs_manifest/make_docs_manifest.py path/to/html \\
        --folder Android-SDK-2 --platform android --sdk-version 11.1.23.2.04 \\
        --generator dokka --generator-version 2.0.0
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

MANIFEST_NAME = "docs-manifest.json"
SCHEMA_VERSION = 1

# Files that are never part of the documentation: OS clutter and the manifest itself.
IGNORED_NAMES = {MANIFEST_NAME, ".DS_Store", "Thumbs.db", "desktop.ini"}


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def list_files(root: Path) -> list[dict]:
    """Every documentation file under root, sorted by its forward-slash relative path."""
    files = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for name in filenames:
            if name in IGNORED_NAMES or name.startswith("."):
                continue
            path = Path(dirpath, name)
            if path.is_symlink():
                raise ValueError(f"Symbolic link in docs folder: {path}")
            files.append({
                "path": path.relative_to(root).as_posix(),
                "sha256": sha256_of(path),
                "bytes": path.stat().st_size,
            })
    files.sort(key=lambda f: f["path"])
    return files


def content_hash(files: list[dict]) -> str:
    """One hash for the whole folder: changes when any file is added, removed or changed."""
    digest = hashlib.sha256()
    for f in files:
        digest.update(f"{f['path']}\t{f['sha256']}\n".encode("utf-8"))
    return digest.hexdigest()


def git_commit(cwd: Path) -> str | None:
    """HEAD of the repository the docs were built from, with -dirty for local changes."""
    try:
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=cwd, check=True,
                             capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"],
                               cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    return f"{sha}-dirty" if dirty else sha


def build_manifest(root: Path, *, folder: str, platform: str, sdk_version: str,
                   generator: str | None, generator_version: str | None,
                   commit: str | None, generated_at: _dt.datetime,
                   entry: str = "index.html") -> dict:
    """entry: the page readers open first, e.g. index.html, or Android-Flutter-Wrapper-2.html."""
    files = list_files(root)
    if not files:
        raise ValueError(f"No documentation files in {root}")
    if not any(f["path"] == entry for f in files):
        raise ValueError(f"{root} has no {entry} at its top level")
    return {
        "schemaVersion": SCHEMA_VERSION,
        "folder": folder,
        "entry": entry,
        "platform": platform,
        "sdkVersion": sdk_version,
        "commit": commit,
        "generator": {"name": generator, "version": generator_version} if generator else None,
        "generatedAt": generated_at.astimezone(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "fileCount": len(files),
        "contentHash": content_hash(files),
        "files": files,
    }


def write_manifest(root: Path, manifest: dict) -> Path:
    """Writes the manifest through a temporary file, so a half-written one is never left."""
    target = root / MANIFEST_NAME
    tmp = root / f".{MANIFEST_NAME}.tmp"
    tmp.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, target)
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("docs_dir", type=Path, help="Folder that will be uploaded (contains the --entry page)")
    parser.add_argument("--folder", required=True,
                        help="Folder name on the server, e.g. Android-SDK-2, iOS-SDK-2, Android-Flutter-Wrapper-2")
    parser.add_argument("--platform", required=True, help="e.g. android, ios, react-native, flutter")
    parser.add_argument("--sdk-version", required=True, help="SDK version these docs describe")
    parser.add_argument("--generator", help="e.g. dokka, jazzy (leave out for hand-written docs)")
    parser.add_argument("--generator-version")
    parser.add_argument("--commit", help="Source commit (default: HEAD of the repository the command runs in)")
    parser.add_argument("--entry", default="index.html",
                        help="Page readers open first, at the top of the folder (default: index.html)")
    args = parser.parse_args(argv)

    root = args.docs_dir.resolve()
    if not root.is_dir():
        parser.error(f"Not a folder: {root}")

    commit = args.commit or git_commit(Path.cwd())
    try:
        manifest = build_manifest(
            root, folder=args.folder, platform=args.platform, sdk_version=args.sdk_version,
            generator=args.generator, generator_version=args.generator_version,
            commit=commit, generated_at=_dt.datetime.now(_dt.timezone.utc), entry=args.entry)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    path = write_manifest(root, manifest)
    print(f"{path}: {manifest['fileCount']} files, contentHash {manifest['contentHash']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
