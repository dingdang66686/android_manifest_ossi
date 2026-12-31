#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# All checks run on the build host. No phone, vendor dump or release keys.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
python3 checkout.py --verify
python3 tests.py
python3 -m unittest discover -s ../android_device_oplus_ossi/tests
bash ../android_kernel_oplus_ossi/tests/restore.sh
(
    cd ../android_kernel_modules_oplus_ossi
    python3 restore.py --check
    python3 tests/test_restore.py
    bash tests/host.sh
)
