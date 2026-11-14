# Architecture

[Documentation index](index.md) · [User guide](guide.md)

```text
┌────────────────────────────────────────────────────────────────────┐
│  Unraid WebUI   Settings -> Unraid vGPU Manager                    │
│  Drivers  |  NVIDIA GPU  |  Intel SR-IOV                           │
└───────────────┬────────────────────────────────────────────────────┘
               │
               ▼
┌────────────────────────────────────────────────────────────────────┐
│  PHP   web.php - actions.php - kernel.php                          │
└───────────────┬────────────────────────────────────────────────────┘
               │
               ▼
┌────────────────────────────────────────────────────────────────────┐
│  Shell   rc.vgpu - common.sh - download.sh                         │
│          update-check.sh - upgrade-check.sh                        │
└───────────────┬────────────────────────────────────┬───────────────┘
               │                                    │
               ▼                                    ▼
┌───────────────────────────┐      ┌─────────────────────────────────┐
│  /boot/config/plugins/    │      │  GitHub Release assets          │
│    my-unraid-vgpu-manager/│      │  my-nvidia-vgpu-driver          │
│    packages/<kernel>/     │      │  my-i915-sriov-driver builds    │
└───────────────┬───────────┘      └─────────────────────────────────┘
               │
               ▼
┌────────────────────────────────────────────────────────────────────┐
│  Kernel modules and vGPU devices -> VMs, Docker (--gpus all)       │
└────────────────────────────────────────────────────────────────────┘
```

The page renders the interface, `kernel.php` reads the kernel staged for the next boot, and the shell layer owns everything that touches packages and modules. Packages live on the flash drive under `/boot/config/plugins/my-unraid-vgpu-manager/packages/<kernel>/`, which is what makes both boot restore and upgrade pre-staging work without re-downloading.
