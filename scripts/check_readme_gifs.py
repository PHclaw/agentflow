#!/usr/bin/env python3
"""CI guard for inline demo GIFs in README files.

Scans README.md / README.en.md for `assets/gifs/*.gif` references, de-duplicates
them, and fails when a single GIF or the total inline payload exceeds budget.

The script uses only the Python standard library so CI needs no extra deps.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

DEFAULT_READMES = ("README.md", "README.en.md")
GIF_RE = re.compile(r"assets/gifs/[^\s\"')]+\.gif")
KIB = 1024
MIB = 1024 * 1024


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        default=str(Path(__file__).resolve().parents[1]),
        help="Repository root (default: parent of scripts/)",
    )
    parser.add_argument(
        "--readme",
        action="append",
        dest="readmes",
        default=None,
        help="README file to scan; can be repeated (default: README.md and README.en.md)",
    )
    parser.add_argument("--max-file-kib", type=float, default=800.0)
    parser.add_argument("--max-total-mib", type=float, default=3.0)
    return parser.parse_args()


def collect_refs(root: Path, readmes: list[str]) -> list[str]:
    refs: set[str] = set()
    for name in readmes:
        path = root / name
        if not path.exists():
            print(f"::warning::README not found, skipped: {name}")
            continue
        refs.update(GIF_RE.findall(path.read_text(encoding="utf-8")))
    return sorted(refs)


def main() -> int:
    args = parse_args()
    root = Path(args.root).resolve()
    readmes = args.readmes or list(DEFAULT_READMES)
    refs = collect_refs(root, readmes)

    if not refs:
        print("::error::No inline GIF references found — parser or README content changed", file=sys.stderr)
        return 1

    failures: list[str] = []
    rows: list[tuple[str, int]] = []
    total = 0

    for ref in refs:
        path = root / ref
        if not path.exists():
            failures.append(f"missing file: {ref}")
            continue
        size = path.stat().st_size
        total += size
        rows.append((ref, size))
        print(f"{ref}: {size / KIB:.0f} KiB")
        if size > args.max_file_kib * KIB:
            failures.append(
                f"single GIF over budget: {ref} "
                f"({size / KIB:.0f} KiB > {args.max_file_kib:.0f} KiB)"
            )

    print(f"Total: {total / MIB:.2f} MiB / {args.max_total_mib:.2f} MiB")
    if total > args.max_total_mib * MIB:
        failures.append(
            f"total inline GIFs over budget: {total / MIB:.2f} MiB > {args.max_total_mib:.2f} MiB"
        )

    if failures:
        for failure in failures:
            print(f"::error::{failure}", file=sys.stderr)
        return 1

    print(f"OK: {len(rows)} inline GIFs within budget")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
