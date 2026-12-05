# Rock Space RSD0614 OpenWrt bring-up

Experimental, evidence-driven OpenWrt/Linux bring-up for **Rock Space RSD0614 V1.0** on the Realtek RTL8197F family (`RTL8197FH-VG`).

## Current milestone

The project has already verified on a physical RSD0614 unit:

- 64 MiB DDR2 RAM;
- BH25Q64 8 MiB SPI NOR;
- UART `115200 8N1` and RealTek bootloader command mode;
- TFTP RAM load at `0x81000000` with `AUTOBURN 0`;
- OpenWrt 4.14.187 RAM-boot reaches Linux kernel init and `procd` userspace (`keep_bootcon`);
- v5.3.7 bounded UART IRQ diagnostics isolated silent `ttyS0` TX and the RX-timeout storm (`timeout=441/512`, `lsr=61`, `rbr=00`, `lcr=13`) to `0004-rtl8197f-dw-uart.patch` forcing non-VG `+0x24`/`adjlcr` quirks onto **RTL8197FH-VG** (`0x81970001`, standard `+0x00` 16550/DW-APB);
- **v5.3.9 (`v5.3.9-uart-soc-id-dispatch`), v5.4.1 & v5.4.2 (`v5.4.2-omnibus-readonly-survey`) hardware-verified on physical RSD0614 V1.0**:
  - Clean `ttyS0` 16550A TX/RX console without `keep_bootcon` (`soc_id=0x81970001 mode=vg-std`, `BOOTSTRAP=0x41258ee0` 40 MHz XTAL / 1000 MHz CPU / 64 MiB DDR2-533, `BOND_OPTION=0x4` `97FN`, `irq17=105, ERR=0`);
  - Read-only `spi0` / `BH25Q64` (`0x684017`, `div 28`, 8 MiB) across all 6 `read-only` MTD partitions (`mtd0..mtd5`, `flags=0x800`), stock `mtd2ro` `cr6c` header (`start=0x80a00000`, `burn=0x30000`, `len=0x256c02`);
  - Physical Reset button verified on **`GPIO_PEFGH` bit 4 (`&gpio1 4 GPIO_ACTIVE_LOW`, `BSP_GPIO_PIN_E4`, `xor=0x10`)**;
  - External switch verified as **`RTL8367S` (`chip_num=0x6367`, `ver=0x0020`, `EXT1=cpu_port 6`, LAN `0..3=0x00ef`, WAN `4=0x00f0`)** over bit-banged SMI **`SCK=&gpio1 24` (`PH0`), `SDA=&gpio1 23` (`PG7`)**, paired with live `SWCORE` Port 0 RGMII trunk (`P0GMIICR=0x00037d57` RX delay `7`, `RGMII_PAD_CTRL=0x579fff7f`, `EXTPCR0=0x000c0000`);
  - On-SoC 2.4 GHz WMAC verified alive as **`RTL8197G` (`HAL_HW_TYPE_ID=0x15`, `cut=1`)**;
- **v5.5.0 & v5.5.1 (`v5.5.1-vg-newdesc-ramboot`, CI run `#45379106697`) M2 wired Gigabit hardware-verified 100% on physical RSD0614 V1.0**:
  - `PCIe0` (`10ec:b814` `RTL8814BR`, 40 MHz, BAR0/BAR2 assigned), `RTL8367S` (`1000M/FD`, `VLAN 1: 4 6t`, `VLAN 2: 0 1 2 3 6t`), and `RTL8197FH-VG` native 6-dword new-descriptor `eth0` (`newdesc=1`, `CPUICR1=0x001861d3`, `rx_pkts=107`, `runout=0`, `CPUIISR=00000000`, `FCS wedge detector armed`);
  - `ping 192.168.1.1` (`4/4` replies, `1 ms`, `0%` loss) and Dropbear `ssh root@192.168.1.1` reached cleanly with zero kernel oops or errors;
