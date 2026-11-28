# my-unraid-vgpu-manager

本插件帮助 Unraid 用户安装匹配内核的 NVIDIA vGPU 或 Intel SR-IOV 驱动，将虚拟 GPU 分配给虚拟机，并在重启后恢复启用的设备。

[![验证](https://github.com/hellomrli/my-unraid-vgpu-manager/actions/workflows/check.yml/badge.svg)](https://github.com/hellomrli/my-unraid-vgpu-manager/actions/workflows/check.yml)
[![GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue)](LICENSE)

[English](README.md) · [简体中文](README.zh-CN.md) · [文档入口](docs/index.md)

## 安装插件

需要 Unraid 7.2.3+ 和兼容 GPU。在“插件 → 安装插件”粘贴：

```text
https://github.com/hellomrli/my-unraid-vgpu-manager/raw/master/my-unraid-vgpu-manager.plg
```

清单自动下载插件包，后续更新也通过插件管理器，无需手动下载插件 Release。安装插件不会自动安装 GPU 驱动。

## 分配第一个虚拟 GPU

进入“设置 → Unraid vGPU 管理器”。安装驱动前卸载管理同一驱动栈的其他插件并重启；仅监控 GPU 的工具不属于冲突插件。

| GPU | 首次操作 |
|---|---|
| Intel SR-IOV | 保留 i915，安装并按页面配置 IOMMU/启动参数，设置 VF 数量，将 VF 直通给 VM |
| NVIDIA vGPU | 选择支持的系列并安装，配置授权，创建配置档设备并绑定已关闭的 VM，再冷启动 VM |

客户机需要兼容驱动。完成后页面应显示已加载驱动和虚拟设备；启用的设备重启后从校验缓存恢复。

> [!IMPORTANT]
> Intel 默认、推荐使用 i915。在 i915 和实验性 xe 之间切换，需要重启一次 **Unraid 宿主机**，只重启虚拟机不生效。测试切换前关闭 GPU 工作负载自动启动，确认实际驱动加载成功后再运行负载。

![使用隔离测试数据的驱动页，显示默认 i915 与 xe 选择器](docs/assets/drivers-zh.png)

截图展示界面，不代表硬件认证。两个 Intel 包来自 strongtz 实验性移植，上游对 Meteor Lake/Lunar Lake 的 xe 支持有限制。

## 维护驱动与设备

- 定时检查仅报告更新；显式更新可能停止相关负载，完成或失败后均需核查并手动启动。
- 在当前内核上，NVIDIA 更新和同一 Intel 驱动的更新都可以在 GPU 释放后在线生效，无需重启 NAS。见[热更新及验证方法](docs/guide.zh-CN.md#驱动更新与-ccs0)。
- 系统升级准备读取 `/boot/bzimage` 的待启动内核，只为启用的驱动栈预缓存。
- NVIDIA、i915 和 xe 分别管理选择与缓存，不要手动同时安装两个 Intel 包。
- 开机先离线恢复校验包，授权服务器请求可在阵列启动后继续。

硬件限制、切换、缓存恢复和卸载见 [使用指南](docs/guide.zh-CN.md)。[开发指南](docs/development.zh-CN.md) 和 [架构说明](docs/architecture.zh-CN.md) 说明验证与生命周期。

## 反馈和许可证

提交 [Issue](https://github.com/hellomrli/my-unraid-vgpu-manager/issues) 时提供 Unraid/内核、GPU 型号和脱敏日志。[插件清单](my-unraid-vgpu-manager.plg) 保留变更与校验信息，驱动来源为 [Intel](https://github.com/hellomrli/my-i915-sriov-driver) 和 [NVIDIA](https://github.com/hellomrli/my-nvidia-vgpu-driver)。

采用 [GPL-3.0](LICENSE)。隔离生命周期及浏览器测试不能代替自己的 Unraid 硬件验证。
