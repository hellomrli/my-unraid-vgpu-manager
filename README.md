# my-unraid-vgpu-manager

Manage NVIDIA vGPU and Intel SR-IOV on Unraid by installing kernel-matched drivers, assigning virtual devices to VMs, and restoring enabled devices after reboot.

[![Validation](https://github.com/hellomrli/my-unraid-vgpu-manager/actions/workflows/check.yml/badge.svg)](https://github.com/hellomrli/my-unraid-vgpu-manager/actions/workflows/check.yml)
[![GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue)](LICENSE)

[English](README.md) · [简体中文](README.zh-CN.md) · [Documentation](docs/index.md)

## Install the plugin

Requires Unraid 7.2.3+ and a compatible GPU. Open **Plugins → Install Plugin** and paste:

```text
https://github.com/hellomrli/my-unraid-vgpu-manager/raw/master/my-unraid-vgpu-manager.plg
```

The manifest downloads the plugin package. Updates use the same plugin manager; no manual plugin Release download is required. Plugin installation does not install a GPU driver.

## Assign your first virtual GPU

Open **Settings → Unraid vGPU Manager**. Remove other plugins managing the same driver stack and reboot before installing a driver; monitoring-only tools are not conflicts.

| GPU | First action |
|---|---|
| Intel SR-IOV | Keep i915, install the driver and follow boot/IOMMU guidance. Set VF count and pass a VF to a VM. |
| NVIDIA vGPU | Select a supported series, install it, configure licensing, create a profile device and bind it to a stopped VM. Cold-start the VM. |

Guest systems need compatible drivers. Expected result is a loaded driver and virtual devices on the page, with enabled devices restored from verified cache after reboot.

> [!IMPORTANT]
> i915 is the default and recommended Intel driver. Switching between i915 and experimental xe requires one **Unraid host reboot**, not a VM restart. Disable GPU workload autostart while testing a switch, then verify the loaded driver before starting workloads.

![Driver tab with i915 default and xe selector, using isolated test data](docs/assets/drivers-en.png)

The preview shows the interface; it is not hardware certification. Both Intel packages use the experimental strongtz community port, which warns about xe on Meteor Lake/Lunar Lake.

## Maintain drivers and devices

- Driver checks report availability; explicit updates may stop affected workloads, which need manual restart.
- On the running kernel, NVIDIA and same-driver Intel updates can load without rebooting the host if the GPU is free. See [live update and verification](docs/guide.md#driver-updates-and-ccs0).
- OS upgrade preparation reads the kernel actually staged in `/boot/bzimage` and caches only enabled stacks.
- NVIDIA, i915 and xe keep separate selection and cache state. Do not manually co-install both Intel packages.
- Boot restoration uses verified cached packages before array startup; licensing may continue after the array starts.

Read the [user guide](docs/guide.md) for hardware limits, switching, cache recovery and removal. [Development](docs/development.md) and [architecture](docs/architecture.md) explain verification and lifecycle behavior.

## Support and license

Report [issues](https://github.com/hellomrli/my-unraid-vgpu-manager/issues) with Unraid/kernel versions, GPU model and relevant logs, removing secrets. [Plugin manifest](my-unraid-vgpu-manager.plg) records changes and package checksums. Driver sources: [Intel](https://github.com/hellomrli/my-i915-sriov-driver) and [NVIDIA](https://github.com/hellomrli/my-nvidia-vgpu-driver).

Licensed under [GPL-3.0](LICENSE). Isolated lifecycle and browser tests do not replace verification on your hardware.
