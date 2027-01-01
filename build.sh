#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
set -e

# Parse the entire build and verification sequence before invoking Soong.
# A source update during a long build must not change the remaining commands.
build_ossi() {
    manifest=$(cd "$(dirname "$0")" && pwd)
    work=$(realpath "${1:?pass the workspace root}")
    variant=${OSSI_VARIANT:-userdebug}
    case "$variant" in user|userdebug) ;; *) echo "Unsupported build variant $variant" >&2; exit 2;; esac
    export OSSI_GPU=${OSSI_GPU:-mali}
    case $OSSI_GPU in mali|panfrost) ;; *) echo "Unknown GPU configuration" >&2; exit 2;; esac
    python3 "$manifest/prepare.py" verify "$work"
    python3 "$manifest/../android_kernel_oplus_ossi/prepare-color.py" "$work"
    cd "$work/los/lineage-24"
    export TMPDIR=/tmp
    source build/envsetup.sh
    lunch "lineage_ossi-cp2a-$variant"
    m -j"${JOBS:-8}" target-files-package otatools sign_target_files_apks
    if [[ ${OSSI_REBUILD_HAL:-0} == 1 ]]; then
        # The board binaries use generated Binder headers and vendor link inputs.
        # Compare against the exact inputs used for the package. Fail on any drift.
        bash "$work/scripts/ossi-ack/rebuild-hals.sh"
    fi
    host_bin=${ANDROID_HOST_OUT:-${OUT_DIR:-out}/host/linux-x86}/bin
    for tool in sign_target_files_apks ota_from_target_files check_ota_package_signature; do
        if [[ ! -x "$host_bin/$tool" ]]; then
            echo "Missing Android host tool $host_bin/$tool" >&2
            return 1
        fi
    done
    python3 "$manifest/verify-target.py" \
        "$ANDROID_PRODUCT_OUT/obj/PACKAGING/target_files_intermediates/lineage_ossi-target_files.zip" \
        --variant "$variant" --gpu "${OSSI_GPU:-mali}"
}

build_ossi "$@"
