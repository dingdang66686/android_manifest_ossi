# Source origins and notices

The project provides the PEYM00 integration tools, a pinned repo manifest
and a set of changes to upstream projects. The upstream source is obtained
separately. Preserve individual copyright notices and license terms.

- The Android platform and LineageOS projects are identified by remote,
  project name and Git commit in [default.xml](default.xml). Each entry of
  [platform.tsv](patches/platform.tsv) records the upstream project path,
  base commit, patch filename and SHA-256. Each patch includes the original
  and resulting Git blob IDs.
- The platform patches change Android, LineageOS and OPlus code under its
  existing notices. The build-rule change in external/libmnl belongs to the
  [LGPL 2.1](LICENSES/LGPL-2.1.txt) project. The changes to build/soong
  add optional host configuration for memory-constrained builds. The
  system/core changes include a host verifier warning for unknown legacy
  HIDL interfaces. Review the device's HIDL declarations manually.
- The build metadata under vendor-metadata was generated for the ossi
  product. It describes file paths and build rules only. The files it
  references must be supplied separately.
- [Apache-2.0](LICENSE) covers the manifest tooling unless marked otherwise.
  Related board repositories carry their own notices, including
  [kernel sources](https://github.com/dingdang66686/android_kernel_oplus_ossi/blob/lineage-24.0/SOURCES.md)
  and [driver origins](https://github.com/dingdang66686/android_kernel_modules_oplus_ossi/blob/lineage-24.0/NOTICE.md).
- The repositories do not grant rights to third-party firmware, applications,
  GPU userspace or vendor files. Use only material you are authorized to use.

OPPO, MediaTek, Arm, Android and LineageOS names identify compatible products
or upstream sources. This is an independent development project.
