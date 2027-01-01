#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the actual PEYM00 target-files, before or after release signing."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

device = Path(__file__).resolve().parent.parent / 'android_device_oplus_ossi'
sys.path.insert(0, str(device))
import blob_policy

# Paths and runtime ABI, independent of the compiler and release signing.
HALS = {
    'VENDOR/lib64/hw/hwcomposer.mt6893.so': ('libhwc2on1adapter.so', {'HMI'}),
    'VENDOR/lib/hw/audio.primary.ossi.so': ('libtinyalsa.so', {'HMI'}),
    'VENDOR/lib64/egl/ossi-sensors.so': ('android.hardware.sensors@2.0.so', {'sensorsHalGetSubHal'}),
    'VENDOR/bin/hw/android.hardware.thermal@2.0-service.mtk': ('libnl.so', set()),
    'ODM/bin/hw/vendor.oplus.hardware.vibrator-service': ('libtfavib.so', set()),
}
SHIM = 'VENDOR/lib64/egl/libgpud_shim.so'
ROUTE = 'ODM/etc/tfavib_platform.config'


def verify_hal(z, gpu):
    entries = Counter(z.namelist())
    expected = HALS.copy()
    if gpu == 'mali':
        expected[SHIM] = ('libnativewindow.so', {
            'GpuAuxBlitAHardwareBuffer', 'ged_fr_swd_frame_destroy', 'ged_fr_swd_mark_frame'})
    else:
        check(SHIM not in entries, 'unexpected Mali shim')
    with TemporaryDirectory() as tmp:
        elf = Path(tmp) / 'board.elf'
        for name, (needed, exports) in expected.items():
            check(entries[name] == 1, f'missing or duplicate {name}')
            data = z.read(name)
            bits, machine = (1, 40) if '/lib/' in name else (2, 183)
            check(data[:6] == b'\x7fELF' + bytes([bits, 1]) and
                  int.from_bytes(data[18:20], 'little') == machine, f'wrong architecture for {name}')
            elf.write_bytes(data)
            output = subprocess.check_output(['readelf', '-W', '-d', '--dyn-syms', elf], text=True)
            check(needed in re.findall(r'[(]NEEDED[)].*?\[([^]]+)\]', output),
                  f'{name} needs {needed}')
            symbols = {row[7].split('@')[0] for row in map(str.split, output.splitlines())
                       if len(row) >= 8 and row[4] in ('GLOBAL', 'WEAK')
                       and row[5] == 'DEFAULT' and row[6] != 'UND'}
            check(exports <= symbols, f'{name} missing exports {exports - symbols}')
    check(entries[ROUTE] == 1 and sha256(z.read(ROUTE)).hexdigest() ==
          '14626203abab31f4db1e6960a021b65943785a427f90ef8c4e8850e2b812391b', ROUTE)
    print(f'{len(expected)} board ELF files and TFA route verified')


def check(ok, message):
    if not ok:
        raise SystemExit(f'ossi: {message}')


