#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Assemble a fresh checkout. Network sync and private inputs are separate steps.
set -euo pipefail
manifest=$(cd "$(dirname "$0")" && pwd -P)
modules=$manifest/../android_kernel_modules_oplus_ossi
kernel=$manifest/../android_kernel_oplus_ossi
device=$manifest/../android_device_oplus_ossi
root=$(realpath "${1:?pass WORK}")
los=$root/los/lineage-24
export PYTHONDONTWRITEBYTECODE=1
if [[ ! -d "$los/.repo" || ! -f "$los/build/envsetup.sh" || "$root" == *[[:space:]]* ]]; then
    echo "Expected a synced Lineage checkout at $los without spaces in the path" >&2
    exit 1
fi
python3 "$manifest/checkout.py" --verify
python3 "$manifest/prepare.py" audit
python3 "$modules/restore.py" --check
python3 "$modules/restore.py" --headers "$root"
for path in kernel_ossi_mainline/ossi-7.3/{common,modules,midgard} scripts/ossi-ack los/lineage-24/{device/oplus/ossi,vendor/oplus/ossi,kernel/ossi}; do
    if [[ -e "$root/$path" || -L "$root/$path" ]]; then
        echo "Existing path $root/$path. Follow the manual steps in BUILD.md." >&2
        exit 1
    fi
done
python3 "$manifest/prepare.py" replay "$root"
if [[ -n ${ACK_ARCHIVE:-} ]]; then
    bash "$kernel/restore.sh" "$root" "$ACK_ARCHIVE"
elif [[ -n ${ACK_GIT:-} ]]; then
    bash "$kernel/restore.sh" "$root" --git "$ACK_GIT"
else
    bash "$kernel/restore.sh" "$root"
fi
python3 "$modules/restore.py" "$root"
python3 "$modules/restore.py" --verify "$root"
python3 "$manifest/prepare.py" patch "$root"
python3 "$manifest/prepare.py" verify "$root"
python3 "$manifest/prepare.py" install "$root"
echo "Sources installed. Run $device/extract-files.py install as described in BUILD.md."
