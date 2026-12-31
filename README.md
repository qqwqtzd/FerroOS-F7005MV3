# FerroOS-F7005MV3

让 **ZTE ZXHN F7005MV3**（ZX279133，中国移动 10G XG-PON 光猫）跟随
[Heroicus/FerroOS](https://github.com/Heroicus/FerroOS) 上游版本自动出固件的补丁栈 + CI 项目。

- 设计方案与调研：[PLAN.md](PLAN.md)
- **硬件规格与刷机边界（必读）**：[docs/F7005MV3_HARDWARE_ZH.md](docs/F7005MV3_HARDWARE_ZH.md)
- 上游 issue：#8「申请适配 ZTE ZXHN F7005MV3」

> 本仓库**不存上游代码**：只放 `patches/`（`git format-patch` 产物）和一个
> GitHub Actions workflow。每次运行都以「上游 release tag + 补丁栈」现场构建。

## 适用硬件与严禁互刷（务必先读）

> [!WARNING]
> 本仓库镜像**仅适用于中国移动 ZTE ZXHN F7005MV3（HW V3.0，`vid=5`，`compatible = "zte,f7005mv3", "zte,zx279133"`）**：
> ZX279133（2×Cortex-A53@1.2GHz）+ **512 MiB DDR3** + **256 MiB SPI-NAND**（SkyHigh ML02G300WHI00）、
> **1×2.5G RTL8221B + 3×1G**、**XG-PON 10G 非对称 GN28L97B**（`i2c-pon` / `0x51`；原厂 `parameter tags`
> 内 `bob_GN28L96_gpon.bin` 1028 B）、**USB 3.0 + USB 2.0**、9 颗 LED；**无 Wi‑Fi、无 FTTR、无 POTS、无 SFP**。
> 5 个 MTD 分区：`u-boot` 3 MiB @`0x0` / `others` 2 MiB @`0x300000` / `parameter tags` 2 MiB @`0x500000` /
> `kernel` 16 MiB @`0x700000` / `ubi` 233 MiB（`0x0e900000`）@`0x1700000`。
>
> **严禁互刷**：`F7005TV3`（电信版，16M kernel @`0x1700000` + 216M UBI @`0x2700000` + 4M param tags）、
> `F7015TV3`（16M @`0x900000` + 230M @`0x1900000` + 4M param tags）、`G100S-17N3` / `G100P-17N3-256M` /
> `G100P-17N6`（464M UBI @`0x2c00000`，带 Wi‑Fi 7 + FTTR）、`G7715V5`、`G7615*`、`F7615UV3B`、`F7715TV3`、
> `SR1010`、`SG350H` 等任何其它机型；**电信/联通版 F7005MV3 或其它运营商“同型号”也未经确认，不要刷**。
> 刷错会因分区/UBI 或光口/PHY 配置不同而无法启动、丢失光校准甚至变砖。
>
> 完整硬件清单、原厂/FerroOS 分区对照、刷前自检命令、逐机型互刷对照表见
> **[docs/F7005MV3_HARDWARE_ZH.md](docs/F7005MV3_HARDWARE_ZH.md)**；刷机步骤见
> `docs/F7005MV3_INSTALL_ZH.md`（由补丁 0009 打入上游）。

## 当前状态（实机已刷入验证；PON 修复与纯有线适配待新 build 复验）

| 补丁 | 内容 |
| --- | --- |
| `0001` | 新增 `configs/ferroos-f7005mv3.defconfig` |
| `0002` | `Device/zte_f7005mv3` 补全（compat 1.0、wired-only 包过滤、IPSec） |
| `0003` | `build-matrix.yml` 新增 `zte-f7005mv3` target |
| `0004` | `zte-hal` `BOARD_F7005MV3`（vid 5、UBI 233M @0x1700000、kernel 16M @0x700000、`QUAD_PORT_2P5G_PORTS`、USB3+USB2） |
| `0005` | `zte-ota` 拓扑/标签/`normalize_board` + 跨板守卫单测 |
| `0006` | `ferro-apid` `f7005mv3()` 能力快照 + `live_hw` 型号 + vault 白名单 + OTA apply 守卫单测 |
| `0007` | `ferro-migrate` `F7005MV3_BOARDS` + `0x0e900000 → compat 1.0` + 迁移测试 |
| `0008` | OTA manifest `BoardSpec` + 别名 |
| `0009` | docs（支持矩阵 / `docs/F7005MV3_INSTALL_ZH.md` 详细硬件与防误刷指南） |
| `0010` | defconfig 启用 34 个 shadow 密码包（修首次设置密码失败） |
| `0011` | Rust 校准程序接受 BOSA `GN28L97` 芯片 ID（修 PON 校准 `GN28L96 chip ID mismatch`） |
| `0012` | F7005MV3 DTS 补 `&mdio0` pinctrl 与红色 LOS LED（对齐 ZWRT 实测 DTB） |
| `0013` | 纯有线机型适配：配置向导与概览/硬件诊断/流控/节电/终端/FTTR 轮询隐藏 Wi‑Fi/FTTR 项 |
| `0014` | 配置向导：无 WAN 时 QoS 安全跳过、不再返回“无线满速配置”行、PPPoE 提示光口 WAN 未绑定 |
| `0015` | defconfig 编入 `kmod-nft-bridge`，消除启动 `nft_meta_bridge` modprobe 报错 |
| `0016` | 固件更新修复：OTA 检查不再跨网络下载持事务锁（修本地 Web 上传 409“已有在线 OTA 任务”）；在线 OTA 支持同版本重新构建（seq/version 相同、build_id 不同）；Web 本地上传 409 自动重试、预检失败可显式勾选“强制更新固件”（后端仍校验同机型 tar/kernel FIT/rootfs/分区上限，并需 `sysupgrade --test --force` 通过） |
| `0017` | F7005MV3 sysupgrade：ubiformat 重建 UBI 分区并创建静态 `rootfs` 卷（与 bootweb 布局一致），rootfs 写成功后再写 kernel，避免 stage2 删除运行中 UBI 卷/ubiblock 的风险 |
| `0018` | 宽带模式页：按板卡 `lan_ifnames` 过滤并拦截不存在的 `lan5`（F7005MV3 仅 lan1–lan4） |
| `0019` | `zte-pond`：未进入 O5 前状态由卡住的 `starting` 正确迁移为 `waiting_o5` |
| `0020` | defconfig 编入 `kmod-usb-ledtrig-usbport`，使 DTS 已定义的 USB1/USB2 状态灯（`green:usb1/usb2`）生效 |
| `0021` | F7005MV3 启用面板灯光开关：`ferro-led` 识别该板卡，`panel_led_supported=true`（Web 显示关灯开关，与 PON LED 协调） |
| `0022` | 纯有线界面收尾：总览隐藏 MLO 终端筛选、接口限速隐藏“按 SSID”页签/卡片并改名“按网口限速”、IPTV 文案去除无线措辞 |
| workflow | `.github/workflows/sync-and-build.yml`（轮询上游 → 打补丁 → 编译 → Release） |

本地验证（2027-01-01）：
- 22 个补丁对上游 `v6.3.1` `git apply --3way` 通过（`scripts/validate-patches.sh v6.3.1` → OK）。
- `cargo test`：`zte-hal` 12、`zte-ota` **76**、`ferro-migrate` 40、`zte-sqm-engine` 36、`zte-pon-omci` 47 全过；
  `ferro-apid` 的 `domains_ops::system` 19、`wan_mode` 7、`f7005mv3` 2、`setup_wizard` 20 用例通过
  （`ferro-apid` 全量在该环境仍有 7 个 `app_store::proxy` 预存在失败 + 2 个 snapshot 测试因 0014 文案变更的预存在失败，与本补丁无关）。
- 前端 `node package/zte/ferro-web/scripts/build.mjs` 构建通过（CI 构建步骤会重新生成 dist）。
- `python3 -m unittest discover -s tools/multi-board` 8/8 通过；`python3 -c "import yaml; yaml.safe_load(open('.github/workflows/sync-and-build.yml'))"` 通过。

实机状态（2027-01-01，中国移动 F7005MV3）：
- 已 bootweb 刷入 build `ac29a1d2…`（补丁 0001–0015）：5 分区、Web/SSH 正常；`calib_status=applied`（GN28L97）；
  `nft_meta_bridge` 已加载且启动无 modprobe 报错；纯有线向导无 Wi‑Fi 步骤、无 WAN 时 QoS 跳过且 `ok=true`。
- 待实机复验：补丁 0016（本地 Web 上传/强制更新/在线同版本重构建 OTA）、0017（sysupgrade 刷写后启动）、
  PON O5 注册/OMCI/PPPoE（光纤尚未接入）、lan1 2500M、USB 3.0/2.0 存储。

## 目录

```text
patches/                     按功能拆分的 git-format-patch（基于上游 tag 生成）
scripts/validate-patches.sh  本地验证：浅克隆上游 tag 并 git apply --3way 全部补丁
.github/workflows/sync-and-build.yml
docs/F7005MV3_HARDWARE_ZH.md 硬件规格 / 分区 / 刷机边界 / 严禁互刷机型对照（必读）
PLAN.md                      可行性研究 / 缺口清单 / 刷机路线 / OTA 方案
```

## 自动构建怎么工作

1. `cron: '23 */6 * * *'`（每 6 小时）或手动 `workflow_dispatch`。
2. 查 `Heroicus/FerroOS` 最新**非草稿、非预发布**的 release tag（也可手动指定）。
3. 若本仓库已有 `f7005mv3-<tag>` release → 跳过（`force=true` 可强制重建）。
4. `actions/checkout` 浅克隆上游该 tag 到 `upstream/`，逐个 `git apply --3way patches/*.patch`；
   任一补丁冲突 → 打印补丁名并**停止**（不编译半成品）。
5. 复用上游 `build-matrix.yml` 的 in-tree ZTE 构建步骤（OpenWrt 25.12 + Linux 7.3 +
   Rust workspace + Go bootstrap + ferro-web），编译 `zte_f7005mv3`。
6. 收集 `bin/targets/zte/zx279133/*f7005mv3*`（`-sysupgrade.bin`、`-initramfs.itb` 等）
   + `SHA256SUMS.txt` + `build-meta.json` + `f7005mv3-patches-*.tar.gz`，
   发布 Release `f7005mv3-<上游 tag>`（如 `f7005mv3-v6.3.1`）。

## 使用

本仓库已建在 <https://github.com/qqwqtzd/FerroOS-F7005MV3>：

- `main` 上已推送补丁栈提交（`patches/`、`README.md`、`PLAN.md`、`scripts/`）；
- workflow 提交（`.github/workflows/sync-and-build.yml`）需要 gh token 具备 `workflow`
  scope 才能推送：`gh auth refresh -h github.com -s workflow`（设备码授权）后
  `git push origin main`；
- 第一次跑：Actions → **Sync upstream FerroOS & build ZTE F7005MV3** → Run workflow：
  - `upstream_tag=v6.3.1`、`skip_build=true`：只验证补丁能否干净套上；
  - 再 `skip_build=false` 跑真编译（冷编约 1–2h，runner 时限 420 分钟）；
- 默认 `GITHUB_TOKEN` 的 `contents: write` 即可发 Release，无需额外 secret；
- 定时任务每 6 小时追最新 stable release；本仓库已有 `f7005mv3-<tag>` release 则跳过
  （`force=true` 强制重编）。

本地验证补丁（不需要 GitHub）：

```bash
sh scripts/validate-patches.sh v6.3.1
```

本地验证补丁（不需要 GitHub）：

```bash
sh scripts/validate-patches.sh v6.3.1
```

## 产物

| 文件 | 用途 |
| --- | --- |
| `ferroos-zte-zx279133-zte_f7005mv3-sysupgrade.bin` | 日常升级 / bootweb / sysupgrade（标准 NAND+UBI tar） |
| `ferroos-zte-zx279133-zte_f7005mv3-initramfs.itb` | RAM 启动（TFTP / bootweb 内存启动 / 过渡） |
| `*.manifest`、`SHA256SUMS.txt`、`build-meta.json` | 校验与溯源（含上游 tag、build id） |
| `f7005mv3-patches-vX.Y.Z.tar.gz` | 本次构建所用补丁快照 |

## OTA：GitHub Releases 通道（已接入，由 `vars.OTA_ENABLED` 控制）

`zte-ota` 官方就支持这种模式（官方清单在 GitHub Pages、固件资产在 GitHub Releases）。
本仓库 workflow 已内置**可选的自有 OTA 通道**：

| 组件 | 位置 |
| --- | --- |
| 公钥（打进镜像） | `ota/release-current.pub`（指纹 `14c87e468acc0f5f`） |
| 私钥 | GitHub Actions secret `OTA_USIGN_SECRET`（不在仓库里） |
| 开关 | 仓库 variable `OTA_ENABLED`（本仓库已设 `true`） |
| 滚动清单 release `ota` | `https://github.com/qqwqtzd/FerroOS-F7005MV3/releases/download/ota/latest.json` + `latest.json.sig` + `ferroos-zte-zx279133-zte_f7005mv3-sysupgrade.bin` |
| 密钥生成 | `scripts/ota_keygen.py`（usign，或 PyNaCl / cryptography 兜底） |

`OTA_ENABLED=true` 时 workflow 会：

1. 构建前把 `ota/release-current.pub` 拷进
   `package/zte/zte-core/files/usr/share/zte-ota/keys/release-current.pub`，并把
   `zte-ota/src/config.rs` 的 `DEFAULT_MANIFEST_URL` 改成上面的滚动清单 URL；
2. 构建后用 `tools/multi-board/gen-multi-ota-manifest.py --backend pynacl` 生成并签
   `latest.json` / `latest.json.sig`（`release_sequence = major*100+minor*10+patch`，
   6.3.1 → 631；`build_id = github.sha`，与镜像 `/rom/etc/zwrt_build` 一致）；
3. 把 `latest.json`、`latest.json.sig` 与 `.bin` 用 `--clobber` 覆盖到滚动 release `ota`。

**镜像加速（国内慢 → 走 gh-proxy）**：启用 OTA 时 workflow 会同时改
`/etc/config/zte_ota`（运行时优先于编译期默认！）和 `zte-ota/src/config.rs` 的编译期默认：

- `mirror_mode 'proxy'`、`mirror_prefix 'https://gh-proxy.com/'`（可用仓库 variable
  `OTA_MIRROR_PREFIX` 覆盖前缀）；
- `zte-ota` 的候选顺序：用户前缀（gh-proxy）→ 内置 `gh-proxy.com` / `v6.gh-proxy.com` /
  `hk.gh-proxy.com` / `ota.heroicus.cn` → 直连；清单 `latest.json`、`.sig` 和固件 `.bin`
  都会走代理；
- 走镜像不影响可信性：`latest.json` 仍用内嵌公钥做 usign 验签，固件校验 sha256。

关闭：`gh variable set OTA_ENABLED -R qqwqtzd/FerroOS-F7005MV3 --body false`（或删除该
variable）→ 镜像回到「内嵌上游公钥、手动升级」模式。

校验：

```bash
usign -V -p ota/release-current.pub -m latest.json -x latest.json.sig   # 已用真实 usign 实测通过
```

注意：
- 换公钥后镜像**只信任本仓库**的 OTA 清单（与上游官方签名解耦）；上游合入 F7005MV3
  后想回官方 OTA，关掉 `OTA_ENABLED` 重编即可。
- `zte-ota` 要求 `release_sequence` 大于设备 `/rom/etc/zwrt_sequence`（或相等且
  version + build_id 都一致）；抓取清单时自动取 `{url}.sig`。
- 设备端无需手工配置：`DEFAULT_MANIFEST_URL` 与内嵌公钥都在构建期改好了。
- 当前半成品：`OTA_ENABLED` 已设 `true`，但**已产出的 `f7005mv3-v6.3.1` 镜像不启用 OTA**
  （那一次构建用的是旧 workflow）；下一次构建（`force=true` 或上游新 tag）才会带自有 OTA 通道。

## 给上游提 PR

上游欢迎社区板型 PR（`CONTRIBUTING.md` 的 3-File board port recipe；现有
`f7015tv3 / g7715v5 / g7615-132` 都是社区尝鲜版）。要点：

- 用上游 fork，从 tag 建分支，`git am patches/*.patch`，推到 `port/f7005mv3`
  （`ci-quality.yml` 已监听 `port/*` 分支），开 PR 引用 issue #8。
- Phase 2 的补丁（HAL/OTA/migrate/snapshot/manifest/docs）必须一起交，否则
  设备上会显示 unknown board、OTA 报 unsupported。
- 上游红线：零 LuCI、零 crates.io 外部依赖、零明文凭据、未实机验证只能标
  「🧪 社区编译尝鲜版」；维护者对 issue #8 的回复要求真实机 + TTL 配合验证。
- **官方 release 是否带 F7005MV3 / 是否有官方 OTA**，取决于维护者的发布流程
  （目前 `build-istoreos-g100s.yml` 只编 G100 三款；`build-matrix.yml` 出的
  多平台包是「待离线签名」的草稿 release；gh-pages 的官方 `latest.json` 只含
  G100 两款）。所以「合入」≠「官方 release 自动带 F7005MV3」，后者需要维护者
  把该 target 加进其发布/签名清单。

## 安全提醒

- 首次刷机前**必须**全分区备份（`parameter tags` 里的 MAC/SN/LOID/光校准不能丢）。
- bootweb / U-Boot env 窗口期有变砖风险，先读 PLAN.md §4.7 与
  `traceless/zte133-flash`、`vhu231/ZWRT-F7005MV3` 的已验证流程；准备 TTL 串口。
- 本仓库与中兴、运营商无关；只用于你自有或获授权的设备。
