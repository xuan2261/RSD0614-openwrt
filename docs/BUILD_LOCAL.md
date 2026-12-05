# RSD0614 OpenWrt v5.7.6 — M3 Full Router + Dual-Band Wi-Fi Repeater RAM-boot pipeline

This build is intended for controlled **RAM boot** qualification (`v5.7.6-m3-full-router-repeater-verified-ramboot`; router hardware runtime `NOT YET VERIFIED FOR v5.7.6`).

Safety state:
- `spi0` (`sheipa-spi` mutex-serialized + bounded polling timeouts + fast error propagation + conservative single-lane `BH25Q64` `0x684017` profile) is enabled strictly for **read-only** MTD inspection across all 6 `read-only` partitions (`CONFIG_MTD_SPLIT_*` disabled);
- hardware-verified M3 peripherals are enabled in `RSD0614.dts`: `gpio0`/`gpio1`, Reset button (`&gpio1 4 GPIO_ACTIVE_LOW`), external `RTL8367S` switch (`0x6367`/`0x0020`, `gpio1 24` SCK / `gpio1 23` SDA, `cpu_port=6`, `1552B` trunk max-frame, dirty-4K CVLAN cleanup, live per-VID jack portmask, LAN `0..3` VID2 `eth0.2` `192.168.1.1/24`, WAN `4` VID1 `eth0.1` DHCP), `&ethernet` (`RTL8197FH-VG` native 6-dword new-descriptor RX/TX engine), `&pcie0` (`40 MHz` XTAL + VG MDIO `0x08=0x3101` for `10ec:b814` `RTL8814BR` 5 GHz), and on-SoC 2.4 GHz `&wmac` (`RTL8197G` `HAL 0x15`) driven by `rtl8192cd.ko` (`AP`, `VAP`, `VXD` Universal Repeater, `NAT2.5`, WEXT/`libiwinfo` + LuCI 19.07);
- passive `/proc/rsd0614_hw_survey` (`0400`, `.write = NULL`, `rtl865x_hal_lock` trylock-guarded SWCORE reads), opt-in manual `/proc/rsd0614_probe` (`0600`, guarded against live `eth0`/`wlan0`/`wlan1`/enumerated `PCIe0`), and sanitized `/usr/sbin/rsd0614-survey` remain built in without auto-execution at boot and without reading or printing secret `cfg`/`cpe`/`cfm` partition payloads;
- `pcie1` (unverified, shares IRQ 6 with `wmac`) and unverified LED GPIOs remain disabled in `RSD0614.dts`;
- enabled startup services do not call `mount_root`;
- `realtek,rtl8197f-uart` dispatches register layout and LCR/divisor quirks at runtime by SoC ID (`RTL8197FH-VG` `0x81970001` `vg-std`);
- persistent flash remains **NO-GO**.

## Local Linux / Cloud VM build (recommended fast path)

```bash
PYTHONDONTWRITEBYTECODE=1 python3 run_tests.py
JOBS=2 bash build-local-linux.sh
```

- `build-local-linux.sh` uses a fresh ephemeral Docker named volume per build (`rsd0614-openwrt-v576-work-<run_id>`, removed on exit) while persisting the pinned Debian Bullseye builder image (`builder/builder.tar.zst`), upstream tarballs (`cache/dl/`), and host/toolchain seed (`cache/seed/toolchain-<tc_key>.tar.zst`, auto-pruning stale seeds) under `${RSD0614_CACHE_ROOT:-$HOME/.cache/rsd0614-openwrt}`.
- Target packages, Linux `4.14.187`, `RSD0614.dts`, `rtl8192cd.ko`, CPIO rootfs, and the `BOARD="RSD0614"` LZMA loader (`LZMA_TEXT_START=0x81000000`) are **never** cached and always compile fresh (~10–13 minutes warm on 2 vCPUs; ~6–7 minutes warm on 4-vCPU GitHub Actions).

## Local Windows PowerShell preflight & build

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\Test-RSD0614.ps1
.\Build-RSD0614.ps1 -Jobs 2
```

Require preflight:

```text
LOCAL_REGRESSION: <N> tests; failures=0; errors=0
PREFLIGHT EXECUTION PASS
```

v5.7.6 PowerShell builds use the dedicated Docker volume:

```text
rsd0614-openwrt-v576-work
```

Older `v5.2` through `v5.7.5` work volumes are intentionally preserved. Do not delete them and do not run `docker volume prune`.

A successful compile is not boot proof. Review `BUILD_RESULT.txt`, `BINARY_AUDIT.json`, provenance, the candidate SHA-256 and UART/runtime evidence before changing any hardware gate.
