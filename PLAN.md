# FerroOS × ZTE ZXHN F7005MV3：可行性研究与「跟随上游自动构建」方案

- 调研日期：2026-12-31
- 上游快照：`Heroicus/FerroOS` `main` @ `dbaf2577976b5d56e1fb3f8aa85e0bbd3cbc9e31`（v6.3.1 之后）
- 相关 issue：<https://github.com/Heroicus/FerroOS/issues/8>（2026-12-29 由 flyingmyname 提交「申请适配ZTE ZXHN F7005MV3」，维护者 2026-12-30 回复：已登记进多机型适配评估清单，需实机 TTL 配合）

---

## 0. 结论（先看这里）

1. **「G100 固件直接刷 F7005MV3」不可行，会变砖。** 两者只是同 SoC（ZX279133 / 双核 A53 / 512 MiB DDR / 256 MiB NAND / 同 NPU+PON IP 核）；G100 有 MT7993 Wi-Fi 7、ZX279201 下联 FTTR、**464 MiB UBI @0x2c00000（kernel @0x1c00000）**，F7005MV3 无 Wi-Fi、无 FTTR、**233 MiB UBI @0x1700000（kernel @0x700000）**，启动 env 链路也不同。
2. **但「基于官方项目做 F7005MV3 自动跟随构建」完全可行，而且比预想的近得多。** 上游主干里**已经埋好了 F7005MV3 的板级 DTS 和设备定义**（DTS、`pon-onus.mk` 的 `Device/zte_f7005mv3`、preinit、`02_network`、PON 参数/校准解析里都有 F7005MV3 字样），缺的是把它「接通」到 CI / HAL / OTA 守卫 / 文档的约 10 处胶水代码（见 §2.2、§4.3）。
3. **最省事的参考模板不是 G100，而是同一产品线的 F7015TV3**（纯有线、无 Wi-Fi/FTTR、1×2.5G RTL8221B + 3×1G、GN28L97 XG-PON，和 F7005MV3 几乎同构，只差 USB 与分区偏移）。上游已有 `configs/ferroos-f7015tv3.defconfig` + `zte_f7015tv3.mk` + HAL/OTA/snapshot 全套接线，照抄改数即可。
4. **自动同步方案**：独立仓库保存「补丁栈（patch stack）+ 一个 workflow」。cron 轮询上游 release/tag → 浅克隆该 tag → `git apply --3way` 补丁 → 跑上游同款 in-tree ZTE 构建 → 发 Release（tag 带上游版本号）。补丁冲突时停手开 issue，不自动乱改；上游合入 F7005MV3 后退役补丁，直接吃官方版本和官方 OTA。
5. **可选的「完整自有 OTA」**：需要替换镜像内嵌的 `release-current.pub`（换成自己的 usign 公钥）并自建 `latest.json` 签名清单；否则镜像内嵌的是上游公钥，官方清单里没有 `zte,f7005mv3` 条目，OTA 检查只会「无更新」，升级走手动上传 `.bin`/`sysupgrade`（标准 NAND/UBI 路径不校验 OTA 签名，见 §4.6）。

---

## 1. 硬件对照（为什么「同 CPU」不等于「可互刷」）

| 项 | G100S-17N3 | F7015TV3 | **F7005MV3** | F7005TV3 |
| --- | --- | --- | --- | --- |
| SoC | ZX279133（2×A53 @1.2G，133s） | ZX279133 | **ZX279133（HW V3.0，`vid=5`）** | ZX279133（V3.1，`vid=4`） |
| RAM / NAND | 512 MiB / 256 MiB | 512 MiB / 256 MiB | **512 MiB / 256 MiB（SkyHigh ML02G300WHI00）** | 512 MiB / 256 MiB（Winbond） |
| Wi-Fi | MT7993 Wi-Fi 7（MLO/WOE） | 无 | **无** | 无 |
| 下联 FTTR | ZX279201 mini-OLT | 无 | **无** | 无 |
| 有线 | 2.5G SFP 光电复用 + 4×1G + USB3 | 1×2.5G(RTL8221B) + 3×1G，无 USB | **1×2.5G(RTL8221B) + 3×1G + USB3 + USB2** | 1×2.5G + 3×1G，无 USB |
| 上联光口 | 10G PON | XG-PON GN28L97 | **XG-PON GN28L97B** | 10G-EPON GN28L97（asym） |
| kernel 槽 | 16 MiB @ `0x1c00000` | 16 MiB @ `0x900000` | **16 MiB @ `0x700000`** | 16 MiB @ `0x1700000` |
| UBI | 464 MiB @ `0x2c00000` | 230 MiB @ `0x1900000` | **233 MiB @ `0x1700000`** | 216 MiB @ `0x2700000` |
| 保留原厂区 | 28 MiB（32M 版）/ 专用 256M 布局 | 0..0x900000 | **0..0x700000：u-boot 3M / others 2M / parameter tags 2M（只读）** | 0..0x1700000 |
| 原厂 `parameter tags` | 见各版 | 4 MiB | **2 MiB（tag 512 = 12 位 GPON SN；2176/2177 为 RCOM 占位）** | 4 MiB |
| 启动 | 原厂 zxboot / 专用迁移脚本 | 原厂 zxboot → 需改 env | **原厂 U-Boot `bootcmd=zxboot`；社区已有一致做法：改 env `bootcmd` 指向 `0x700000` 的 FIT** | 同左 |