- **v5.6.3 (`v5.6.3-m3-wifi-bringup-fixed-ramboot`, CI run `#45610643244`) dual-band Wi-Fi AP + full-MTU LuCI/SSH verified on physical RSD0614 V1.0**:
  - Zero kernel panic; `PCIe0` trained cleanly on **attempt 1/3** (`LTSSM=0x03983311`, `10ec:b814`), `RTL8367S` `1552B` trunk max-frame (`reg1200=7fcb maxLen088c=0610`) persisted across `swconfig`, full-MTU LuCI web login + Dropbear SSH login succeeded cleanly (`dropbear` deferred to `START=98`);
  - Both 5 GHz **`RTL8814BR` (`wlan0`, ch 36 VHT80, `RSD0614-OpenWrt-5G`)** and 2.4 GHz **`RTL8197G` (`wlan1`, ch 6 HT20, `RSD0614-OpenWrt-2G`)** APs came UP and joined `br-lan` with read-only `/dev/mtd1` factory RF calibration (`tgpwr=17/19 dBm`), and a real smartphone associated on 5 GHz WPA2-PSK at **`VHT NSS2-MCS9` (`780 Mbps`)**, `tx_fail=0`, 4-chain RSSI `79`, DHCP lease `192.168.1.179`, with **`26.5 MiB` free RAM**;
- **v5.6.4 (`v5.6.4-m3-router-hardened-ramboot`, CI run `#45723595834`) verified on physical RSD0614 V1.0**:
  - Zero panic, zero UART `n=512` RX byte-stealing, zero `swnic`/`8367S` boot spam, `27.4 MiB` free RAM;
  - Stale `switch0` `VLAN 3..8` / `VLAN 7` WAN->LAN L2 bypass 100% closed (only `VLAN 1 [4 6t]` & `VLAN 2 [0 1 2 3 6t]`), `FLOWOFFLOAD` active in `iptables FORWARD`, `block_relay=0` on both radios with PC LAN -> 5 GHz phone `ping 192.168.1.179` (`4/4`, `0%` loss, avg `7 ms`), WEXT freq/rate/txpow/operstate UP (`5.18 GHz` `1.56 Gb/s` `17 dBm` & `2.437 GHz` `130 Mb/s` `19 dBm`), and LuCI login via `uhttpd-mod-lua`;
