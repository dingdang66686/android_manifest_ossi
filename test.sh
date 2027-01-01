#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# All checks run on the build host. No phone, vendor dump or release keys.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
python3 checkout.py --verify
python3 ../android_device_oplus_ossi/setup-makefiles.py --check
python3 ../android_device_oplus_ossi/extract-files.py stock --proprietary-list | cmp - ../android_device_oplus_ossi/proprietary-files.txt
python3 ../android_device_oplus_ossi/vendor_sources.py --list | cmp - ../android_device_oplus_ossi/proprietary-files-extra.txt
if [[ $# == 1 && $1 == --static ]]; then
    python3 -m unittest discover -s ../android_device_oplus_ossi/tests -p test_vendor_sources.py
    python3 tests.py BoardTests
    python3 prepare.py audit
    python3 ../android_kernel_modules_oplus_ossi/restore.py --check
    python3 - <<'PYTHON'
import ast
from pathlib import Path
import subprocess
import checkout

roots = [Path.cwd()] + [Path.cwd().parent / name for name in sorted(checkout.NAMES)]
checked = 0
for root in roots:
    files = subprocess.check_output(
        ["git", "-C", root, "ls-files", "-z", "*.py", "*.sh"]
    ).split(b"\0")
    for rel in filter(None, files):
        path = root / rel.decode()
        if path.suffix == ".py":
            ast.parse(path.read_bytes(), filename=str(path))
        else:
            subprocess.run(["bash", "-n", path], check=True)
        checked += 1
print(f"Static checks passed for {checked} Python and shell files")
PYTHON
    exit 0
elif [[ $# != 0 ]]; then
    echo "Usage: bash test.sh [--static]" >&2
    exit 2
fi
python3 tests.py
python3 -m unittest discover -s ../android_device_oplus_ossi/tests
bash ../android_kernel_oplus_ossi/tests/restore.sh
(
    cd ../android_kernel_modules_oplus_ossi
    python3 restore.py --check
    python3 tests/test_restore.py
    bash tests/host.sh
)