> 说明：复用面 = 内核 + ZX279133 平台驱动（NPU/ZCAM/BTTL SEC/PON/PHY/USB3）；**不可复用面** = DTS、分区表、U-Boot env、板级能力（Wi-Fi/FTTR/USB/端口）、打包的运行时包。FerroOS 多平台框架（`BoardProfile` + `BoardCapabilities` + `sysupgrade` 拓扑守卫）本来就是按这个边界设计的。

---

## 2. 上游 FerroOS 现状盘点（`main` @ dbaf257）

仓库同时有两条产品线：
- **G100 正式线**（iStoreOS/LuCI、官方签名 OTA、`build-istoreos-g100s.yml`、`configs/g100*-istoreos-25.12.defconfig`）；
- **多平台 FerroOS 线**（zero-LuCI，纯 Rust 控制面，`configs/ferroos-*.defconfig`、`build-matrix.yml`）。`f7015tv3 / g7715v5 / g7615-132` 等社区板都在这条线，**F7005MV3 也必须走这条线**。

### 2.1 已经有的（不用写）

| 位置 | 内容 |
| --- | --- |
| `target/linux/zte/files/arch/arm64/boot/dts/zte/zx279133-zte-f7005mv3.dts` | 完整板级 DTS：model/compatible `zte,f7005mv3`；LED（power gpio2.6、pon gpio3.14、lan1-4 gpio4.2-5、usb）；reset gpio0.4；pinctrl pad-cfg；`&pwm_pins` 让出 p0-13；`&pon_i2c` 用 gpio0.9/0.10；`&usb2` okay（usb3 由 dtsi 默认使能）；`&mdio0` RTL8221B C45 addr1 + reset gpio0.8；`&nppt`→lan1；`direct_ge_ports`→lan2-4；`&pon_port` txp gpio2.2；`&spifc` 固定分区（u-boot 3M / others 2M / parameter tags 2M / kernel 16M @0x700000 / ubi 233M @0x1700000）。注释里带硬件实测信息（GN28L97B、O5、OMCI、PPPoE 等） |
| `target/linux/zte/image/pon-onus.mk:158-166` | `Device/zte_f7005mv3`：继承 `Device/zte-xgpon-onu-nand-ubi`（`sysupgrade-tar + append-metadata`，`KERNEL_SIZE=16384k`），`SUPPORTED_DEVICES += zte,f7005mv3 zte,zxhn-f7005mv3`，已加入 `TARGET_DEVICES` |
| `target/linux/zte/zx279133/base-files/lib/preinit/05_zte_ubi_overlay_prepare:198` | `zte,f7005mv3` 已在 shared-UBI 列表（ubiblock rootfs + overlay 逻辑） |
| `target/linux/zte/zx279133/base-files/etc/board.d/02_network` | direct multi-port 拓扑 + lan1..lan4 规范化已覆盖 F7005MV3 |
| `package/zte/zte-pon-core`（`uci_cfg/paramtag.rs:157`、`parser.rs:367`） | F7005MV3 的 tag512 真 SN 与 RCOM 占位处理；hw_ver 后缀回退（`F7005MV3`→`V3.0`） |
| `package/zte/zte-core/src/pon_calibrate.c:1413`、`package/zte/zte-pon-tools/src/ponctl.c:2321,2536` | GN28L96/97 的 1028B/1024B 二进制校准（F7005MV3 已点名） |
| `target/linux/zte/base-files/lib/upgrade/platform.sh` | 标准 `kernel`+`ubi`（`nand_do_upgrade`, `CI_KERNPART=kernel`, `CI_UBIPART=ubi`）路径直接适用 |
| 上游 issue #8 | 已登记，待实机验证 |

### 2.2 缺的（要补的「胶水」）