- **v5.6.5 (`v5.6.5-m3-final-ramboot`, CI run `#45827182660`)**: compiled & offline-audited (`32/32` PASS, `4,221,200` bytes / `0x00406910`, `decoded_size=14,633,113` B / `13.955 MiB`, SHA-256 `d1a22aac2d25851aa84d6227aa7f4080cd57f4d27c5eca78f9a00251267216a2`) adding TX A-MPDU, Short GI, real regulatory country codes, masked WEXT WPA2, and read-only `mtd2ro` non-64K survey;
- **v5.7.0 (`v5.7.0-m3-full-router-repeater-ramboot`, CI run `#45850489679`)**: compiled & offline-audited (`32/32` PASS, `7m33s` warm cache, `4,142,576` bytes / `0x003f35f0`, `decoded_size=14,368,249` B / `13.703 MiB` [`2.297 MiB` headroom], SHA-256 `a03fe0204761dbd11b929a3eef78bc4bb80eb3625caec7aac8c7fa12c1fc824a`, `rtl8192cd.ko` `undef=156 missing=0 proc_init=1 giwname=1 giwtxpow=1 wstats=1 nat25=1 bss=694560B`) enabling full Wi-Fi Repeater (`CLIENT_MODE` / `UNIVERSAL_REPEATER` `wlanX-vxd` / `VXD_DIFF_MAC` / `RTK_BR_EXT` NAT2.5), Multi-SSID (`wlanX-va0`), `libiwinfo` WEXT compat + `iwinfo` CLI, `relayd` + `luci-proto-relay`, LuCI 19.07 Scan/Join fix, `eth_skb_pad`, and zero-risk kernel diet;
- **v5.7.1 (`v5.7.1-m3-full-router-repeater-hardened-ramboot`, CI run `#47264390440`)**: compiled & offline-audited (`32/32` PASS, `9m51s`, `4,145,072` bytes / `0x003f3fb0`, `decoded_size=14,377,465` B / `13.711 MiB` [`2.289 MiB` headroom], SHA-256 `e2d7794dd5912046b677aa61931f9da62c2bd573484634708ccef33ebd7143c4`, `rtl8192cd.ko` `undef=157 missing=0 proc_init=1 giwname=1 giwtxpow=1 wstats=1 nat25=1 wlan_sta_state_notify=1 bss=694560B`) applying a first-pass 4-agent adversarial audit across driver, `libiwinfo`, `netifd`, LuCI, and wired RX/TX;
- **v5.7.2 (`v5.7.2-m3-full-router-repeater-hardened-ramboot`, CI run `#47306624533`) verified on physical RSD0614 V1.0**:
  - Compiled & offline-audited (`32/32` PASS, `6m30s`, `4,144,432` bytes / `0x003f3d30`, `decoded_size=14,381,049` B / `13.715 MiB` [`2.285 MiB` headroom], SHA-256 `00994c8ea123588c58ffd7ee4fb028781a69d5081af0f28479123d269ae351c6`);
  - **Zero kernel panic/oops/deadlock/UART noise/NIC pressure** across full boot and live **Same-Band 5 GHz Universal Repeater (`wlan0` AP + `wlan0-vxd` STA)** via LuCI Scan & Join: `PCIe0` attempt `1/3`, both radios UP with TX A-MPDU (`ampdu=1`) & Short GI (`1733.5 Mb/s` 5 GHz, `144.5 Mb/s` 2.4 GHz, `block_relay=0`), `wlan0-vxd` completed WPA2 4-way handshake (`operstate=up`, DHCP lease obtained, `aggre mthd: AMPDU`, `sta_in_firmware: yes`), `libiwinfo` WEXT CLI reported all 6 interfaces, `/proc/wlan0` (`0500`) & `/proc/wlan0/mib_auth` (`0400`) & `/tmp/Wireless` (`0700`) locked, 6 read-only MTDs (`flags=0x800`; decoded Tenda/Rock Space `"nice"` SquashFS 4.0 XZ at `mtd2+0x256c12`), `switch0` `VLAN 1/2` only (`maxLen088c=0610`), `FLOWOFFLOAD` active, `MemTotal=59,864 kB` / `MemFree=26,112 kB`;
  - Isolated real-world Repeater issues from hardware log: `192.168.1.1/24` LAN-vs-WWAN subnet collision blocking upstream gateway ARP (`accept_local=0`) and `ntpd`, `dnsmasq` binding `:53` / warning on `wlan0-vxd` (rogue-DHCP risk in `relayd` mode), `rtl_giwrate`/`query_vht_rate` active-BW inflation, `clnt_switch_chan_to_bss` 40 MHz regdomain clamp bug, VN/APAC country clamping to 4-channel ETSI, and benign RTL8814B close `Error Flag: 0xffff0000`;
