#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check an ossi full OTA against a trusted certificate and signed target-files."""
from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile

PARTITIONS = {'system', 'system_ext', 'product', 'vendor', 'odm'}


def require(ok, msg):
    if not ok:
        raise SystemExit('ossi: ' + msg)


def digest(archive, name):
    with archive.open(name) as stream:
        h = sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
        return h.hexdigest()


def check_script(script):
    guard = 'assert(getprop("ro.boot.prjname") == "21061" || abort('
    require(guard in script and script.index(guard) < script.index('update_dynamic_partitions('),
            'missing PEYM00 project check before updates')
    partitions = re.findall(r'block_image_update\(map_partition\("([^"]+)"\)', script)
    require(set(partitions) == PARTITIONS and len(partitions) == len(PARTITIONS),
            'unexpected logical partition set')
    require(re.findall(r'"/dev/block/([^"]+)"', script) == ['by-name/boot']
            and 'package_extract_file("boot.img", "/dev/block/by-name/boot");' in script,
            'unexpected physical partition update')
    require(not re.search(r'\b(format|wipe_block_device|run_program|write_raw_image)\s*\(', script),
            'unexpected destructive or external installer action')


def verify(ota, target, cert):
    for z in (ota, target):
        require(len(z.namelist()) == len(set(z.namelist())), 'duplicate zip entries')
    meta = dict(row.split('=', 1) for row in ota.read('META-INF/com/android/metadata').decode().splitlines())
    require(meta['ota-type'] == 'BLOCK' and 'pre-build' not in meta and 'ota-wipe' not in meta,
            'expected a full, non-wipe block OTA')
    require('ossi' in meta['pre-device'].split(',') and meta['post-build'].endswith('/release-keys'),
            'expected ossi release keys')
    props = target.read('SYSTEM/build.prop').decode().splitlines()
    require('ro.build.tags=release-keys' in props and
            'ro.build.version.incremental=' + meta['post-build-incremental'] in props,
            'different signed build')
    require(cert == ota.read('META-INF/com/android/otacert'), 'unexpected OTA certificate')
    for root in ('SYSTEM', 'RECOVERY/RAMDISK/system'):
        with ZipFile(BytesIO(target.read(root + '/etc/security/otacerts.zip'))) as trusted:
            require(any(trusted.read(n) == cert for n in trusted.namelist()), root + ' does not trust OTA')
    check_script(ota.read('META-INF/com/google/android/updater-script').decode())
    for part in PARTITIONS:
        for suffix in ('transfer.list', 'new.dat.br'):
            require(ota.getinfo(part + '.' + suffix).file_size > 0, 'empty payload for ' + part)
    for image in ('boot.img', 'recovery.img', 'unsparse_super_empty.img'):
        value = digest(ota, image)
        require(value == digest(target, 'IMAGES/' + image), 'different ' + image)
        if image == 'recovery.img':
            for name in ('OTA/recovery-two-step.img', 'VENDOR/etc/recovery.img'):
                require(value == digest(target, name), 'stale ' + name)
        print(value, image)
    print('Verified OTA metadata, install targets, cloned images and certificate trust')


if __name__ == '__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('target', type=Path)
    p.add_argument('ota', type=Path)
    p.add_argument('--certificate', type=Path, required=True, help='Known releasekey.x509.pem')
    p.add_argument('--checker', default='check_ota_package_signature', help='Android host tool path')
    opts = p.parse_args()
    subprocess.run([opts.checker, opts.certificate, opts.ota], check=True)
    with ZipFile(opts.ota) as package, ZipFile(opts.target) as archive:
        verify(package, archive, opts.certificate.read_bytes())