| # | 缺口 | 位置（对照 F7015TV3 的现成写法） | 不补的后果 |
| --- | --- | --- | --- |
| 1 | 没有 defconfig | 新建 `configs/ferroos-f7005mv3.defconfig`（复制 `ferroos-f7015tv3.defconfig` 328 行，改 `CONFIG_TARGET_zte_zx279133_DEVICE_zte_f7005mv3=y` 等） | `build-matrix` 第一步 `test -f $DEFCONFIG_PATH` 直接失败，CI 编不出 |
| 2 | `build-matrix.yml` 的 `CATALOG` / `PRESETS["zte"]` 没有 `zte-f7005mv3` | 照 `zte-f7015tv3` 条目加：`build_mode: in-tree-zte`、`profile: zte_f7005mv3`、`defconfig: configs/ferroos-f7005mv3.defconfig`、`artifact_patterns: ["*f7005mv3*-sysupgrade.bin","*f7005mv3*.manifest"]` | 无法调度矩阵构建 |
| 3 | `zte-hal` 没有 `BOARD_F7005MV3` | `package/zte/zte-rs/crates/zte-hal/src/boards.rs`（照 `BOARD_F7015TV3`）+ `lib.rs` 测试 + `ALL_BOARDS` | `detect_board_from_compat()` 返回 `None` → `ferro-apid` 走 `unknown_board()`：`has_pon=false`、`ports=[]`、UI 全部门控失效 |
| 4 | `zte-ota` 不认识 F7005MV3 | `crates/zte-ota/src/board.rs`：`normalize_board()`（:405 附近）、`board_display_label()`（:539）、拓扑分支（:1331，照 f7015tv3：`ko==0x700000 && uo==0x1700000 && u.size==0x0e900000 → 1.0`）+ 测试 | 拓扑探测落到 `_ => (None, "Unsupported device board")`，OTA 检查/应用被拒 |
| 5 | `ferro-apid` 没有 F7005MV3 能力快照 | `crates/ferro-apid/src/snapshot.rs`：match 分支（:577 附近）+ `f7005mv3()`（照 `f7015tv3()`：`ubi_mib: 233`、`has_usb: true`、`ports: ports_from_hal(BOARD_F7005MV3.ports)`…）+ `capability_rev_u16`（:2244）+ 测试；`live_hw/system.rs` 型号名；`ferro_vault.rs:3546` ZX NPU 白名单 | Web 端显示 unknown board，无线/FTTR/USB/端口全按未知处理 |
| 6 | `ferro-migrate` 不认 F7005MV3，compat 会算错 | `crates/ferro-migrate/src/env.rs` 加 `F7005MV3_BOARDS` / `is_f7005mv3_board()` / 并入 `is_ferro_onu_board()`；`early.rs::compute_compat_version` 加 `0x0e900000 → "1.0"`；`ferro-migrate/src/tests.rs` | **关键 bug**：`has_any_ubi` 为真会掉进旧分支把 compat 算成 `2.0`，而镜像元数据是 `1.0` → 升级守卫/回滚状态机自相矛盾 |
| 7 | 板级 profile 没做完 | `pon-onus.mk` 的 `Device/zte_f7005mv3` 没有 `DEVICE_COMPAT_VERSION := 1.0` + message；没像 f7015tv3 那样 `filter-out zte-fttrd zte-wifi7-runtime`（G100 专属）；没加 IPSec 包；DTS 缺 `bdinfo@0`（vid=5，可选，`read_fallback_hw_ver` 有 model 后缀回退） | 镜像里带无用的 Wi-Fi7/FTTR 运行时；compat 默认值不明确 |
| 8 | 清单工具没有 BoardSpec | `tools/multi-board/gen-multi-ota-manifest.py`：`BOARD_REGISTRY`（照 `zte,f7015tv3`，`support_tier="community"`）+ `BOARD_ALIASES`（`zte_f7005mv3` / `zte,zxhn-f7005mv3`） | 不能生成含 f7005mv3 的 OTA 清单（走自有 OTA 才需要） |
| 9 | 文档未收编 | `README.md` 机型表、`README-FERROOS.md`、`docs/SUPPORTED_DEVICES.md`、`docs/INSTALL_GUIDE_ZH.md`（目前写着「严禁刷入 … F7005MV3」——那是给 G100 用户看的跨板警告，需新增 F7005MV3 自己的安装章节） | 用户无安装指引；上游矩阵宣称 19 款不含它 |
| 10 | 上游 isssue #8 未闭环 | 维护者要求「TTL 实机配合」 | 合入官方主线前，只能靠自己的构建项目 |

> 另：`tools/multi-board/run-gcp-multi.sh` 的 preset/映射表可顺手加 `f7005mv3`（自建 GCP runner 时用）。

---

## 3. 为什么不能直接拿 G100 固件改

- 分区偏移/UBI 大小不同（G100 464M @0x2c00000 vs F7005MV3 233M @0x1700000），`sysupgrade` 的 `compat_version` 守卫也会直接拒绝。
- G100 镜像装 `zte-fttrd` + `zte-wifi7-runtime` + `kmod-mt7996e`，DTS 有 MT7993/ZX279201 节点；F7005MV3 上这些硬件不存在。
- G100 的 U-Boot env/bootcmd、迁移脚本（`g100s-migrate-464m.sh`）都是按 G100 布局写的。
- 结论：**用 F7015TV3 那条「wired-only 多平台线」当模板**，而不是 G100 正式线。G100 的正式线只提供「如何做官方签名 OTA/迁移脚本」的参考。

---

## 4. 方案：`ferroos-f7005mv3` 跟随上游自动构建项目

### 4.1 总体架构

```
Heroicus/FerroOS  (upstream, tags v6.x.y)
        │  schedule (cron 每 3–6h) 或 workflow_dispatch
        ▼
[Sync job]  GitHub API 取最新 release/tag
        │  已是本仓库 release? → 退出
        ▼
  shallow checkout upstream@<tag>  →  git apply --3way patches/*.patch
        │  冲突? → 开 issue（附冲突文件+补丁名）+ 停止；不自动瞎改
        ▼
[Build job]  in-tree ZTE 构建（复用上游 build-matrix 的同款命令）
        │   依赖: OpenWrt 25.12 树 + Linux 7.3.x + Rust aarch64 + Go 1.24 + Node 22
        │   （可选 ccache 缓存，把冷编 1–2h 压到 20–40min）
        ▼
[Release]  tag = f7005mv3-v<上游版本>
        ├─ ferroos-zte-zx279133-zte_f7005mv3-sysupgrade.bin
        ├─ ferroos-zte-zx279133-zte_f7005mv3-initramfs.itb   (RAM 启动 / transit)
        ├─ *.manifest + SHA256SUMS.txt + build-meta.json (含 upstream SHA)
        └─ notes: 上游版本号 / 变更 / 实测状态
```

### 4.2 两种维护模型（推荐 A，PR 时再 fork）

