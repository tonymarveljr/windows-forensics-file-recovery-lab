#!/usr/bin/env python3
"""Read-only SHA-256 comparison of a preserved file and a candidate copy.

This post-lab portfolio utility does not recover files or acquire disk images.
"""
import argparse
import hashlib
import json
import os
import stat
from pathlib import Path

CHUNK_SIZE = 1024 * 1024


def _identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def fingerprint(path):
    """Return the byte count and SHA-256 digest of a regular local file."""
    path = Path(path)
    if not path.is_file():
        raise ValueError(f"Not a regular file: {path}")

    digest = hashlib.sha256()
    count = 0
    with path.open("rb") as source:
        before = os.fstat(source.fileno())
        if not stat.S_ISREG(before.st_mode):
            raise ValueError(f"Not a regular file: {path}")
        for block in iter(lambda: source.read(CHUNK_SIZE), b""):
            digest.update(block)
            count += len(block)
        after = os.fstat(source.fileno())
        if _identity(before) != _identity(after) or count != before.st_size:
            raise ValueError(f"File changed during hashing: {path}")
        # Windows may report different metadata through stat() and fstat()
        # for the same unchanged file. Reopen read-only and compare two
        # descriptor-based observations instead.
        with path.open("rb") as current:
            current_info = os.fstat(current.fileno())
            if not stat.S_ISREG(current_info.st_mode) or _identity(after) != _identity(current_info):
                raise ValueError(f"File path changed during hashing: {path}")

    return {"bytes": count, "sha256": digest.hexdigest()}


def compare(original, candidate):
    """Compare independently supplied files without changing their contents."""
    baseline = fingerprint(original)
    recovered = fingerprint(candidate)
    return {
        "original": baseline,
        "candidate": recovered,
        "match": baseline == recovered,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path, help="Preserved baseline file")
    parser.add_argument("candidate", type=Path, help="Candidate recovered copy")
    args = parser.parse_args(argv)
    try:
        report = compare(args.original, args.candidate)
    except (OSError, ValueError) as error:
        parser.exit(2, f"Comparison error: {error}\n")

    print(json.dumps(report, indent=2))
    return 0 if report["match"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