- **v5.7.4 (`v5.7.4-m3-full-router-repeater-verified-ramboot`, CI run `#47475299578`)**: compiled & offline-audited (`32/32` PASS, `8m08s`, `4,152,848` bytes / `0x003f5e10`, `decoded_size=14,394,361` B / `13.728 MiB` [`2.272 MiB` headroom], SHA-256 `da28900a79154e210a743cc43ed53590ab16dbffdc9134637e2a323705b57bec`, `rtl8192cd.ko` `undef=157 missing=0 proc_init=1 giwname=1 giwtxpow=1 wstats=1 nat25=1 sta_notify=1 bss=694560B`, superseded by `v5.7.5`);
- **v5.7.5 (`v5.7.5-m3-full-router-repeater-verified-ramboot`, CI run `#47511767545`, `6m33s`, `deep_audit` `32/32` PASS, `4,152,400` B / `0x003f5c50`, `decoded_size=14,397,945` B / `13.731 MiB` [`2,379,271` B / `2.269 MiB` headroom below loader `0x81000000`], SHA-256 `70277dac1e2c247ad5b00c69d30c10335dbda153291cc47907f88f0f72bd3ffd`, superseded by `v5.7.6`)**: consolidated 4-agent deep audit (`K1–K14`, `W1–W9`, `U1–U3`);
- **v5.7.6 (`v5.7.6-m3-full-router-repeater-verified-ramboot` — current candidate, CI run `#47518612617`, `35m39s` incl. one-time cold `tc-v2` seed, `deep_audit` `32/32` PASS, `4,153,264` B / `0x003f5fb0`, `decoded_size=14,399,481` B / `13.732 MiB` [`2,377,735` B / `2.268 MiB` headroom below loader `0x81000000`], SHA-256 `4c54bb0b35036ddc7071acb131062076dcb86e37639728a7ee45aba4f2da477a`, `rtl8192cd.ko` `undef=157 missing=0 bss=694560B`, `0` new compiler warnings; `NOT YET VERIFIED` on hardware)** consolidating post-`v5.7.5` 4-agent adversarial audit remediation across `rtl8192cd` (`D1–D5`), kernel/wired/switch/SPI/survey (`K15–K20`), userspace/`netifd`/hotplug (`U4–U7`), and CI/audit/provenance (`C1–C5`):
  - **Wi-Fi Driver `rtl8192cd` (`patches/rtl8192cd-4.14-rsd0614.patch`)**: fixes **P0** uninitialized `priv->interface_addrcam_entry` (`0` vs `-1`) clobbering 5 GHz hardware `ADDR_CAM` slot 0 when `wlan0-vxd` or `wlan0-va0..va3` opens and resets VXD/VAP entries on root `ADDR_CAM` clear (`D1`); fixes **P1** CVE-2017-13077 KRACK TX PN reset on M3 retransmission in `8192cd_psk.c` while preserving legitimate PTK rekey (`D2`); fixes **P1** `DELAY_REFILL_RX_BUF` `refill_idx` & `pbuf = NULL` in `rtl88XX_rx_isr()` corrupt/NULL SKB recovery under 64 MiB OOM (`D3`); fixes **P1** NAT2.5 IPv6 `scan_tlv()` infinite loop on 0-length ICMPv6 option & `len == 1` OOB (`D4`); wraps `#ifdef CHECK_HANGUP` tasklet-kill block in `{ ... }` (`D5`);
  - **Kernel, Wired NIC, RTL8367S, SPI-NOR & Survey (`patches/9996-rsd0614-vg-rgmii-and-pcie.patch`, `patches/9997-rsd0614-hw-survey-diag.patch`)**: serializes `rsd0614_hw_survey_show()` SWCORE MMIO reads with `mutex_trylock(&rtl865x_hal_lock)` + `SYSC_CLKMANAGE BIT(11)` recheck against Level-3 Lexra bus freeze (`K15`); guards `/proc/rsd0614_probe` `"pcie0"` with `rsd0614_pcie0_enumerated()` against resetting a live PCI-enumerated `RTL8814BR` when `wlan0` is absent + aligns 40 MHz VG MDIO `0x08=0x3101` (`K16`); tracks dirty 4K CVLAN `VID >= 32` bitmap in `rtl8367b.c` so deleted tagged-only VLANs are scrubbed (`K17`); propagates `spi_flash_wait_busy()` `SR_TXE`/timeout via `sheipa_xfer_err = -EIO` + short-circuits `getdr`/`do_spi_recv`/`dw_spi_transfer` (`K18`); clears TX slot & advances `txDoneIdx` before `SMP_UNLOCK_ETH_XMIT` in `New_swNic_txDone()` (`K19`); exports live `RTL8367S` per-VID jack portmask (`rtl8367s_vlan_jack_mask()`) + `get_unaligned_be16` to `rtl819x_eth_xmit()` so tagged ISP WAN VLANs (`VID != 1`) egress their configured switch jacks (`K20`);
  - **Userspace, `netifd` & Hotplug (`harden_source.py`)**: fixes `rsd0614-survey probe-smi`/`probe-all` `-EBUSY` abort under `set -eu` with `eth0` & enumerated-`PCIe0` skip guards (`U4`); hardens `35-rsd0614-subnet-check` with atomic PID temp+`mv`, pidless lockdir recovery, `ACTION=ifupdate` + `IFUPDATE_ADDRESSES`, all non-`br-lan` CIDRs, actual LAN prefix length, and bounded `br-lan` IP settle wait (`U5–U6`); emits `${ifname}_coexist=0` unconditionally for standalone root STA (`U7`);
  - **CI, Offline Audit & Provenance**: commit-only CI cache keys + `DONOR`/`LUCI`/`PACKAGES` in `tc_key` + stale seed pruning (`C1`); corrected loader headroom (`LZMA_TEXT_START=0x81000000`) (`C2`); `&gpio1` phandle check + full MTD child-node scan in `deep_audit.py` + expanded `export_build_evidence.py`, `Build-RSD0614.ps1` `PROJECT_COMMIT`, and refreshed `docs/BUILD_LOCAL.md` (`C3–C5`);
  - **Unchanged safety boundary**: all 6 MTD partitions stay `read-only`, `pcie1` remains disabled, unverified LED GPIOs remain unclaimed, and persistent flash remains **NO-GO**.

