#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Fast local checks. No device, signing keys, private inputs or network required."""
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import runpy
import sys
import unittest
from unittest.mock import patch

import check_ota
import checkout
import prepare

sys.path.insert(0, str(prepare.device))


class BoardTests(unittest.TestCase):
    """Check the split source layout before fetching Android or any proprietary files."""

    def test_source_modules(self):
        root = prepare.hw / 'device'
        product = (prepare.device / 'ack/hal.mk').read_text()
        vendor = (prepare.here / 'vendor-metadata/Android.bp').read_text()
        target = runpy.run_path(str(prepare.here / 'verify-target.py'))
        generated = runpy.run_path(str(prepare.hw / 'scripts/ossi-ack/prepare-board.py'))['FILES']
        self.assertIn('name: "libtfavib"', vendor)
        paths = set(target['HALS']) | {target['SHIM']}
        for path in paths:
            name = Path(path).name.removesuffix('.so')
            base = root / ('vibrator' if path.startswith('ODM/') else 'board')
            bp = (base / 'Android.bp').read_text()
            module_type = 'cc_library_shared' if path.endswith('.so') else 'cc_binary'
            module = re.findall(r'(?ms)^' + module_type + r' \{\s*name: "' +
                                re.escape(name) + r'",(.*?)^\}', bp)
            self.assertEqual(len(module), 1, name)
            self.assertNotIn(f'name: "{name}"', vendor + (prepare.device / 'Android.bp').read_text())
            self.assertIn(name, product.split())
            abi = '32' if '/lib/' in path else '64'
            self.assertIn(f'compile_multilib: "{abi}"', module[0])
            self.assertIn(f'relative_install_path: "{Path(path).parent.name}"', module[0])
            sources = re.search(r'srcs: \[([^]]+)\]', module[0])[1]
            for src in re.findall(r'"([^"]+)"', sources):
                if src.startswith('derived/'):
                    self.assertIn(src[8:], generated)
                else:
                    self.assertTrue((base / src).is_file(), src)
        self.assertIn('ossi_tfa_route', product.split())
        self.assertIn('vendor/lib64/egl/ossi-sensors.so',
                      (prepare.device / 'ack/hal.conf').read_text().splitlines())
        self.assertIn('/odm/bin/hw/vendor.oplus.hardware.vibrator-service',
                      (prepare.device / 'ack/vendor/vibrator-default.rc').read_text().split())
        self.assertIn(Path(target['ROUTE']).name, generated)
        self.assertIn('ifeq ($(OSSI_GPU),mali)\nPRODUCT_PACKAGES += libgpud_shim\n', product)

    def test_conversion_pins(self):
        import ossi_inputs as inputs
        board = runpy.run_path(str(prepare.here.parent / 'android_kernel_oplus_ossi/board/assemble.py'))
        rows = inputs.inputs()
        self.assertEqual(inputs.DTB_HASH, board['TABLE_SHA'])
        self.assertEqual(rows['device/oplus/ossi/ack/board/mt6893-ossi.dts'][2], board['DTS_SHA'])
        self.assertEqual(rows['device/oplus/ossi/ims/oplus-ims-aidl.jar'][2], inputs.ims_aidl.TARGET)


class CheckoutTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)

    def test_lock(self):
        pins = checkout.read_lock(prepare.here / "sources.lock")
        self.assertEqual(set(pins), checkout.NAMES)
        lock = self.base / "bad.lock"
        lock.write_text("f" * 40 + "  ../bad\n")
        with self.assertRaises(SystemExit):
            checkout.read_lock(lock)
        good = (prepare.here / "sources.lock").read_text()
        for invalid in ("", good + good, good.replace(good[:40], "main")):
            lock.write_text(invalid)
            with self.assertRaises(SystemExit):
                checkout.read_lock(lock)

    def test_local_mirror(self):
        name = "android_device_oplus_ossi"
        src = self.base / (name + ".git")
        dst = self.base / "out"
        src.mkdir()
        dst.mkdir()
        checkout.git(src, "init", "-q", "-b", "lineage-24.0")
        checkout.git(src, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                     "-c", "commit.gpgsign=false", "commit", "-qm", "test", "--allow-empty")
        pin = checkout.git(src, "rev-parse", "HEAD")
        checkout.checkout(dst, {name: pin}, str(self.base))
        checkout.checkout(dst, {name: pin}, None, True)
        with self.assertRaises(SystemExit):
            checkout.checkout(dst, {name: "0"*40}, None, True)
        local = dst / name / "work"
        local.write_text("keep")
        with self.assertRaises(SystemExit):
            checkout.checkout(dst, {name: pin}, None, True)
        self.assertEqual(local.read_text(), "keep")

    def test_unlisted_platform_source(self):
        repo = self.base / "project"
        repo.mkdir()
        checkout.git(repo, "init", "-q")
        checkout.git(repo, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                     "-c", "commit.gpgsign=false", "commit", "-qm", "fixture", "--allow-empty")
        pin = checkout.git(repo, "rev-parse", "HEAD")
        self.assertTrue(prepare.project_drift(repo, "1"*40, set()))
        (repo / "new").mkdir()
        (repo / "new/dither.cpp").write_text("local changes")
        self.assertEqual(prepare.project_drift(repo, pin, set()), ["unlisted: new/dither.cpp"])
        self.assertEqual(prepare.project_drift(repo, pin, {"new/dither.cpp"}), [])

    def test_installer(self):
        work = self.base / 'work'
        top = work / 'los/lineage-24'
        kernel = work / 'kernel_ossi_mainline/ossi-7.3/common'
        kernel.mkdir(parents=True)
        (kernel / 'Makefile').touch()
        dev, hw = self.base / 'device', self.base / 'hardware'
        for dest in (dev, hw / 'device', hw / 'scripts/ossi-ack'):
            dest.mkdir(parents=True)
        (dev / 'first').touch()
        (hw / 'device/second').touch()
        with patch.object(prepare, 'device', dev), patch.object(prepare, 'hw', hw):
            prepare.install(work)
            self.assertTrue((top / 'kernel/ossi').samefile(kernel))
            self.assertTrue((top / 'device/oplus/ossi/first').exists())
            self.assertTrue((top / 'device/oplus/ossi/second').exists())
            with self.assertRaises(SystemExit):
                prepare.install(work)


class ManifestTests(unittest.TestCase):
    def test_platform_manifest(self):
        all_jobs = list(prepare.series())
        patches = {entry[2] for entry in all_jobs}
        self.assertEqual(patches, set((prepare.here / 'patches').glob('*.patch')))
        self.assertEqual(len(all_jobs), len(patches))

    def test_new_platform_file(self):
        blob = "7" * 40
        header = (f"diff --git a/new.cpp b/new.cpp\nnew file mode 100644\n"
                  f"index {prepare.EMPTY}..{blob}\n").encode()
        files = prepare.patch_files(header, "fixture")
        self.assertEqual(files, [("new.cpp", prepare.EMPTY, blob)])
        for bad in (header + header, header.replace(b"100644", b"100755"),
                    header.replace(prepare.EMPTY.encode(), b"1"*40),
                    header.replace(blob.encode(), prepare.EMPTY.encode())):
            with self.assertRaises(SystemExit):
                prepare.patch_files(bad, "negative fixture")
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            prepare.check_files(root, files, False)
            new = root / "new.cpp"
            new.write_text("local changes")
            with self.assertRaises(SystemExit):
                prepare.check_files(root, files, False)
            self.assertEqual(new.read_text(), "local changes")
            new.unlink()
            new.symlink_to(root / "missing")
            with self.assertRaises(SystemExit):
                prepare.check_files(root, files, False)

    def test_unsafe_path(self):
        for value in ('', '.', '/file', '../bad', 'a/../b', 'a//b'):
            with self.assertRaises(SystemExit):
                prepare.relative(value)

    def test_installer_targets(self):
        guard = 'assert(getprop("ro.boot.prjname") == "21061" || abort("wrong device"));\n'
        blocks = ''.join(f'block_image_update(map_partition("{p}"), ...);\n'
                         for p in sorted(check_ota.PARTITIONS))
        script = guard + 'update_dynamic_partitions(...);\n' + blocks
        script += 'package_extract_file("boot.img", "/dev/block/by-name/boot");\n'
        check_ota.check_script(script)
        for invalid in (script.replace('21061', '00000'), script.replace('system_ext', 'misc'),
                        script.replace('boot.img', 'recovery.img'), script + 'format(...);',
                        script + 'run_program(...);', script + '"/dev/block/by-name/modem"'):
            with self.assertRaises(SystemExit):
                check_ota.check_script(invalid)


if __name__ == '__main__':
    unittest.main()
