# OPPO K9 Pro 5G · LineageOS 24.0

适用机型为 PEYM00，项目号 21061，代号 ossi，平台 MT6893。基于 Android 17 和 Android Common Kernel 7.3。社区非官方移植，当前基线是 A317r4。

**本次仅发布源码。** 仓库没有可刷入的系统包，也不分发原厂固件、闭源驱动、设备校准数据或签名密钥。测试机使用的是本地签名的 userdebug 系统，SELinux 处于宽松模式，ADB 仍需授权。正式使用前需要补齐安全策略和实机验证。

## 准备条件

先看[文件提取说明](https://github.com/dingdang66686/android_device_oplus_ossi/blob/lineage-24.0/docs/inputs.md)，确认所需材料齐全后再同步 Android。

- 默认 Mali 清单有 6,125 个目标文件。先按[来源与版本](https://github.com/dingdang66686/android_device_oplus_ossi/blob/lineage-24.0/docs/recovery.md)准备原机 ColorOS 13.1.0.254、一个 MT6893 IMS 服务 APK 和三个 agate 图形库。可在同步 Android 前用 `--check-sources` 核对 6,076 个原厂路径和这四项外部输入。
- 可选用[按需获取工具](https://github.com/dingdang66686/android_device_oplus_ossi/blob/lineage-24.0/docs/vendor.md)单独获取四个已锁定的外部文件，约 56 MiB。仅在有权获取和使用时执行。构建和提取脚本不会自动下载这些文件。
- 五个板级 HAL 与 Mali 兼容库已改为由 Soong 编译。准备流程无需旧版 Android 输出或私有仓库，配套 A317r4 镜像可作为补充输入的替代来源。首次完整编译仍待验证。
- [官方提交准备情况](https://github.com/dingdang66686/android_device_oplus_ossi/blob/lineage-24.0/docs/submission.md)列出了待解决项。移除 15 项相机及人脸相关输入后的版本只做了静态检查，尚未编译或刷机。
- 默认图形组合是 Mali kbase r53p0 和 64 位 r49p1 用户态。Panfrost 另需 Mesa 输入，使用完整的 6,145 项私有清单。两种组合请使用不同的产品输出目录。

## 获取和检查源码

在区分大小写的 Linux 文件系统中新建空目录，安装 Git、Python 3.11 或更新版本、GNU C 编译器和常用 Linux 构建工具。以下操作只获取五个源码仓并运行主机测试，不会连接手机。

```bash
git clone -b lineage-24.0 https://github.com/dingdang66686/android_manifest_ossi.git
cd android_manifest_ossi
python3 checkout.py
bash test.sh
cd ..
```

五个仓库已在本地时，可以在清单仓内运行 `bash test.sh --static`。该命令核对版本锁、平台补丁、模块清单及脚本语法，无需下载源码或编译。

完整流程见[编译和本地签名](BUILD.md)。清单仓通过 [sources.lock](sources.lock) 固定四个配套仓，通过 [default.xml](default.xml) 固定 Android 项目。请保留五个仓的同级目录结构，并将大体积工作目录和私有输入放在仓库外。使用 WSL 时请同时检查 Windows 宿主盘和 Linux 文件系统的可用空间。

| 仓库 | 维护内容 |
| --- | --- |
| [设备树](https://github.com/dingdang66686/android_device_oplus_ossi) | 产品配置、启动、恢复环境、驱动选择和文件提取 |
| [内核](https://github.com/dingdang66686/android_kernel_oplus_ossi) | ACK 基线、板级适配、设备树和显示参数重建 |
| [树外模块](https://github.com/dingdang66686/android_kernel_modules_oplus_ossi) | 原机 4.19、联发科 6.6 来源和配套板级驱动 |
| [硬件支持](https://github.com/dingdang66686/android_hardware_oplus_ossi) | HAL、兼容库和构建工具 |
| [清单](README.md) | 平台版本、补丁、构建入口和检查脚本 |

## 测试范围

A316 清空数据安装后，通过 Lineage Recovery 保留数据升级到 A317r4。升级启动和随后一次正常重启均已确认三簇 CPU 调频。A317r4 直接清空数据首启、受保护视频、插卡通话、指纹录入等项目仍需专项验证。电量显示在一次重启后出现跳变。

[功能状态](STATUS.md) 区分实机、主机及尚待验证的项目。[维护说明](CONTRIBUTING.md) 介绍如何提交补丁和复核版本。反馈问题请提供设备型号、版本、复现步骤和已脱敏的日志片段，不要附上完整镜像、身份标识或密钥。
