#!/usr/bin/env python3
"""Builds the upload folder of a wrapper docs page, e.g. Android-Flutter-Wrapper-2.html.

Each wrapper page is one self-contained HTML file, served as
identity/<folder>/<folder>.html. This copies the page into <output>/, adds
"Version <version> · Updated <date>" under its subtitle (<p class="page-subtitle">), and writes
docs-manifest.json with the page as its entry. The committed page is not changed. Run through
scripts/docs-package.sh, which works out the version and the date.

    python3 -I scripts/docs_manifest/package_wrapper_docs.py Android-Flutter-Wrapper-2.html \\
        build/docs/Android-Flutter-Wrapper-2 --folder Android-Flutter-Wrapper-2 \\
        --platform flutter --sdk-version 11.1.19 --updated 2026-11-25
"""

from __future__ import annotations

import argparse
import datetime as _dt
import html
import re
import shutil
import sys
from pathlib import Path

# make_docs_manifest.py sits next to this file; python3 -I leaves this folder off the import path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_docs_manifest as manifest  # noqa: E402

SUBTITLE = re.compile(r'<p class="page-subtitle">.*?</p>', re.DOTALL)
VERSION_STYLE = "margin: -16px 0 28px; font-size: 13px; color: #6b7280;"


def add_version_line(page: str, line: str) -> str:
    matches = SUBTITLE.findall(page)
    if len(matches) != 1:
        raise ValueError('The page must have exactly one <p class="page-subtitle">')
    tag = f'<p class="page-version" style="{VERSION_STYLE}">{html.escape(line)}</p>'
    return SUBTITLE.sub(lambda m: f"{m.group(0)}\n            {tag}", page, count=1)


def package(page: Path, output: Path, *, folder: str, platform: str, sdk_version: str,
            updated: str, commit: str | None) -> dict:
    if not page.is_file():
        raise ValueError(f"No such page: {page}")
    if page.name != f"{folder}.html":
        raise ValueError(f"The page is served as {folder}/{folder}.html, so it must be named {folder}.html")
    _dt.date.fromisoformat(updated)  # YYYY-MM-DD

    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    text = page.read_text(encoding="utf-8")
    (output / page.name).write_text(add_version_line(text, f"Version {sdk_version} · Updated {updated}"),
                                    encoding="utf-8")

    result = manifest.build_manifest(
        output, folder=folder, platform=platform, sdk_version=sdk_version,
        generator=None, generator_version=None, commit=commit,
        generated_at=_dt.datetime.now(_dt.timezone.utc), entry=page.name)
    manifest.write_manifest(output, result)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("page", type=Path, help="The committed page, e.g. Android-Flutter-Wrapper-2.html")
    parser.add_argument("output", type=Path, help="Upload folder, e.g. build/docs/Android-Flutter-Wrapper-2")
    parser.add_argument("--folder", required=True, help="Folder name on the server")
    parser.add_argument("--platform", required=True, help="flutter or react-native")
    parser.add_argument("--sdk-version", required=True, help="Wrapper version")
    parser.add_argument("--updated", required=True, help="Date the page last changed (YYYY-MM-DD)")
    parser.add_argument("--commit", help="Source commit (default: HEAD of the current repository)")
    args = parser.parse_args(argv)

    try:
        result = package(args.page, args.output, folder=args.folder, platform=args.platform,
                         sdk_version=args.sdk_version, updated=args.updated,
                         commit=args.commit or manifest.git_commit(Path.cwd()))
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"{args.output / manifest.MANIFEST_NAME}: {result['fileCount']} files, "
          f"contentHash {result['contentHash']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