## Consolidated bring-up roadmap

1. **M1 (`v5.3.9` -> `v5.4.2` — VERIFIED on physical RSD0614 V1.0)**: Clean `ttyS0` console, read-only `BH25Q64` MTDs, Reset button (`gpio1 4`), `RTL8367S` (`smi_pefgh_24_23`), `RTL8197G` WMAC (`HAL 0x15`), and `PCIe0` `10ec:b814` Link UP.
2. **M2 (`v5.5.1-vg-newdesc-ramboot` — VERIFIED on physical RSD0614 V1.0)**: Full Gigabit wired RAM-boot router (`RTL8367S` `switch0` + `RTL8197FH-VG` 6-dword NIC + LAN `192.168.1.1` ping/SSH + `PCIe0` `10ec:b814` + Reset button).
3. **M3 (`v5.7.2` dual-band AP TX A-MPDU/SGI + Same-Band 5 GHz Universal Repeater `wlan0-vxd` VERIFIED -> `v5.7.6-m3-full-router-repeater-verified-ramboot` current candidate, `NOT YET VERIFIED` on hardware)**: Complete RAM-boot router with full-MTU Gigabit wired + PPPoE + tagged ISP WAN VLANs + IPv6 + NAT/`FLOWOFFLOAD` + dual-band Wi-Fi AP + collision-safe Wi-Fi Repeater (WISP / `relayd` / NAT2.5 / Same-Band & Cross-Band Universal Repeater) + Multi-SSID Guest Wi-Fi (`wlanX-va0`) + LuCI 19.07 Scan/Join/Associated Stations (`libiwinfo` WEXT + `rpcd` wext + `iwinfo` CLI). Persistent flash remains **NO-GO** unless an explicit later milestone changes `AGENTS.md`.

## Safety contract

This repository is for **RAM-boot development only** at the current stage.

