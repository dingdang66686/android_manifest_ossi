# Building LineageOS 24.0 for ossi

The target is OPPO K9 Pro PEYM00, project 21061. The default build uses the
proprietary Mali stack, standard Android init and a separate recovery partition.
This guide builds an unofficial development image. No command below writes a
device. Use a dedicated workspace because the platform patches also affect
shared Android projects.

## 1. Source checkout and host

Prepare a case-sensitive Linux filesystem with symlink support and enough
space for Android 17 sources, build outputs and temporary signed archives.
Keep `WORK` outside the five source repositories and avoid spaces in both
paths. On WSL, check the space on the Windows drive holding the virtual disk
as well as the Linux filesystem.

Use a normal Android build host with Git, Git LFS, repo, Python 3.11+, a C
compiler, GNU patch, rsync, kmod, libelf, OpenSSL, zstd, libdeflate, pahole
1.31 and the usual Android build dependencies. For private inputs use
patchelf 0.18.0, dtc 1.7.2 with the FDT utilities, JDK 17, GNU binutils,
ImageMagick 6 (`convert`) and `xxd`. The compiler for the kernel comes
from an independent pinned Android CI manifest.

Start at the parent of the manifest clone, after the [quick start](README.md).
Use absolute paths for the [local inputs](https://github.com/dingdang66686/android_device_oplus_ossi/blob/lineage-24.0/docs/inputs.md).
Set `STOCK` to the extracted ColorOS partition root, `IMS_APK` to the pinned
MT6893 service and `AGATE_VENDOR` to the directory holding the three Mali
libraries. See the [exact revisions and layouts](https://github.com/dingdang66686/android_device_oplus_ossi/blob/lineage-24.0/docs/recovery.md).
Keep these files outside the repositories and the workspace. Use the same
Bash session throughout. The check below only reads local files and works
before fetching Android.

```bash
set -e
P="$PWD/android_manifest_ossi"
D="$PWD/android_device_oplus_ossi"
K="$PWD/android_kernel_oplus_ossi"
M="$PWD/android_kernel_modules_oplus_ossi"
WORK="$HOME/ossi-build"
LOS="$WORK/los/lineage-24"
export OSSI_GPU=mali OSSI_VARIANT=userdebug
mkdir -p "$LOS"
python3 "$P/checkout.py" --verify
inputs=(--stock "$STOCK" --ims-apk "$IMS_APK" --agate-vendor "$AGATE_VENDOR")
python3 "$D/extract-files.py" install "$LOS" "${inputs[@]}" --check-sources
```

Expect 6,076 ColorOS paths, one APK and three libraries. This path needs
no existing Android output, device build or private vendor Git repository.

If you already have a matching A317r4 partition dump or target-files ZIP,
skip the local recipe check and use `inputs=(--stock "$STOCK" --lineage "$LINEAGE_FILES")`
instead. An authorized [full OTA](https://github.com/dingdang66686/android_device_oplus_ossi/blob/lineage-24.0/docs/ota-inputs.md)
can supply this directory as well. ColorOS SystemUI is required in both cases.

For experimental Panfrost, use `export OSSI_GPU=panfrost`, skip the Mali
check and replace the installer and verification in step 3 with the full
6,145-file private profile in the device guide. Use a separate output
directory when switching GPU variants.

## 2. Platform and driver sources

The manifest pins the platform at commit granularity, including the separate
hardware/oplus baseline. Run the following just once on a new workspace.

```bash
(
    cd "$LOS"
    repo init -u "file://$P" -b lineage-24.0 --git-lfs
    repo sync -c -j4
)
while read -r path revision remote; do
    git clone --no-checkout "$remote" "$WORK/$path"
    git -C "$WORK/$path" checkout --detach "$revision"
done < "$M/sources.tsv"
bash "$P/assemble.sh" "$WORK"
```

The installer checks the driver headers and replays all platform patches on
temporary files first. It downloads the pinned Android common kernel unless
you export `ACK_ARCHIVE` pointing to a local Gitiles archive or `ACK_GIT`
pointing to a repository containing that commit. The kernel tools verify
the Git tree and the file manifest. Archive timestamps may differ.

The device sources, HALs and vendor metadata are copied into the workspace.
Keep your maintained source changes in the five Git repositories. The build
workspace contains generated and private files. Never publish it as a Git tree.

If preparation was interrupted, inspect the last completed step. To continue
manually, use only the remaining commands below. Use an empty destination
for each restore and install. Keep any local work before replacing a tree.

```bash
bash "$K/restore.sh" "$WORK"
python3 "$M/restore.py" --headers "$WORK"
python3 "$M/restore.py" "$WORK"
python3 "$M/restore.py" --verify "$WORK"
python3 "$P/prepare.py" patch "$WORK"
python3 "$P/prepare.py" verify "$WORK"
python3 "$P/prepare.py" install "$WORK"
```

## 3. Inputs and toolchains

The default installation reconstructs the DT table and IMS interface JAR,
checks all 6,125 destinations, installs the paired vendor rules and prepares
the board sources. Adding `--dry-run` to the installer still runs DTC and D8
in temporary storage. Use `--check-sources` for the input-only check.

```bash
python3 "$D/extract-files.py" install "$LOS" "${inputs[@]}"
python3 "$D/restore-inputs.py" "$LOS" --mali --verify
python3 "$K/prepare-color.py" "$WORK"
fetch="$WORK/scripts/ossi-ack/fetch.py"
python3 "$fetch" prebuilts/clang/host/linux-x86 clang-r614150
python3 "$fetch" prebuilts/clang-tools linux-x86/bin
python3 "$fetch" prebuilts/rust-toolchain/linux-musl-x86 1.98.1.p1
python3 "$fetch" prebuilts/kernel-build-tools linux_musl-x86
```

The display table is derived locally from the same PEYM00 XML and kernel
sources. Treat its output as a private build input. The toolchain downloader
refuses to overwrite an existing destination.

## 4. Compile and verify

```bash
OSSI_KERNEL_JOBS=8 JOBS=8 bash "$P/build.sh" "$WORK"
TARGET_FILES="$LOS/out/target/product/ossi/obj/PACKAGING/target_files_intermediates/lineage_ossi-target_files.zip"
python3 "$P/verify-target.py" "$TARGET_FILES" --gpu "$OSSI_GPU" --variant "$OSSI_VARIANT"
```

The wrapper selects `lineage_ossi-cp2a-userdebug` by default. Android builds
the kernel and modules from source, creates the ramdisks and generates
target-files. Soong also builds the five board HALs and the Mali shim in
the same pass. The verifier checks installed paths, ELF architectures,
required symbols, dependencies and the generated TFA route. A clean build
and runtime validation of this source conversion are pending.

For a release candidate, also run the platform inventory. It checks the
checked-out commits and lists changes outside the platform patches. On a
Mali build, check the generated graph for accidental Mesa dependencies.

```bash
python3 "$P/prepare.py" inventory "$WORK"
if [ "$OSSI_GPU" = mali ]; then
    bash "$D/tools/check-mali-graph.sh" "$LOS/out"
fi
```

To compile just the kernel, DTB and modules from assembled sources, use a
dedicated object directory. The staging step checks the module signatures,
symbol versions and vermagic. It produces no Android images.

```bash
export OSSI_ACK_OBJECTS="$WORK/kernel_ossi_mainline/out/standalone-$OSSI_GPU"
board="$LOS/device/oplus/ossi/ack"
OSSI_KERNEL_JOBS=8 bash "$board/kernel.sh" "$OSSI_GPU"
python3 -B "$board/stage.py" "$OSSI_GPU" "$WORK/staged/$OSSI_GPU" "$WORK/staged/$OSSI_GPU/dtb.img"
unset OSSI_ACK_OBJECTS
```

## 5. Private local signing

Keep the release identity, target-files and OTA outside all Git and build
trees. The local signing helper uses owner-only files and unencrypted key
material. Protect the signing host and back up the identities separately.
Use an independent identity for your builds. It cannot update an installation
that trusts another maintainer's keys without a separate migration.

Set `KEYS` to a private absolute directory and `OTA` to a new absolute zip
path. Work from the Android root with the selected variant and GPU exported.
For the very first build, initialize the missing identities once.

```bash
cd "$LOS"
python3 "$P/release.py" --keys "$KEYS" --initialize "$TARGET_FILES"
```

For subsequent builds keep the same key set. Never initialize a replacement
for a missing production key.

```bash
python3 "$P/release.py" --keys "$KEYS" "$TARGET_FILES" "$OTA"
python3 "$P/check_ota.py" "${OTA%.zip}.signed-target-files.zip" "$OTA" \
    --certificate "$KEYS/releasekey.x509.pem" --checker "$LOS/out/host/linux-x86/bin/check_ota_package_signature"
```

The checks cover the expected block installer structure, project guard,
certificate, boot, recovery and empty super images. They do not replace a
hardware install, AVB verification or security review. This single-slot
installer updates the logical partitions and boot. The presence of a
recovery image in the ZIP does not mean the script flashes recovery directly.
Android's recovery update preference also matters on subsequent boots.
