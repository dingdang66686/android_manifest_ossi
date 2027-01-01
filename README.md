# OPPO K9 Pro 5G · LineageOS 24.0

Unofficial Android 17 sources for **PEYM00** (ossi, MediaTek MT6893, project
21061). This is the entry point for the five source repositories. The
baseline is the A317r4 development build with Android Common Kernel 7.3.
This is a community port without official LineageOS or OPPO support.

**Source release only.** There are no flashable downloads here. Building the
Mali configuration requires authorized files from both the matching ColorOS
release and one of the following A317r4 sources. Use a matching installation,
its signed target-files, or the [verified full OTA](https://github.com/dingdang66686/android_device_oplus_ossi/blob/lineage-24.0/docs/ota-inputs.md).
A stock phone alone is insufficient. Check the [input guide](https://github.com/dingdang66686/android_device_oplus_ossi/blob/lineage-24.0/docs/inputs.md)
before downloading Android. Firmware, proprietary libraries, calibration data
and signing material are excluded.

The [alternative input guide](https://github.com/dingdang66686/android_device_oplus_ossi/blob/lineage-24.0/docs/recovery.md)
describes how to recover 25 of the 28 Lineage-specific inputs using additional
local sources and previous Android intermediates. The two TinyXML2 libraries
and the IMS service APK still require matching A317r4 files.

[简体中文](README.zh-CN.md) · [Build guide](BUILD.md) · [Device status](STATUS.md) · [Maintenance](CONTRIBUTING.md) · [Source pins](sources.lock)

| Source | Purpose |
| --- | --- |
| [Device](https://github.com/dingdang66686/android_device_oplus_ossi) | Product, init, partitions, overlays, GPU selection, recovery and extraction |
| [Kernel](https://github.com/dingdang66686/android_kernel_oplus_ossi) | Pinned ACK tree, board changes, reconstruction and integrity checks |
| [Kernel modules](https://github.com/dingdang66686/android_kernel_modules_oplus_ossi) | Drivers and pinned imports from the 4.19 and 6.6 trees |
| [Hardware](https://github.com/dingdang66686/android_hardware_oplus_ossi) | HAL sources, compatibility libraries and toolchain helpers |
| [Manifest](default.xml) | Platform pins, [patches](patches/platform.tsv), build metadata and host checks |

## Start here

Use an empty folder on a case-sensitive Linux filesystem. This first step
fetches only the five source repositories and runs host tests. It does not
access a phone or fetch Android, vendor files or signing keys.

```bash
git clone -b lineage-24.0 https://github.com/dingdang66686/android_manifest_ossi.git
cd android_manifest_ossi
python3 checkout.py
bash test.sh
cd ..
```

For a local review without compiling host fixtures, use `bash test.sh --static`
inside the manifest checkout. This checks the four source pins, the platform
patch manifests, the module source list and script syntax. It does not build
Android or download sources.

For the full system, follow [BUILD.md](BUILD.md). The default GPU is Mali
kbase r53p0 with a proprietary 64-bit r49p1 userspace. Panfrost is a separate
build option with additional Mesa inputs. Keep the kernel, modules, display
stack and vendor userspace from one build together.

## Current limits

The A317r4 handset tests used a locally signed **userdebug** build with
SELinux permissive and authenticated ADB. Treat it as development software.
It is not a production security baseline. See [STATUS.md](STATUS.md) for
the exact coverage and limitations. Do not use these instructions for a
different board sharing a product alias.

## Licensing and contributions

The manifest tools use [Apache-2.0](LICENSE) unless otherwise marked.
Upstream sources, patches and notices retain their own terms. See
[NOTICE.md](NOTICE.md). Do not include proprietary files in bug reports or
pull requests.
