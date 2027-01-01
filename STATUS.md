# PEYM00 support status

## Changes since A317r4

The latest source revision has only passed static checks and local input
verification. It builds the ODM TinyXML2 9 library from source and accepts
the matching MT6893 IMS APK. The Mali profile selects 6,125 destinations.
The full private profile selects 6,145. Both omit 15 camera and face inputs,
the two old XML binaries, five prebuilt board HALs, one shim and one route
file. The historical private snapshot is intact.

In a workspace without Android build outputs, all six board preparation
results matched their pins. Local reconstruction verified 6,123 destinations.
The board DTS and IMS interface JAR have matching recipe and input pins.
Their generation, the Soong build and runtime tests remain pending.
The ELF checks also passed on the six historical A317r4 binaries.

Test camera startup, portrait, face functions, dual SIM IMS, audio and
display before promoting this revision. See [submission readiness](https://github.com/dingdang66686/android_device_oplus_ossi/blob/lineage-24.0/docs/submission.md).

## What was tested

A316 was installed after a data wipe. Its first Android boot lacked all
three CPU frequency policies. On the same phone, the locally signed A317r4
OTA was then installed through Lineage Recovery while keeping encrypted data.
The upgrade boot and one subsequent normal reboot both had working frequency
scaling. A clean first boot of A317r4 remains untested.

| Area | Observation on A317r4 | Open work |
| --- | --- | --- |
| Boot and storage | Standard Android init, 80 modules in Android on the Mali build, F2FS data and file-based encryption | Repeat a clean install on a spare test device |
| Lineage Recovery | Physical buttons, display, USB enumeration, ADB sideload and whole-package verification passed | Test updates from several installed versions. The bootloader sometimes needs the hardware key combination |
| CPU | All three clusters had changed frequency before Android reported boot complete on reboot. No firmware wait retries or recorded faults in either run | More cold-start samples |
| Display | Mali, Vulkan Graphite and AFBC active. The driver reported 3,065 compressed frames and zero display errors in one sample | Four Settings scrolls reached 120 Hz but the app layer averaged about 105–108 fps over the measured intervals |
| Video | Software and MTK AVC decoded clear and ClearKey CENC clips, 72 frames each | Neither clip required a secure decoder. RenderEngine reported no protected context. Widevine L1 remains unverified |
| Sensors | Accelerometer, gyroscope, orientation, rotation and light events arrived | Magnetometer accuracy level 3 but about 87 µT at rest after reboot. Repeat away from magnetic interference |
| Connectivity | Wi-Fi reconnected and validated on reboot. Bluetooth and NFC services were on | No SIM or paired peripheral tests on this build |
| Camera and audio | Five cameras enumerated and two ALSA cards appeared. Camera enumeration took longer than Android startup | Repeat capture, recording and voice-call tests |
| Power | Temperature readings and charging services available | UI battery level changed from 75% to 66% across reboot while the MTK reading stayed at 66%. Check estimate initialization, charging state and smoothing |
| Biometrics | Framework and vendor services included | Fingerprint enrollment and authentication were deferred after the data wipe |

Earlier development builds used different boot images and, in some cases,
different vendor files. Historical passes on those builds do not qualify a
feature here. The device currently has no public binary release.

## Host-side coverage

- Android repo loaded 1,243 pinned projects. All 14 platform patches replayed
  on the pinned source blobs and reproduced the expected postimage hashes.
  The full platform inventory covered 35 edited and two new files, including
  both Skia dither sources required by the fingerprint rendering path.
- The ACK archive was reconstructed and checked against its upstream Git tree.
  The board kernel and external modules were compiled from restored sources.
  The DT table reconstructed from source matched the boot and recovery
  tables in the signed A317r4 target-files byte for byte.
- The two GPU selections passed module staging. Mali produced 81 signed
  modules with 6,814 checked imports. Panfrost produced 82 with 6,876.
  One module is reserved for recovery. Panfrost shared the common kernel
  objects with the first build. It has no A317r4 hardware test.
- The five board HALs and one routing file matched the pinned inputs when
  rebuilt using existing Android output headers and libraries.
- The 6,149-file Mali profile was reconstructed from matching stock and
  Lineage inputs. The full OTA extractor recovered all 28 required Lineage
  inputs without a device and the complete 6,149-file dry run passed.
  An additional reconstruction recovered 25 of 28 Lineage
  inputs, including IMS AIDL, from alternative local sources. That run used both old
  TinyXML2 binaries and the SDK 31 IMS service from A317r4. The 64-bit power
  HAL preserves a compatibility stub in libpowerhal_Init. Full vendor power
  hint behavior is unverified.
- The full private profile includes 20 more files.
- An incremental Mali userdebug build produced target-files with the
  reconstructed inputs. The packaging tool reported success, followed by a
  shell error. Running the artifact verifier independently confirmed the
  module sets, board HALs and policies, graphics selection and images.
  The revised wrapper has only been checked statically. An Android build
  starting from empty source and output directories remains untested.

## Before a production release

Keep the project check for 21061. A shared product alias does not identify
a compatible handset. Check SELinux policy in enforcing mode, secure media
paths, USB and recovery behavior, input provenance, and sustained power
management on hardware. The tested userdebug image used permissive SELinux.
No production support, automatic updates or hardware certification are claimed.