- **A. 补丁栈仓库（推荐）**：不 fork 上游；自己的仓库只放 `patches/`（`git format-patch` 产物）+ `.github/workflows/sync-and-build.yml` + README。上游 tag 永远原样、可复现；每个补丁独立 3-way apply，冲突范围小；升级/回滚只看 tag。
- **B. fork + merge/rebase bot**：`main` 上叠自己的提交，cron 里 `git rebase upstream/<tag>` 或 `git merge`。好处是开 PR 上游方便，坏处是历史噪声大、冲突时处理更重。
- 实操：用 A 做流水线；要提上游 PR 时从上游 fork 一个分支、把同样 9 个补丁 `git am` 过去即可（`ci-quality.yml` 的 `port/*` 分支触发器就是给这种分支准备的）。

### 4.3 补丁拆分与预估（约 300–600 行，含测试）

| # | 补丁 | 文件 | 要点 |
| --- | --- | --- | --- |
| 01 | configs | `configs/ferroos-f7005mv3.defconfig`（新，328 行） | 复制 f7015tv3 defconfig；`CONFIG_TARGET_zte_zx279133_DEVICE_zte_f7005mv3=y`；保留 USB 相关（F7005MV3 有 USB3+USB2）；去掉不需要的选项 |
| 02 | image/profile | `target/linux/zte/image/pon-onus.mk` | `DEVICE_COMPAT_VERSION := 1.0` + message；`DEVICE_PACKAGES := $(filter-out zte-fttrd zte-wifi7-runtime,$(ZTE_ONU_COMMON_PACKAGES)) …`；可加 `kmod-i2c-gpio uboot-envtools jq` 与 IPSec 包（参考 f7015tv3）；**保留** usb 包（F7005MV3 有 USB）。或改为 `image/boards/community/zte_f7005mv3.mk` 并从 pon-onus.mk 删掉原 define（符合上游「Add 2 Files & Run」规范） |
| 03 | hal | `crates/zte-hal/src/boards.rs`、`lib.rs` | `BOARD_F7005MV3`：`compatible "zte,f7005mv3"`、aliases `zte,zxhn-f7005mv3`；`board_vid: 5`；`ram_mb 512`；`flash: 256/233/16, kernel_offset 0x0070_0000, ubi_offset 0x0170_0000, peb 128, compat "1.0", paramtag "parameter tags", wlan "wlan"`；光口 GN28L97 bus、txp `gpio2.2`；`wifi none`；热 500–1200 MHz；`ports: QUAD_PORT_2P5G_PORTS`（lan1 2.5G / lan2-4 1G）；**`has_usb2: true, has_usb3: true`**；加进 `ALL_BOARDS` + 单测 |
| 04 | ota | `crates/zte-ota/src/board.rs` | `normalize_board` 加 `zte_f7005mv3`/`zte,zxhn-f7005mv3`→`zte,f7005mv3`；display label `"ZTE ZXHN F7005MV3"`；拓扑：`ko==0x0070_0000 && uo==0x0170_0000 && u.size==0x0e90_0000 → ("1.0","256 MiB SPI-NAND / 233 MiB UBI layout (compat 1.0)")`；单测（含「与 f7015tv3 互拒」的跨板守卫用例） |
| 05 | apid | `crates/ferro-apid/src/snapshot.rs`、`live_hw/system.rs`、`ferro_vault.rs` | compat match 分支 + `f7005mv3()`（`ubi_mib: 233`、`has_usb: true`、`has_wifi: false`、`has_fttr: false`、`eth_2p5g_ports: 1`、`eth_1g_ports: 3`、`ports_from_hal(BOARD_F7005MV3.ports)`）+ `capability_rev_u16`（新值，别撞）＋ 测试；型号名；vault 的 ZX NPU 白名单 |
| 06 | migrate | `crates/ferro-migrate/src/env.rs`、`early.rs`、`tests.rs` | `F7005MV3_BOARDS`、`is_f7005mv3_board()`、并入 `is_ferro_onu_board()`；`compute_compat_version` 加 `0x0e900000 → 1.0`（**并补一条防回归测试**：不能落到 2.0 分支）；仿 f7015tv3 的 `suite_*_wired_only_fresh_and_idempotent` 加 F7005MV3 用例（注意 `has_usb=true`） |
| 07 | manifest 工具 | `tools/multi-board/gen-multi-ota-manifest.py` | `BoardSpec("zte,f7005mv3", platform="zte_zx279133", flash_topology="single_ubi_no_rescue", image_format="sysupgrade_bin", arch="aarch64", allowed_compat=("1.0",), support_tier="community")`；别名表两条 |
| 08 | CI | `.github/workflows/build-matrix.yml` | `CATALOG["zte-f7005mv3"]`（照 zte-f7015tv3 条目，`profile: zte_f7005mv3`、`defconfig: configs/ferroos-f7005mv3.defconfig`、`max_size_mb: 64`、artifact patterns）；`PRESETS["zte"]` 追加；`targets` 描述文字 | 
| 09 | docs | `README.md`、`README-FERROOS.md`、`docs/SUPPORTED_DEVICES.md`、`docs/INSTALL_GUIDE_ZH.md` | 机型表加 F7005MV3（🧪 社区尝鲜版）；新增 F7005MV3 安装章节（见 §4.7）；把「严禁刷入 F7005MV3」的措辞限定为 G100 跨板警告 |
| 10 | (可选) DTS | `zx279133-zte-f7005mv3.dts` | 补 `soc { bdinfo@0 { board_info_id = <0x05>; board_info_name = "F7005MV3","V3.0"; outerphy_desc_name = "", "phy_RTL8226", ""; } }`（对照 F7005TV3；非阻塞，`read_fallback_hw_ver` 能从 model 推出 V3.0） |

