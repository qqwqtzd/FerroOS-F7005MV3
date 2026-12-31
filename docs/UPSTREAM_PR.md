# 上游 PR 草稿：ZTE ZXHN F7005MV3（`port/f7005mv3`）

> 目标仓库：<https://github.com/Heroicus/FerroOS>　关联 issue：#8
> 状态：**补丁已就绪（0001–0009），等实机验证后提 PR**。
> 上游规范：`CONTRIBUTING.md` 的 3-File board port recipe；新板在实机端到端验证前只能标
> 「🧪 社区编译尝鲜版（Community Preview）」。

## 提交命令（已实测：`git am -3` 对上游 main 0 冲突，16 files, +1051/−11）

```bash
gh repo fork Heroicus/FerroOS --clone=true --remote=true ferroos-pr   # 或网页 fork
cd ferroos-pr
git checkout -b port/f7005mv3
git am -3 /path/to/FerroOS-F7005MV3/patches/*.patch
git push -u origin port/f7005mv3
# 然后 gh pr create --repo Heroicus/FerroOS --base main --head <you>:port/f7005mv3 \
#   --title "port/f7005mv3: add ZTE ZXHN F7005MV3 (ZX279133 wired-only + USB)" --body-file ...
```

（`ci-quality.yml` 已监听 `port/*` 分支，推送后会自动跑质量门禁。）

## PR 标题 / 正文（草稿）

**Title**: `port/f7005mv3: add ZTE ZXHN F7005MV3 (ZX279133 wired-only + USB)`

**Body**:

```markdown
### Device
- ZTE ZXHN F7005MV3 (China Mobile), HW V3.0, `vid=5`
- ZX279133 (2×A53), 512 MiB DDR3, 256 MiB SkyHigh SPI-NAND (ML02G300WHI00)
- 1×2.5G RTL8221B + 3×1G, USB 3.0 + USB 2.0, GN28L97B XG-PON BOSA
- No Wi-Fi, no downstream FTTR, no POTS
- Flash layout (5 MTD nodes): u-boot 3M / others 2M / parameter tags 2M (RO) +
  kernel 16 MiB @ 0x00700000 + ubi 233 MiB @ 0x01700000 (compat 1.0)

Closes #8 (when hardware-verified).

### What this PR does
The DTS (`zx279133-zte-f7005mv3.dts`) and the `Device/zte_f7005mv3` skeleton already
exist on main; this PR wires the board into the FerroOS user space and build matrix:

1. `configs/ferroos-f7005mv3.defconfig` (zero LuCI; USB core/storage/uas kept;
   Wi-Fi/FTTR stripped)
2. `Device/zte_f7005mv3`: `DEVICE_COMPAT_VERSION := 1.0`, strip G100-only
   `zte-fttrd` / `zte-wifi7-runtime`, add `kmod-i2c-gpio uboot-envtools
   $(FERRO_IPSEC_PACKAGES)`
3. `zte-hal`: `BOARD_F7005MV3` (vid 5, flash 256/233/16, offsets 0x700000/0x1700000,
   `QUAD_PORT_2P5G_PORTS`, USB3+USB2, GN28L97, 1200 MHz ceiling) + `ALL_BOARDS`
4. `zte-ota`: normalize/label/flash-topology (`0x00700000 + 0x01700000 +
   0x0e900000 → 1.0`) + cross-board invariants (F7015TV3/F7005TV3/compat 2.0/transit
   must be rejected)
5. `ferro-apid`: `BoardCapabilities::f7005mv3()` snapshot (`ubi_mib 233`,
   `has_usb true`, no Wi-Fi/FTTR), `capability_rev_u16 = 22`, `live_hw` model label,
   ZX NPU vault whitelist
6. `ferro-migrate`: `F7005MV3_BOARDS`, `is_f7005mv3_board()`, and fix the compat
   detection: a 233 MiB UBI (0x0e900000) must map to 1.0 — without this, the legacy
   "has any ubi → 2.0" fallback contradicts the image metadata
7. `tools/multi-board/gen-multi-ota-manifest.py`: `zte,f7005mv3` BoardSpec (community,
   single_ubi_no_rescue, compat 1.0) + aliases
8. `build-matrix.yml`: `zte-f7005mv3` target (+ `zte` preset); docs: support matrix
   (19→20 devices) + `docs/F7005MV3_INSTALL_ZH.md`

### Testing
- `cargo test -p zte-hal` 12/12, `-p zte-ota` 74/74, `-p ferro-migrate` 40/40;
  new `ferro-apid` test `f7005mv3_wired_only_usb_capabilities_snapshot_and_ota_guards`
  passes (detect → JSON → TruthSnapshot → OTA apply guard 202/409)
- `python3 -m unittest discover -s tools/multi-board` 8/8; a synthetic f7005mv3
  sysupgrade image builds a valid `zwrt-ota-manifest/v1` manifest
- `git diff --check` clean

### Real-hardware status (to fill before merge)
- [ ] bootweb / RAM initramfs boot from stock partitions (backup first)
- [ ] `cat /tmp/sysinfo/board_name` = `zte,f7005mv3`; 5 MTD nodes
- [ ] `/api/capabilities`: PON=1, Wi-Fi=0, FTTR=0, USB=1, ports 2.5G+3×1G
- [ ] XG-PON O5 (GN28L97B calibration, OMCI, PPPoE), RTL8221B 2500M link,
      LAN2-4, USB 3.0/2.0, LEDs
- [ ] `sysupgrade` keep-config + reboot; `zte-ota status` shows the board (not unknown)
- [ ] bootweb / initramfs rescue tested (no TTL or disassembly required)

> Until the checklist is complete the board stays **🧪 Community Preview**.

### Notes for reviewers
- `DEFAULT_MANIFEST_URL` / OTA keys are NOT touched by the PR (our self-hosted OTA
  channel is build-time only, out of tree).
- `has_usb=true`; USB-WAN D-22 stays conservative (`smac0_free_probe_pending`) until
  someone probes SMAC0 on real hardware.
```

## 实机验证记录模板（到货后填）

| 项 | 结果 | 备注 |
| --- | --- | --- |
| `cat /tmp/sysinfo/board_name` | | 期望 `zte,f7005mv3` |
| `/proc/mtd` | | 5 节点：u-boot/others/parameter tags/kernel/ubi |
| `/api/capabilities` board_id / has_usb / ports | | `f7005mv3` / true / 5 个 |
| XG-PON O5 / DDM / OMCI / PPPoE | | |
| lan1 2500M 协商 / lan2-4 1G | | |
| USB3 / USB2 | | |
| LED / Reset 键 | | |
| sysupgrade 保留配置 | | |
| `zte-ota status` | | 期望显示 `ZTE ZXHN F7005MV3` |
| bootweb / initramfs 救砖 | | |