- Persistent flash remains **NO-GO**.
- Do not add `factory.bin`, `sysupgrade.bin`, `AUTOBURN 1`, `FLW`, erase commands, or automatic router deployment to CI.
- The stock full-flash backup, CFG/calibration data, credentials, HARs, and device-unique material must stay private and must not be committed.
- CI may build and audit artifacts; loading an image into a physical router remains a manual review gate.

## Reproducible inputs

Pinned upstream/donor revisions live in [`SOURCE_LOCK.json`](SOURCE_LOCK.json). The board-specific source is intentionally small and applied on top of the pinned donor/base/driver/feed trees during a build.

## Local Linux / Cloud VM + Windows Docker builds

See [`docs/BUILD_LOCAL.md`](docs/BUILD_LOCAL.md).

On Linux (with persistent `$HOME/.cache/rsd0614-openwrt` seed cache, ~6–10 min warm rebuilds on 2 vCPUs):

```bash
PYTHONDONTWRITEBYTECODE=1 python3 run_tests.py
JOBS=2 bash build-local-linux.sh
```

On Windows PowerShell + Docker Desktop:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\Test-RSD0614.ps1
.\Build-RSD0614.ps1 -Jobs 2
```

Review the generated `out/<timestamp>/` evidence before any physical RAM boot.

## GitHub Actions

- **CI / preflight** runs on GitHub-hosted Ubuntu for pushes and pull requests.
- **Full initramfs build** runs only by explicit `workflow_dispatch` or the controlled `.github/build-trigger` path on a GitHub-hosted Ubuntu VM (`JOBS=4`, caching builder image, `dl/`, and toolchain seed via `actions/cache@v4` while compiling `target/linux` and `RSD0614` loader 100% clean every run). It never contacts a router.
- Build outputs and audit evidence are uploaded as workflow artifacts.

This repository is currently public. GitHub explicitly recommends against attaching a self-hosted runner to a public repository. Keep builds on GitHub-hosted runners unless the repository is made private and the runner threat model is reviewed.

## Repository layout

- `RSD0614.dts` — M3 RAM-boot DTS (verified wired Gigabit + Reset button + 40 MHz PCIe0 + `RTL8197G` WMAC + 6 read-only MTDs; `pcie1` disabled).
- `seed-rsd0614-initramfs.config` — initramfs configuration (`kmod-rtl8192cd-rsd0614`, LuCI 19.07 + `uhttpd`, `relayd` + `luci-proto-relay`, `iwinfo`, `wireless-tools`, `ethtool`, `iperf3`, zero-risk kernel diet; `# CONFIG_GDB is not set`).
- `packages/rtl8192cd-rsd0614/Makefile` — out-of-tree pinned Realtek SDK v3.6.0 dual-band Wi-Fi kernel package (AP + STA + Universal Repeater + MBSSID).
- `build-rsd0614-initramfs.sh` — pinned build orchestration inside Linux/Docker with opt-in `CACHE_DIR` toolchain/dl seed support.
- `build-local-linux.sh` — local Linux / Cloud VM cached Docker build wrapper.
- `harden_source.py` — donor-tree isolation, target hardening, M3 wired + dual-band wireless `netifd`/UCI config, and `usr/sbin/rsd0614-survey` staging.
- `deep_audit.py` — binary/DTB/CPIO/SPI-NOR/network/Wi-Fi/LuCI/survey offline audit.
- `test_*.py` — regression suite.
- `patches/` — target-specific kernel, driver, `libiwinfo`, and `rpcd` patches (`9996` VG RGMII/PCIe0, `9997` omnibus survey/probe, `9998*` UART, `9999` `BH25Q64`, `rtl8192cd-4.14-rsd0614.patch`, `iwinfo-wext-rsd0614.patch`, `rpcd-iwinfo-wext-rsd0614.patch`).
- `docs/` — current audit/build notes.

## License

New project-specific code is covered by [`LICENSE_NEW_CODE.txt`](LICENSE_NEW_CODE.txt). Upstream/donor code is fetched at build time and retains its own licensing.