### 4.4 同步 / 构建 workflow（骨架，单仓库）

```yaml
name: sync-and-build-f7005mv3
on:
  schedule: [{cron: '23 */4 * * *'}]   # 每 4h 轮询
  workflow_dispatch:
    inputs:
      upstream_tag: {type: string, required: false}

permissions: {contents: write, issues: write}

jobs:
  resolve:
    outputs: {tag: ..., need: ...}
    steps:
      - uses: actions/checkout@v4
      - id: r
        run: |
          # 取上游最新「稳定 release」tag（或 semver 最大的 tag）
          latest=$(gh api repos/Heroicus/FerroOS/releases --jq '[.[]|select(.draft|not)|select(.prerelease|not)][0].tag_name')
          # 本仓库已有 f7005mv3-$latest release 且不是强制? -> need=false
          # 记录 last-built tag 到 .state 或直接查 release
  build:
    needs: resolve
    if: needs.resolve.outputs.need == 'true'
    runs-on: ubuntu-24.04
    timeout-minutes: 340
    steps:
      - uses: actions/checkout@v4            # 我们的仓库（patches/）
      - uses: actions/checkout@v4            # 上游 tag
        with: {repository: Heroicus/FerroOS, ref: "${{ needs.resolve.outputs.tag }}", path: upstream}
      - run: |
          cd upstream
          for p in ../patches/*.patch; do git apply --3way "$p" || { echo "CONFLICT $p"; exit 1; }; done
      # 安装依赖（照抄上游 build-matrix.yml 的 apt 列表）、rustup target aarch64-unknown-linux-musl、
      # Node 22、Go 1.24.6、node package/zte/ferro-web/scripts/build.mjs
      # feeds update/install、prepare-ksmbd.py、prepare-*.sh、go.config
      - run: |
          cd upstream
          cat configs/ferroos-f7005mv3.defconfig "$RUNNER_TEMP/go.config" > .config   # 或跑 build-matrix 的整套
          make defconfig
          make -j4 download && make -j4 ZWRT_BUILD_ID="${{ github.sha }}"
      - run: |
          # 收集 bin/targets/zte/zx279133/*f7005mv3* -> stage + SHA256SUMS + build-meta.json
          gh release create "f7005mv3-${TAG}" --title "FerroOS ${TAG} for F7005MV3" ...
```

要点：
- **冲突策略**：`git apply --3way` 失败 → `gh issue create --label sync-conflict`，附 `git apply --reject` 的 `.rej` 摘要；不自动生成半成品。
- **去抖**：上游一天可能发 2–5 个版本；可只在「最新 stable 且本仓库未构建」时触发（骨架已如此），或加 `concurrency` 防叠跑。
- **构建成本**：in-tree 全量（OpenWrt + kernel 7.3 + Rust workspace + Go bootstrap + ferro-web），上游 runner 限 340 分钟、`-j4`；冷编估 1–2h。公开仓库 Actions 免费；可加 `ccache`（`actions/cache` 存 `~/.ccache`，并在 `.config` 开 `CONFIG_CCACHE=y`）把增量压到 20–40min。
- **为什么不直接 `workflow_dispatch` 上游的 `build-matrix.yml`**：上游那份的 `CATALOG` 没有 `zte-f7005mv3`，且我们不想把 fork 当长期维护面；补丁里已含 `build-matrix.yml` 的条目，如果选择 fork 路线也能直接 `gh workflow run build-matrix.yml -f targets=zte-f7005mv3`。
- **产物命名**：上游 `IMG_PREFIX` 计算为 `ferroos-zte-zx279133`，设备前缀 `ferroos-zte-zx279133-zte_f7005mv3` → `ferroos-zte-zx279133-zte_f7005mv3-sysupgrade.bin`；同时会产出 `...-initramfs.itb`（`KERNEL_INITRAMFS` 在 include/image.mk:632 恒构建）可当 transit。
- **GitHub 注意**：cron 在仓库 60 天无活动会被禁用（本流程每次 release 会产生活动，一般没问题）；fork 仓库的 Actions 默认关闭，需手动启用。

### 4.5 版本号约定

- 我们仓库 release tag：`f7005mv3-v6.3.1`（语义：上游 v6.3.1 + 本补丁栈 `v1`；补丁栈变更可加 `.1`）。
- 镜像内部：`/etc/zwrt_version` 由 `ZWRT_BUILD_ID`/上游 tag 决定；`zwrt_sequence` 等沿用上游逻辑；`compat_version` 固定 `1.0`。
- 上游一旦原生支持 F7005MV3，我们停发自制镜像（或改为「追随 main 的测试包」），切换到官方 release + 官方 OTA。

### 4.6 OTA 与签名（两条路）