def verify(z, variant, gpu):
    def text(name):
        return z.read(name).decode()

    denied = sorted(n for n in z.namelist() if blob_policy.excluded(n))
    check(not denied, f"excluded vendor files in target-files: {denied}")
    for directory, elf_class in (("lib", 1), ("lib64", 2)):
        for partition in ("ODM", "SYSTEM"):
            name = f"{partition}/{directory}/libtinyxml2.so"
            with z.open(name) as library:
                check(library.read(5) == b"\x7fELF" + bytes([elf_class]), f"wrong ELF class for {name}")
        check(z.read(f"ODM/{directory}/libtinyxml2.so") != z.read(f"SYSTEM/{directory}/libtinyxml2.so"),
              f"unexpected platform TinyXML2 in ODM/{directory}")
    cmd = text('BOOT/cmdline')
    check('BOOT/RAMDISK/android-init' not in z.namelist() and
          not re.search(r'androidboot\.(init_rc|ossi_storage)|ossi_guard=', cmd),
          'unexpected development init or partition guard')
    check('ro.build.type=' + variant in text('SYSTEM/build.prop').splitlines(), 'wrong variant')
    check('ro.adb.secure=1' in text('SYSTEM_EXT/etc/build.prop').splitlines(), 'ADB auth')
    check(text('BOOT/RAMDISK/lib/modules/modules.load').split() == ['ufs-mediatek.ko'],
          'first stage must load UFS')
    recovery = 'RECOVERY/RAMDISK/'
    early = text('VENDOR/lib/modules/modules.load').split()
    check({'mt6315-regulator.ko', 'mt6359-regulator.ko', 'spmi-mtk-pmif.ko',
           'lvts_thermal.ko'} <= set(early) and 'ossi-hvfs-policy.ko' not in early,
          'CPU voltage and temperature providers must load before CPUFreq')
    load = text(recovery + 'lib/modules/modules.load.recovery').split()
    check(load[:1] == ['ufs-mediatek.ko'] and
          {'clk-mt6893-video.ko', 'mt6893-video-pd.ko', 'mtk-smi.ko', 'mtk_iommu.ko',
           'mediatek-drm.ko', 'panel-samsung-ams643ye04.ko', 'mtu3.ko',
           'mtk-pmic-keys.ko', 'edt-ft5x06.ko', 'ossi-oplus-chg.ko',
           'mt6360-adc.ko', 'mt6359p_battery.ko', 'mtk_battery_manager.ko'} <= set(load), 'recovery hardware modules')
    check(len(load) == len(set(load)), 'duplicate recovery modules')
    for before, after in [('clk-mt6893-video.ko', 'mtk-smi.ko'),
                          ('mt6893-video-pd.ko', 'mtk-smi.ko'),
                          ('mtk-smi.ko', 'mtk_iommu.ko'),
                          ('mtk_iommu.ko', 'mediatek-drm.ko')]:
        check(load.index(before) < load.index(after), before + ' must precede ' + after)
    adc = 'ossi-recovery-auxadc.ko'
    check(adc in load and 'ossi-md.ko' not in load and
          load.index(adc) < load.index('mt6359p_battery.ko') < load.index('ossi-oplus-chg.ko'),
          'recovery needs AUXADC before gauge and charger, without the modem')
    for name in load:
        if name == adc:
            check(z.read(recovery + 'lib/modules/' + name).endswith(b'~Module signature appended~\n'),
                  'missing signed recovery AUXADC')
            continue
        origin = 'BOOT/RAMDISK/' if name == 'ufs-mediatek.ko' else 'VENDOR/'
        check(z.read(recovery + 'lib/modules/' + name) == z.read(origin + 'lib/modules/' + name),
              'inconsistent recovery module ' + name)
    check('ro.minui.pixel_format=RGBX_8888' in text(recovery + 'prop.default').splitlines(),
          'recovery primary plane format')
    rc = 'init.recovery.mt6893.rc'
    check(z.read(recovery + rc) == (device/'rootdir/etc'/rc).read_bytes(), rc)
    check(z.read('IMAGES/recovery.img') == z.read('VENDOR/etc/recovery.img'),
          'vendor contains a stale recovery image')
    exclude = {'gpu-sched.ko', 'panfrost.ko'} if gpu == 'mali' else {'mali_kbase.ko'}
    exclude.add(adc)
    expected = {line.split()[0] for line in (device/'ack/modules.list').read_text().splitlines()} - exclude
    modules = {Path(p).name for p in z.namelist() if p.endswith('.ko') and
               p.startswith(('BOOT/RAMDISK/lib/modules/', 'VENDOR/lib/modules/'))}
    check(expected == modules, f'module mismatch {expected ^ modules}')
    print(f'{variant}, {gpu}, standard init, {len(modules)} kernel modules')

    verify_hal(z, gpu)
    # PRODUCT_COPY_FILES may silently prefer an earlier proprietary entry.
    copies = re.findall(r'\$\(ossi_board\)/([^: ]+):\$\(TARGET_COPY_OUT_(VENDOR|ODM)\)(/\S+)',
                        (device/'ack/hal.mk').read_text())
    checked = 0
    for src, part, rel in copies:
        if src.endswith(('.rc', 'task_profiles.json')):
            check(z.read(part + rel) == (device/'ack'/src).read_bytes(), part + rel)
            checked += 1
    check(checked >= 11, 'incomplete board init/profile list')
    print(f'{checked} board policies')
    check('task_profiles SFMainPolicy' in text(
        'VENDOR/etc/init/android.hardware.graphics.composer@2.3-service.rc'), 'HWC task profile')
    rc = text('VENDOR/etc/init/hw/init.mt6893.rc')
    check(rc == (device/'rootdir/etc/init.mt6893.rc').read_text(), 'board init does not match checkout')
    check(re.search(r'(?m)^on init\n(?:[ \t]+[^\n]*\n)*?[ \t]+exec .* ossi-hvfs-policy$', rc),
          'missing CPUFreq init trigger')
    for flag in ['start vpud', 'start camerahalserver', 'write /dev/cpuset/display/cpus 6-7']:
        check(flag in rc, flag)
    props = set(text('VENDOR/build.prop').splitlines())
    for line in (device/'vendor.prop').read_text().splitlines():
        if line.startswith(('debug.sf.', 'ro.surface_flinger.max_acquired_buffers=',
                            'debug.renderengine.blur_algorithm=')):
            check(line in props, line)
    check('ro.hardware.vulkan=' + gpu in props, 'Vulkan driver')
    if gpu == 'mali':
        check('debug.hwui.renderer=skiavk' in props and
              'debug.renderengine.graphite_desktop_optin=true' in props and
              not any(p.startswith('debug.renderengine.backend=') for p in props), 'Graphite selection')
    check('debug.c2.use_dmabufheaps=1' in text('SYSTEM/build.prop').splitlines(), 'Codec2 allocator')
    for image in ['boot', 'vendor', 'odm', 'product', 'system', 'system_ext', 'vbmeta']:
        check(z.getinfo('IMAGES/' + image + '.img').file_size, image)
    print('HWC, SurfaceFlinger, Codec2, partition images verified')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('target', type=Path)
    parser.add_argument('--variant', choices=['user', 'userdebug'], default='userdebug')
    parser.add_argument('--gpu', choices=['mali', 'panfrost'], default='mali')
    args = parser.parse_args()
    with ZipFile(args.target) as z:
        verify(z, args.variant, args.gpu)
