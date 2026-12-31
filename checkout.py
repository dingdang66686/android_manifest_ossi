#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Fetch or verify the four repositories matched to this manifest."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
NAMES = {"android_" + part + "_oplus_ossi" for part in
         ("device", "hardware", "kernel", "kernel_modules")}


def read_lock(path):
    repos = {}
    for row in path.read_text().splitlines():
        commit, name = row.split()
        if name not in NAMES or name in repos or not re.fullmatch("[0-9a-f]{40}", commit):
            raise SystemExit(f"Invalid entry in {path.name}")
        repos[name] = commit
    if set(repos) != NAMES:
        raise SystemExit(f"Incomplete {path.name}")
    return repos


def git(path, *args):
    return subprocess.check_output(["git", "-C", str(path), *args], text=True).strip()


def verify(path, commit):
    if path.is_symlink() or not (path / ".git").exists():
        raise SystemExit(f"Expected a separate Git checkout at {path}")
    if git(path, "rev-parse", "HEAD") != commit:
        raise SystemExit(f"{path.name} does not match {commit}. Use a new workspace.")
    if git(path, "status", "--porcelain", "--untracked-files=normal"):
        raise SystemExit(f"Uncommitted files in {path}. Use a new workspace.")
    print(commit, path.name, flush=True)


def checkout(parent, sources, base, verify_only=False):
    for name, commit in sources.items():
        dest = parent / name
        if dest.exists() or dest.is_symlink() or verify_only:
            verify(dest, commit)
            continue
        with tempfile.TemporaryDirectory(dir=parent) as tmp:
            src = Path(tmp) / name
            git(parent, "clone", "--no-checkout", "--single-branch",
                "--branch", "lineage-24.0", "--", base.rstrip("/") + "/" + name + ".git", str(src))
            git(src, "checkout", "--detach", commit)
            verify(src, commit)
            src.rename(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Check locally without fetching")
    parser.add_argument("--base", default="https://github.com/dingdang66686",
                        help="URL prefix or absolute directory of bare mirrors")
    options = parser.parse_args()
    checkout(ROOT.parent, read_lock(ROOT / "sources.lock"), options.base, options.verify)