- **默认（推荐先用）**：不碰签名。镜像里内嵌的是上游 `package/zte/zte-core/files/usr/share/zte-ota/keys/release-current.pub`，官方 `gh-pages/ota/latest.json`（`Heroicus/ZWRT-G100S-17N3`）只有 G100 的两个 board 条目 → 设备上 `zte-ota check` 显示无更新；升级用 Web 上传 `.bin` 或 `sysupgrade`。
  - 标准 NAND/UBI 的 `sysupgrade`（`platform.sh` → `nand_do_upgrade`，`CI_KERNPART=kernel`、`CI_UBIPART=ubi`）按 `supported_devices` + `compat_version` + fwtool 元数据校验，**不校验 OTA 清单签名**（签名只在 `zte-ota` 客户端链路里）。
  - 但注意 `zte-ota` 的 board/拓扑守卫仍是必须补的（补丁 04/06），否则 `zte-ota status`/任何 OTA 入口会报 unsupported board。
- **完整自有 OTA（Phase 4 可选）**：
  1. 生成自己的 usign 密钥对（`tools/g100s-17n3/ota_signing.py` 同格式）；私钥进 Actions Secret / 离线保存，**绝不进仓库**。
  2. 补丁里把 `package/zte/zte-core/files/usr/share/zte-ota/keys/release-current.pub` 换成自己的公钥（或用构建期 `files/` overlay 注入，不写进补丁）。
  3. 发布时 `gen-multi-ota-manifest.py`（已含 f7005mv3 BoardSpec）生成 `latest.json`，用私钥签 `latest.json.sig`；托管到本仓库 `gh-pages`（URL 形如 `https://<user>.github.io/<repo>/ota/latest.json`）。
  4. 镜像默认 `DEFAULT_MANIFEST_URL`（`zte-ota/src/config.rs:19`）或 UCI `/etc/config/zte_ota` 的 `custom_manifest_url` 指向我们的 URL（前者要改代码 → 补丁；后者可出厂 `uci-defaults` 写入或用户手动设置）。
  5. 结果：`zte-ota check/download/verify/apply --keep-config` 完整可用，`release_sequence` 由我们递增。
- **注意**：换公钥意味着你的设备只信任你的 OTA 通道（上游官方签名不再适用）；与上游合入后的官方 OTA 是互斥的两套信任根。等上游合入后换回官方公钥 + 官方清单即可。

### 4.7 首次从原厂刷入（实机路线，参考社区已验证方法）

参考：`traceless/zte133-flash`（bootweb 5 分区方案、2026-12 实机验证）、`vhu231/ZWRT-F7005MV3`（一键备份 + 两阶段刷机 + bootweb 救砖）。FerroOS 的 F7005MV3 分区与它们**完全一致**（kernel 16M @0x700000 + ubi 233M @0x1700000，5 个 mtd 节点）。

1. **备份（必须先做）**：开 telnet（移动版 webFac：`CMCCAdmin / aDm8H%MdA`，或已固化 `root/Zte521`）→ 备份 mtd1..mtd11 / `parameter tags`（MAC/SN/LOID/光校准） / U-Boot env（`0x280000`，128 KiB，小端 CRC32 + `key=value\0`）。
2. **写 bootweb + 改 U-Boot env**（一次性，窗口期）：
   - bootweb 写入 `others` 尾部 `0x4C0000`（256 KiB；U-Boot 无 `nand erase.part`，用 `nand erase 0x4c0000 0x40000` + `nand write`）；
   - env 改成四段 `bootcmd`：`bootweb` → `nand read 0x88000000 0x700000 0x1000000; bootm 0x88000000`（正式内核） → 过渡 initramfs → 原厂 `zxboot`；
   - 原厂 U-Boot 不支持 `||`，只用 `;`；`bootm ... serve` 前必须重新 `nand read`。
3. **刷入（二选一）**：
   - **bootweb 网页**：上电按 Reset 3s → `192.168.9.1` → 上传标准 `sysupgrade.bin`（CONTROL `BOARD=zte_f7005mv3`、FIT kernel ≤16 MiB、root squashfs；bootweb 对裸 squashfs 会在内存中流式生成 `rootfs.ubi`；写入顺序 rootfs.ubi → kernel）。
   - **TFTP/内存启动 initramfs**：`...-initramfs.itb` 到 RAM → SSH 后 `ubidetach -m 4; ubiformat /dev/mtd4 -y && sysupgrade -n /tmp/sysupgrade.bin`。
4. **验证清单**：`cat /tmp/sysinfo/board_name` = `zte,f7005mv3`；`/proc/mtd` 5 节点；`/api/capabilities` 显示 PON=1 / Wi-Fi=0 / FTTR=0 / USB=1 / 1×2.5G+3×1G；PON O5（GN28L97B 校准、OMCI、PPPoE）；RTL8221B 2500M 协商；LAN2-4；USB3/USB2；LED；`zte-ota status` 不再 unknown；90s 失联回滚。
5. **救砖**：bootweb（Reset）→ TTL + TFTP initramfs → 编程器（最后手段）。

**兼容性判断**：FerroOS 的 `sysupgrade.bin` 是 `sysupgrade-tar + append-metadata`（与 OpenWrt/ZWRT 同源）→ bootweb 的 4 成员（CONTROL/kernel/dtb/root）结构、`BOARD` 字段都能对上；**需实机确认**的点：bootweb 对 FerroOS 包 `fwtool` 元数据里 `supported_devices`（`zte,f7005mv3` + `zte,zxhn-f7005mv3`）及重复项的容忍度（traceless 的 bootweb 已容忍完全相同的重复项）。

### 4.8 风险与缓解

