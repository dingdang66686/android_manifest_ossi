#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Install ossi sources in a pinned Lineage checkout or verify platform patches."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET

here = Path(__file__).resolve().parent
device = here.parent / 'android_device_oplus_ossi'
hw = here.parent / 'android_hardware_oplus_ossi'


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def relative(name):
    require(name and not Path(name).is_absolute() and '..' not in Path(name).parts
            and Path(name).as_posix() == name and name != '.', f'Invalid path {name!r}')
    return name


EMPTY = '0' * 40


def patch_files(data, label):
    """Accept full-index edits and regular additions. Pin the resulting blob in both cases."""
    files = []
    seen = set()
    blocks = re.split(rb'(?m)^diff --git ', data)
    require(len(blocks) > 1 and not blocks[0], f'Expected a Git patch in {label}')
    for block in blocks[1:]:
        header = re.match(rb'a/([^ \n]+) b/\1\n(new file mode 100644\n)?'
                          rb'index ([a-f0-9]{40})\.\.([a-f0-9]{40})( 100[0-7]{3})?\n', block)
        require(header, f'Expected full-index edits or additions in {label}')
        name, added, before, after, mode = header.groups()
        path = relative(name.decode())
        require(path not in seen and bool(added) == (before.decode() == EMPTY)
                and bool(mode) != bool(added) and after.decode() != EMPTY,
                f'Unsupported change to {path} in {label}')
        seen.add(path)
        files.append((path, before.decode(), after.decode()))
    return files


def platform_pins():
    projects = {}
    for entry in ET.parse(here / 'default.xml').findall('project'):
        name = relative(entry.get('path', entry.get('name')))
        rev = entry.get('revision', '')
        require(name not in projects and re.fullmatch('[a-f0-9]{40}', rev), f'Invalid pin for {name}')
        projects[name] = rev
    return projects


def series():
    projects = platform_pins()
    used = set()
    for line in (here / 'patches/platform.tsv').read_text().splitlines()[1:]:
        name, rev, patch, digest = line.split('\t')
        require(projects.get(name) == rev and name not in used, f'Invalid platform base for {name}')
        used.add(name)
        path = here / 'patches' / relative(patch)
        data = path.read_bytes()
        require(hashlib.sha256(data).hexdigest() == digest, f'Bad digest for {patch}')
        yield name, rev, path, patch_files(data, patch)
    require(used, 'Empty platform series')
    print(f'{len(projects)} pinned projects, {len(used)} platform patches')


def check_files(directory, files, after):
    for name, before, new in files:
        path = directory / name
        if before == EMPTY and not after:
            require(not path.exists() and not path.is_symlink(), f'Refusing to overwrite {path}')
            continue
        require(not path.is_symlink() and path.is_file(), f'Missing file {path}')
        oid = subprocess.check_output(['git', 'hash-object', '--no-filters', str(path)], text=True).strip()
        require(oid == (new if after else before), f'Unexpected contents in {path}')


def patches(los, action):
    jobs = []
    for name, rev, path, files in series():
        source = los / name
        git = ['git', '-C', str(source)]
        require(subprocess.check_output(git + ['rev-parse', 'HEAD'], text=True).strip() == rev,
                f'Expected {name} at {rev}')
        if action == 'replay':
            # Read only the touched blobs from the recorded commit, even on a dirty tree.
            with TemporaryDirectory() as tmp:
                directory = Path(tmp)
                for file, before, _ in files:
                    if before == EMPTY:
                        require(not subprocess.check_output(git + ['ls-tree', rev, '--', file]),
                                f'New file already in base: {file}')
                        continue
                    dest = directory / file
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(subprocess.check_output(git + ['show', rev + ':' + file]))
                    if subprocess.check_output(git + ['ls-tree', rev, '--', file]).startswith(b'100755 '):
                        dest.chmod(0o755)
                check_files(directory, files, False)
                subprocess.run(['git', 'apply', str(path)], cwd=tmp, check=True,
                               env=dict(os.environ, GIT_CEILING_DIRECTORIES=str(directory.parent)))
                check_files(directory, files, True)
            continue
        check_files(source, files, action == 'verify')
        direction = ['--reverse'] if action == 'verify' else []
        subprocess.run(git + ['apply', '--check', *direction, str(path)], check=True)
        jobs.append((source, path, files))
    if action == 'patch':
        for source, path, files in jobs:
            subprocess.run(['git', '-C', str(source), 'apply', str(path)], check=True)
            check_files(source, files, True)
    print(f'Platform {action} passed')


def project_drift(source, revision, expected):
    """Check paths as well as edits. New platform sources may still be untracked."""
    git = ['git', '--no-optional-locks', '-C', str(source)]
    if not (source / '.git').exists():
        return ['missing project']
    if subprocess.check_output(git + ['rev-parse', 'HEAD'], text=True).strip() != revision:
        return ['unexpected revision']
    state = subprocess.check_output(git + ['status', '--porcelain=v1', '-z', '--no-renames',
                                           '--untracked-files=all', '--ignore-submodules=all'])
    changed = {os.fsdecode(entry[3:]) for entry in state.split(b'\0') if entry}
    return [f'unlisted: {p}' for p in sorted(changed - expected)]


def inventory(los):
    patches(los, 'verify')
    tracked = {project: {f[0] for f in files} for project, _, _, files in series()}

    def inspect(item):
        path, rev = item
        return path, project_drift(los / path, rev, tracked.get(path, set()))

    errors = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        for path, issues in pool.map(inspect, platform_pins().items()):
            errors.extend(f'{path}: {msg}' for msg in issues)
    if errors:
        raise SystemExit('\n'.join(errors[:30]) + f'\n{len(errors)} platform differences')
    print(f'Platform inventory passed with {sum(map(len, tracked.values()))} patched files')


def install(root):
    los = root / 'los/lineage-24'
    board = los / 'device/oplus/ossi'
    kernel = los / 'kernel/ossi'
    pairs = [(device, board), (hw/'device', board), (hw/'scripts/ossi-ack', root/'scripts/ossi-ack'),
             (here/'vendor-metadata', los/'vendor/oplus/ossi')]
    for dest in {d for _, d in pairs} | {kernel}:
        require(not dest.exists() and not dest.is_symlink(), f'Use a fresh destination: {dest}')
    require((root/'kernel_ossi_mainline/ossi-7.3/common/Makefile').is_file(), 'Restore ACK first')
    for src, _ in pairs:
        require(src.is_dir(), f'Missing {src}')
    for src, dest in pairs:
        shutil.copytree(src, dest, dirs_exist_ok=True, ignore=shutil.ignore_patterns('.git', '__pycache__'))
    kernel.parent.mkdir(exist_ok=True)
    kernel.symlink_to('../../../kernel_ossi_mainline/ossi-7.3/common')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['install', 'patch', 'verify', 'replay', 'audit', 'inventory'])
    parser.add_argument('workspace', type=Path, nargs='?')
    args = parser.parse_args()
    if args.action == 'audit':
        list(series())
    elif not args.workspace:
        parser.error('provide the workspace path')
    elif args.action == 'inventory':
        inventory(args.workspace.resolve() / 'los/lineage-24')
    elif args.action == 'install':
        install(args.workspace.resolve())
    else:
        patches(args.workspace.resolve()/'los/lineage-24', args.action)
