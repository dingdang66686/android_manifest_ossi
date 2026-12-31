#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Run from the Android root. Never put signing material inside a checkout."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import zipfile

def run(*args, **kw):
    return subprocess.run(args, check=True, **kw)

def keypair(key, initialize):
    cert = key.with_suffix(key.suffix + '.x509.pem')
    private = key.with_suffix(key.suffix + '.pk8')
    if initialize and not cert.exists() and not private.exists():
        # Some revisions of make_key install an EXIT trap returning 1.
        subprocess.run(['development/tools/make_key', key, '/CN=ossi '+key.name[:56]],
                       input=b'\n')
    for file in (cert, private):
        if file.stat().st_mode & 0o077:
            raise SystemExit(f'Unsafe permissions on {file}')
    public = subprocess.check_output(['openssl','x509','-in',cert,'-pubkey','-noout'])
    if public != subprocess.check_output(['openssl','pkey','-in',private,'-inform','DER','-pubout']):
        raise SystemExit('Mismatched signing pair '+str(key))

def rsa(key, initialize):
    if initialize and not key.exists():
        with key.open('xb') as stream:
            run('openssl','genpkey','-algorithm','RSA','-pkeyopt','rsa_keygen_bits:4096',
                stdout=stream, stderr=subprocess.DEVNULL)
    if key.stat().st_mode & 0o077:
        raise SystemExit('Unsafe private key permissions')
    run('openssl','pkey','-in',key,'-check','-noout',stdout=subprocess.DEVNULL)

def prepare(keys, apex_list, initialize):
    if keys.is_relative_to(Path.cwd()) or keys.is_relative_to(Path(__file__).resolve().parent.parent):
        raise SystemExit('Keep keys outside both source roots')
    if initialize:
        (keys/'apex').mkdir(parents=True, exist_ok=True)
    if keys.stat().st_mode & 0o077:
        raise SystemExit('Private directory must be owner-only')
    flags=['-o','-d',str(keys)]
    for name in ['releasekey','platform','shared','media','networkstack','bluetooth','nfc','sdk_sandbox']:
        keypair(keys/name, initialize)
        if name != 'releasekey':
            flags += ['-k',f'build/make/target/product/security/{name}={keys/name}']
    for partition, file in [('vbmeta','avb.pem'), ('recovery','recovery.pem')]:
        rsa(keys/file, initialize)
        flags += ['--avb_'+partition+'_algorithm','SHA256_RSA4096','--avb_'+partition+'_key',str(keys/file)]
    for line in apex_list.splitlines():
        if not line.startswith('name='):
            continue
        row=dict(re.findall(r'(\w+)="([^"]*)"',line))
        name=row['name']
        if row['private_key']=='PRESIGNED' and row['container_certificate']=='PRESIGNED':
            continue
        if not re.fullmatch(r'[a-zA-Z0-9._-]+\.apex',name):
            raise ValueError(name)
        base=keys/'apex'/name[:-5]
        keypair(base, initialize)
        rsa(Path(str(base)+'.pem'), initialize)
        flags += ['--extra_apks',f'{name}={base}','--extra_apex_payload_key',f'{name}={base}.pem']
    return flags

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--keys',required=True,type=Path)
    parser.add_argument('--initialize',action='store_true',help='Create missing keys only. Never use to replace lost keys.')
    parser.add_argument('input',type=Path,help='target-files zip, or apexkeys.txt for initialization only')
    parser.add_argument('output',type=Path,nargs='?')
    a=parser.parse_args()
    os.umask(0o077)
    keys=a.keys.resolve()
    if a.initialize and a.input.suffix=='.txt':
        apex=a.input.read_text()
    else:
        with zipfile.ZipFile(a.input) as z:
            apex=z.read('META/apexkeys.txt').decode()
    flags=prepare(keys,apex,a.initialize)
    if not a.initialize:
        if not a.output:
            parser.error('provide a new OTA output path')
        host=Path('out/host/linux-x86/bin').resolve()
        java = Path('prebuilts/jdk/jdk21/linux-x86').resolve()
        if not (java/'bin/java').is_file():
            raise SystemExit('Missing Android JDK 21. Run from the Android root.')
        os.environ['JAVA_HOME'] = str(java)
        os.environ['PATH'] = os.pathsep.join([str(host), str(java/'bin'),
                                           str(Path('system/extras/ext4_utils').resolve()),
                                           os.environ['PATH']])
        signed=a.output.with_suffix('.signed-target-files.zip')
        if signed.exists() or a.output.exists():
            raise SystemExit('Refusing to overwrite release outputs')
        root = Path(__file__).resolve().parent
        verify = ['python3',root/'verify-target.py']
        settings = ['--variant',os.environ.get('OSSI_VARIANT','userdebug'),
                    '--gpu',os.environ.get('OSSI_GPU','mali')]
        run(*verify,a.input,*settings)
        run(host/'sign_target_files_apks',*flags,a.input,signed)
        run(*verify,signed,*settings)
        run(host/'ota_from_target_files','-k',keys/'releasekey',signed,a.output)
        run('python3',root/'check_ota.py',signed,a.output,
            '--certificate',keys/'releasekey.x509.pem','--checker',host/'check_ota_package_signature')