| 风险 | 影响 | 缓解 |
| --- | --- | --- |
| 刷写窗口期变砖（env 写错 / 擦掉 ubi） | 设备失联 | 先全量备份；bootweb + TTL/TFTP 双保险；照已验证脚本操作，不手写 env |
| 133s 安全启动链 / 原厂 U-Boot 行为 | 自定义内核不启动 | 社区（ZWRT/bootweb）已实测 `bootm` FIT @0x700000；保留原厂 u-boot 分区不写；U-Boot 指纹校验脚本先跑 |
| PON 校准/OMCI/光口在 F7005MV3 上未端到端验证 | O5 注册/业务不稳定 | 用实机 + 现网 OLT 测；对照 `zte-pon-core`/`ponctl` 的 F7005MV3 分支和校准读法；保留原厂参数区 |
| 上游发版极快（2026-12-30 一天 v6.2.3/v6.2.4/v6.3.0/v6.3.1） | 补丁冲突、构建排队 | 只追 release tag；补丁小且分散；`--3way`；冲突即停开 issue；必要时跳过中间版本只编 latest |
| 上游随时合入 F7005MV3（issue #8） | 我们的补丁重复/冲突 | 上游合入后停用补丁，改消费官方 release + 官方 OTA；提前把补丁整理成可 PR 的形态 |
| 改内嵌 OTA 公钥 | 与官方签名体系分叉 | 默认不换；要做自有 OTA 时单独密钥、单独线路，README 明示 |
| Actions 成本/时长 | 每次 1–2h | 公开仓库免费；ccache；只编单 target；上游 runner 340min 上限内 |

---

## 5. 里程碑与工作量（估）

| 阶段 | 内容 | 产出 | 时间 |
| --- | --- | --- | --- |
| 0 | 实机摸底（不改机）：`/proc/capability/portinfo`、`/proc/mtd`、U-Boot 版本/env、`cat /model`、备份 | 一份硬件/分区/备份记录 | 0.5d |
| 1 | 建仓库 + 9 个补丁（先只做 01/02/08 让 CI 能编）+ 本地/CI 构建 `zte_f7005mv3` | 第一个 `sysupgrade.bin` + `-initramfs.itb` | 0.5–1d 代码 + 1 次冷编 |
| 2 | 补 03–07（HAL/OTA/migrate/snapshot/manifest）+ `cargo test` 通过 | 完整补丁栈 + 单测 | 1d |
| 3 | 实机：bootweb/initramfs → 刷入 → PON/2.5G/USB/LED/OTA 守卫验证 | 实测报告 / 问题清单 | 1–2d（依赖机器与线路） |
| 4 | 自动化 `sync-and-build` workflow + release（+ 可选自有 OTA 签名） | 上游发版 → 自动出包 | 0.5–1d |
| 5 | 上游 PR（把补丁整理成 `port/f7005mv3` 分支） | PR / issue #8 跟进 | 0.5d |

总计：**约 3–5 个工作日**能拿到 v1（不含上游评审时间）。

---

## 5.1 Phase 1 实施记录（2026-12-31）

已完成（本仓库）：

| 补丁 | 内容 |
| --- | --- |
| `patches/0001-configs-add-ferroos-f7005mv3.defconfig-for-ZTE-ZXHN-.patch` | 新增 `configs/ferroos-f7005mv3.defconfig`（以 f7015tv3 为模板；选中 `DEVICE_zte_f7005mv3`；保留 USB core/storage/uas；去掉 LuCI/Wi-Fi/FTTR；版本 URL 指向 FerroOS） |
| `patches/0002-zte-image-finish-F7005MV3-profile-compat-1.0-wired-o.patch` | `pon-onus.mk` 的 `Device/zte_f7005mv3`：`DEVICE_COMPAT_VERSION := 1.0` + message；`filter-out zte-fttrd zte-wifi7-runtime`；加 `kmod-i2c-gpio uboot-envtools $(FERRO_IPSEC_PACKAGES)`；保留 USB 存储包 |
| `patches/0003-ci-add-zte-f7005mv3-target-to-the-multi-platform-bui.patch` | `build-matrix.yml`：新增 `zte-f7005mv3` CATALOG 条目（`in-tree-zte`，profile `zte_f7005mv3`）、并入 `zte` 预设、补 `targets` 描述 |

外加：

- `.github/workflows/sync-and-build.yml`：轮询上游 stable release → 浅克隆该 tag → `git apply --3way patches/*.patch` → 上游同款 in-tree ZTE 构建 → 发 Release `f7005mv3-<tag>`（资产：`-sysupgrade.bin`、`-initramfs.itb`、`SHA256SUMS.txt`、`build-meta.json`、补丁快照 tarball）。
- `scripts/validate-patches.sh`：本地对指定上游 tag 做补丁应用验证。
- `README.md`：使用说明 + GitHub Releases 当 OTA 通道的可行性结论。

已验证：补丁对上游 `v6.3.1`（`2d9282e1`）全部 `git apply --3way` 通过（`scripts/validate-patches.sh v6.3.1`）。
未验证：真实 `make defconfig` / 全量编译（需 GitHub Actions 或带完整 OpenWrt 构建依赖的机器）。

### 5.2 Phase 2 实施记录（2026-12-31，代码侧全部完成）

| 补丁 | 内容 | 验证 |
| --- | --- | --- |
| `0004` | `zte-hal`：`BOARD_F7005MV3`（vid 5；flash 256/233/16；`kernel_offset 0x0070_0000`；`ubi_offset 0x0170_0000`；`compat 1.0`；`paramtag "parameter tags"`；GN28L97；`QUAD_PORT_2P5G_PORTS`；`has_usb2/usb3 = true`；thermal 500–1200）；`ALL_BOARDS` 注册；单测 | `cargo test -p zte-hal` 12/12 |
| `0005` | `zte-ota`：`normalize_board`（3 个别名）、`board_display_label`、拓扑分支（`ko==0x700000 && uo==0x1700000 && u.size==0x0e900000 → 1.0`）、跨板/兼容性单测（含 F7015 布局不得满足 F7005、F7005TV3 互拒、transit 拒绝） | `cargo test -p zte-ota` 74/74 |
| `0006` | `ferro-apid`：`BoardCapabilities::detect` 匹配分支、`f7005mv3()`（`ubi_mib 233`、`has_usb true`、USB-WAN D-22 保守 `smac0_free_probe_pending`）、`capability_rev_u16=22`、`live_hw/system.rs` 型号名、`ferro_vault.rs` ZX NPU 白名单；单测覆盖检测/JSON/TruthSnapshot/OTA apply 守卫（202 vs 409） | 新增用例通过；其余同基线 |
| `0007` | `ferro-migrate`：`F7005MV3_BOARDS`、`is_f7005mv3_board()`、`is_ferro_onu_board()`；`early.rs` 识别 `0x0e900000` → `1.0`（修掉会落到 `has_any_ubi → 2.0` 的误判）；迁移单测 `suite_f7005mv3_wired_only_fresh_and_idempotent` | `cargo test -p ferro-migrate` 40/40 |
| `0008` | `tools/multi-board/gen-multi-ota-manifest.py`：`zte,f7005mv3` BoardSpec（community、single_ubi_no_rescue、compat 1.0）+ 两条别名 | unittest 8/8 + 合成镜像 manifest 校验通过 |
| `0009` | docs：`README-FERROOS.md`、`docs/SUPPORTED_DEVICES.md` 增加 F7005MV3（19→20 款）；新增 `docs/F7005MV3_INSTALL_ZH.md`（分区、备份、ZWRT→FerroOS、原厂 bootweb/env、验证、救砖、无 TTL 建议） | `git diff --check` 干净 |

补丁应用验证：
- 对 `v6.3.1`：`scripts/validate-patches.sh v6.3.1` → 9/9 `git apply --3way` 通过；
- 对 `main`：`git am -3 patches/*.patch` → 9/9 无冲突（16 files changed, 1051 insertions(+), 11 deletions(-)）。

已知与本次无关的沙箱测试噪声：`ferro-apid` 的 7 个 `app_store::proxy` 用例在干净 v6.3.1 上同样失败
（环境相关）；`infra::tx` 的 1 个用例在全量并发下偶发超时，单跑通过。

---

## 6. 还没定/需要实机确认的点

1. F7005MV3 的 U-Boot 是否对 FIT 内核做签名/CRC 强校验（社区 bootweb/ZWRT 做法暗示无，但需实机确认）。
2. bootweb 对 FerroOS `sysupgrade.bin` 的 `fwtool` 元数据（`supported_devices` 两条 + `board` 名）是否直接接受（最坏情况走 initramfs + `sysupgrade -n`）。
3. F7005MV3 实机 PON 注册（XG-PON O5）、GN28L97B 校准读取、OMCI 在 FerroOS `zte-pon-core` 下的表现。
4. USB3/USB2 在 FerroOS 内核下是否需要额外 `kmod`/供电 GPIO 修正（DTS 已使能 usb2、usb3 继承 dtsi）。
5. `has_usb=true` 下 `ferro-apid`/`ferro_vault`/前端门控是否还有硬编码假设（照 F7015TV3 的 wired-only 路径改 `has_usb` 即可，但需测）。
6. 上游是否愿意直接收编（issue #8 的「TTL 实机配合」——用户的机器正好能提供）。
7. 是否需要自有 OTA（决定要不要换公钥/自建清单）。

---

## 附录 A：关键事实来源

- `Heroicus/FerroOS` @ `dbaf257`（2026-12-31）：`target/linux/zte/image/pon-onus.mk`、`target/linux/zte/files/arch/arm64/boot/dts/zte/zx279133-zte-f7005mv3.dts`、`configs/ferroos-f7015tv3.defconfig`、`package/zte/zte-rs/crates/{zte-hal,zte-ota,ferro-apid,ferro-migrate}`、`tools/multi-board/gen-multi-ota-manifest.py`、`.github/workflows/build-matrix.yml`、`docs/SUPPORTED_DEVICES.md`、`docs/INSTALL_GUIDE_ZH.md`
- `Heroicus/FerroOS` issue #8（2026-12-29）与维护者回复（2026-12-30）
- `Heroicus/ZWRT-G100S-17N3` `gh-pages/ota/latest.json`（官方 OTA 清单仅 `zte,g100p-17n6` / `zte,g100s-17n3`）
- `fxfall/ZWRT`（`zte_f7005mv3` 上游）、`traceless/zte133-flash`（F7005MV3 bootweb/分区/实操细节）、`vhu231/ZWRT-F7005MV3`（一键备份/刷机/env 细节）
- `Heroicus/FerroOS` releases：v6.3.1（2026-12-30T23:09Z）、v6.3.0、v6.2.4、v6.2.3、v6.2.2
