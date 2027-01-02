<div align="center">

# FerroOS · ZTE ZXHN F7005MV3 移植

**面向中国移动 ZTE ZXHN F7005MV3（ZX279133）的 FerroOS 社区移植**  
以「上游 release + 补丁栈」的方式持续跟随 [Heroicus/FerroOS](https://github.com/Heroicus/FerroOS) 自动构建固件。

[![Upstream](https://img.shields.io/badge/upstream-Heroicus%2FFerroOS-0759c7)](https://github.com/Heroicus/FerroOS)
[![Platform](https://img.shields.io/badge/platform-ZX279133%20%C2%B7%20F7005MV3-087d72)](#-适用机型与严禁互刷)
[![Status](https://img.shields.io/badge/status-WIP%20%C2%B7%20community%20preview-f59e0b)](#-当前进度)
[![License](https://img.shields.io/badge/license-GPL--2.0--only-536175)](https://github.com/Heroicus/FerroOS/blob/main/COPYING)
[![Build](https://img.shields.io/badge/build-GitHub%20Actions-2088ff)](https://github.com/qqwqtzd/FerroOS-F7005MV3/actions/workflows/sync-and-build.yml)

[硬件规格](docs/F7005MV3_HARDWARE_ZH.md) · [温度与散热](docs/THERMAL_ZH.md) · [方案与调研](PLAN.md) · [上游 PR 草稿](docs/UPSTREAM_PR.md) · [Releases](https://github.com/qqwqtzd/FerroOS-F7005MV3/releases) · [上游 issue #8](https://github.com/Heroicus/FerroOS/issues/8)

</div>

---

## 目录

- [当前进度](#-当前进度)
- [适用机型与严禁互刷](#-适用机型与严禁互刷)
- [下载与刷机](#-下载与刷机)
- [补丁栈概览](#-补丁栈概览)
- [OTA 在线升级](#-ota-在线升级)
- [自动构建与本地验证](#-自动构建与本地验证)
- [仓库结构](#-仓库结构)
- [参与开发](#-参与开发)
- [文档索引](#-文档索引)
- [致谢与参考](#-致谢与参考)
- [License 与免责声明](#license-与免责声明)

## 当前进度

> [!NOTE]
> **开发中（WIP）· 社区编译尝鲜版**：实机已能刷入并运行，但固件仍有不少已知问题，桌面端在持续修复。
> **不建议作为主力生产固件**，刷机前请先读[刷机边界](#-适用机型与严禁互刷)并做好全分区备份。

| 项 | 状态 |
| --- | --- |
| 上游基线 | `v7.0.3`（FerroOS 6.6.0，commit `ecbe40b2`）；补丁栈 **46 个**，`scripts/validate-patches.sh v7.0.3` 重放通过 |
| 最新 release | `f7005mv3-v7.0.3`（build `68849d8b6115df8aebc3861a652bfb815ca0fd7f`，2027-01-02；OTA `release_sequence=703`；签名清单 + 滚动 `ota` 通道） |
| 实机 OTA 升级 | ✅ v7.0.2（40 补丁）→ v7.0.3（44 补丁）`--keep-config` OTA 已验证（2027-01-02，`/etc/zwrt_build` 一致，8 条静态租约 / 14 条 onlink 路由 / `198.19.0.0/16` 路由 / ADH + DNS 配置全部保留） |
| 实机刷入（bootweb，5 分区布局） | ✅ 已验证（2026-12-31） |
| Web / SSH / 首次设密码（shadow 工具） | ✅ 已验证（v7 重写后的新 Web UI） |
| PON 校准（GN28L97B） | ✅ `calib_status=applied`；O5 注册 / OMCI / PPPoE（IPv4+IPv6）/ DDM 已在实机验证 |
| 纯有线 UI（隐藏 Wi‑Fi / FTTR） | ✅ 0013 / 0014 / 0022 / 0027 / 0029 已按 v7 新模块重新落位；`/api/capabilities` 返回无 Wi‑Fi / 无 FTTR |
| 固件更新（Web 上传 / 在线 OTA / sysupgrade） | ✅ 0016 / 0017 / 0024 已并入；0041 起 OTA 以 `build_id` 判重（修掉 tag 版本号与固件内部 `zwrt_version` 错位导致的「永远提示有更新」）；0016–0044 已随 v7.0.3 构建生效（OTA 检查 `update_available=false`） |
| 网络 / 硬件卸载 | ✅ NPU 硬件 NAT 卸载（`offload_summary error=0`、ZCAM 5120/5120）、SQM-NPU autorate 1250M/60M、双核 IRQ 隔离（`packet_steering=0`） |
| 散热 / 频率 | ✅ 无风扇默认 `schedutil 500–1000 MHz`（0035 / 0038 + 0042 修掉旧标记遗留的 `performance/688128` 设备）；thermal trips 75/82/88/100 ℃ |
| 电源管理 | ✅ 0044：LAN EEE / 2.5G→1G 降速开机自动对账（修复「配置为关但 lan1 EEE 实际开启」与降速重启丢失） |
| LAN 2.5G / USB 3.0+2.0 / LED | ✅ 面板灯光开关已验证（0021/0023），USB LED 触发器已加载（0020）；2.5G / USB 存储等硬件项待接线复验 |
| 自动构建 | ✅ cron `23 */6 * * *` 自动跟随上游最新 stable（不 pin tag）；冲突在编译前停止并指明补丁文件 |

> 说明：`f7005mv3-v7.0.3` 构建（`68849d8`，44 补丁，含 0041–0044）已发布并完成实机 `--keep-config` OTA 验证；`0045`/`0046` 已合入 `main`，需下一次强制重建（`force=true`）或上游新 tag 构建后进入固件。
> 最新改动见 `git log --oneline -20`；问题反馈请开 [GitHub Issue](https://github.com/qqwqtzd/FerroOS-F7005MV3/issues)。

## 适用机型与严禁互刷

> [!WARNING]
> 本仓库镜像**仅适用于中国移动 ZTE ZXHN F7005MV3（HW V3.0，`vid=5`，`compatible = "zte,f7005mv3", "zte,zx279133"`）**：
> ZX279133（2×Cortex‑A53 @1.2 GHz）· 512 MiB DDR3 · 256 MiB SPI‑NAND（SkyHigh ML02G300WHI00）·
> 1×2.5G RTL8221B + 3×1G · XG‑PON 非对称 GN28L97B（`i2c-pon` / `0x51`）· USB 3.0 + USB 2.0 · 无 Wi‑Fi / 无 FTTR / 无 POTS / 无 SFP。
>
> **严禁与其它任何 ZX279133 机型互刷**：`F7005TV3`、`F7015TV3`、`G100S-17N3`、`G100P-17N3-256M`、`G100P-17N6`、
> `G7715V5`、`G7615*`、`F7615UV3B`、`F7715TV3`、`SR1010`、`SG350H` 等；**电信 / 联通版 F7005MV3 或其它运营商的“同型号”也未经确认，不要刷**。
>
> 5 个 MTD 分区：`u-boot` 3 MiB @`0x0` · `others` 2 MiB @`0x300000` · `parameter tags` 2 MiB @`0x500000` ·
> `kernel` 16 MiB @`0x700000` · `ubi` 233 MiB（`0x0e900000`）@`0x1700000`。
> 完整硬件清单、原厂 / FerroOS 分区对照、刷前自检命令与逐机型互刷对照表见
> **[docs/F7005MV3_HARDWARE_ZH.md](docs/F7005MV3_HARDWARE_ZH.md)**。

## 下载与刷机

- **最新镜像**：[Releases](https://github.com/qqwqtzd/FerroOS-F7005MV3/releases) —— 滚动通道 `ota` 里的 `.bin` 永远是最新构建；`f7005mv3-*` 是带版本号的 release。
- **文件名**：`ferroos-zte-zx279133-zte_f7005mv3-squashfs-sysupgrade.bin`（sha256 见 release 的 `SHA256SUMS.txt` 或 `ota` 通道的 `latest.json`）。
- **三种刷法**（全程不需要 TTL、不需要拆机）：
  1. 已在 FerroOS / ZWRT：`sysupgrade …-squashfs-sysupgrade.bin`（保留配置）或 `sysupgrade -n`（清空重配）；
  2. **bootweb**：上电按住 Reset 3 秒 → 电脑设 `192.168.9.2/24` → `http://192.168.9.1` 上传 `.bin`；
  3. 刷完访问 `http://192.168.1.1/`（首次进设置向导，自动跳 `/ferro/`）。
- **首次从原厂刷入**（原厂 → bootweb + U‑Boot env）：见上游 `docs/F7005MV3_INSTALL_ZH.md`（补丁 0009 打入）与 [docs/F7005MV3_HARDWARE_ZH.md](docs/F7005MV3_HARDWARE_ZH.md)。
- **救砖**：bootweb（Reset 3 秒 → `192.168.9.1`）重刷，或 bootweb「内存启动」`…-initramfs.itb`。

## 补丁栈概览

| 范围 | 主题 |
| --- | --- |
| `0001–0003` | 板级接线：`configs/ferroos-f7005mv3.defconfig`、`Device/zte_f7005mv3`、build‑matrix `zte-f7005mv3` target |
| `0004–0008` | 运行时识别：`zte-hal`、`zte-ota`、`ferro-apid`、`ferro-migrate`、OTA manifest BoardSpec |
| `0009–0013` | 文档、shadow 密码工具、PON 校准接受 GN28L97、DTS（`mdio0` pinctrl + LOS LED）、纯有线 UI |
| `0014–0034` | 实机反馈修复：向导 / 网络 / 固件更新（OTA、sysupgrade、UBI 安全加固）/ LED / 界面文案 / 审计与 PON / DTS OPP 与热保护 / VFAT·exFAT |
| `0035` | 无风扇 F7005MV3 默认 `schedutil 500–1000 MHz`（`ferro-migrate` R12 一次性迁移 + 设置向导对齐）；不改 PVT 温度换算，见 [docs/THERMAL_ZH.md](docs/THERMAL_ZH.md) |
| `0036` | 黑匣子哨兵修复（5s 采样 gap 阈值、IPsec 统计表头/多算法解析、ZCAM sync error 导出）；F7005MV3 隐藏「接入认证」并对其 API 返回 404，WAN 丢包哨兵标「不适用」 |
| `0037` | F7005MV3 去掉不用的 PPTP / SIP / H.323 NAT ALG helper（`DEVICE_PACKAGES` 的 `-pkg` 排除），启动不再刷 `pptp conntrack helper is scheduled for removal`；保留 FTP helper |
| `0038` | 设置向导按板守卫 G100 低延迟守护：纯有线 F7005MV3 不再启用 `g100s-lowlat`/不再下发 `zte-lowlat` AQL，向导/体检文案按板区分（schedutil 500–1000 MHz 无 g100s-lowlat）；`reconcile_r10` 收敛存量设备上被误启用的守护进程；R12 迁移补齐旧向导 `688128` 最低频；`throttle_temp_c` 85→75 与 DTS trip0 对齐 |
| `0039` | DNS 查询日志查看器：内网服务 → DNS 设置新增「DNS 查询日志」卡片（`/api/services/dns/querylog*`），读 dnsmasq `logqueries` 内存日志，按客户端/域名过滤、统计、一键开关与清空、导出 JSON；不写 flash |
| `0040` | DNS 查询日志内置 24 小时保留：ferro-apid 后台每 30 分钟按时间戳把 `/tmp/dnsmasq-query.log` 裁到最近 24h（原地重写不换 inode、处理跨年月份回绕、64 MiB 兜底），不再依赖 cron；前端去掉「Top 域名」提示行 |
| `0041` | OTA 构建判重：`zte-ota` 在 `update_available` / `download` / `apply` 三处把「`build_id` 与当前运行构建相同」判为已是最新并拒绝重复刷写。修复上游 tag 版本号（如 `v7.0.2`）与固件内部 `zwrt_version`（`6.6.0`）不一致时永久提示「有更新」/可重刷同一构建的问题 |
| `0042` | `ferro-migrate` R12 补丁：6.3.1 旧版 R12 已写 `f7005_schedutil_default=1` 标记却未迁移的 `performance/688128/1200000` 存量设备（升级 v7.0.2 后仍锁 1.2 GHz）会被识别并一次性迁移到 `schedutil/500000/1000000`；新增 `f7005_schedutil_default_v2` 标记保证只修一次，不覆盖后续用户选择 |
| `0043` | 杂项清理：设置向导 CPU 限频告警文案去掉「无线调度」（纯有线板）；`ferro-migrate::find_pon_netdev` 删除重复 `/sys/class/net/pon0` 分支；`BOARD_F7005MV3.upstream_i2c_addr=0x50` 与 `capability_rev_u16` 补注释说明（A0h 基址 / 追加式板枚举，非 `board_vid`） |
| `0044` | 省电策略开机对账：`ferro_power_save` 的 LAN EEE / 2.5G→1G 降速此前只在配置变更时下发（`eee_changed`/`cap_changed`）→ 重启后 PHY 回到默认（EEE 开、2.5G 广告），出现「配置关但 lan1 EEE 实际开」与降速设置丢失；新增 `reconcile_lan_power_save_on_boot()` 在 `ferro-apid` 启动时按已存策略对账（仅在现状不一致时调 ethtool） |
| `0045` | pkg-restore 死锁修复：升级后用户安装的 ADH 包随 overlay 被清理，而 dnsmasq `no-resolv` + 唯一上游 `127.0.0.1#5353`（ADH）使系统解析器无法解析仓库域名 → `ferro-pkg-restore` 卡在 `waiting_wan/dns_unresolved` 无法自动重装 ADH；新增回退：系统解析失败时直接读 `/tmp/resolv.conf.ppp`、`/tmp/resolv.conf.d/resolv.conf.auto` 的非回环 nameserver 做 UDP DNS A 查询，NTP hotplug 同时重试 `waiting_wan` 状态 |
| `0046` | dnsmasq 上游健康守护：新 `ferro-ops dns-fallback` 定期探测主上游 ADH `127.0.0.1:5353`（真实 UDP DNS A 查询）；连续 2 次失败才把 WAN 下发 DNS（`/tmp/resolv.conf.ppp`、`/tmp/resolv.conf.d/resolv.conf.auto`）原地写入 `/tmp/ferro-dns-upstreams.servers` 并让 dnsmasq SIGHUP 重读，连续 2 次成功恢复后立即清空回退列表；主上游正常时文件无 `server=` 条目，运营商 DNS 完全不参与解析。新增 init 脚本 `ferro-dns-fallback`（START=18，设置 `dhcp.@dnsmasq[0].serversfile` 并在 S19 dnsmasq 启动前创建文件供 procd jail 挂载） |

> 每条补丁的根因与验证写在 `patches/*.patch` 的提交正文里，`git log --oneline` 可看全貌。
> 补丁基于上游 tag `v7.0.3` 用 `git format-patch` 生成，`scripts/validate-patches.sh` 负责重放验证。
> 2027-01-02 已从 v7.0.2 基线 rebase 到 v7.0.3（v7.0.3 重写 Web UI 并内置 `lib/caps.js` 能力门控，0013/0016/0022/0027/0029/0036/0039 的前端改动已按 v7.0.3 新模块重新落位，已被上游覆盖的 hunk 丢弃）。

## OTA 在线升级

`zte-ota` 默认走本仓库的 GitHub Releases 通道，国内走 gh-proxy 镜像：

- **清单**：`https://github.com/qqwqtzd/FerroOS-F7005MV3/releases/download/ota/latest.json`（+ `.sig`）
- **镜像**：`mirror_mode 'proxy'`、`mirror_prefix 'https://gh-proxy.com/'`
  （候选顺序：gh-proxy → ota.heroicus.cn → v6.gh-proxy → hk.gh-proxy → 直连）
- **签名**：usign Ed25519；公钥 `ota/release-current.pub`（指纹 `14c87e468acc0f5f`）打进镜像，私钥只存 GitHub Actions secret `OTA_USIGN_SECRET`
- **规则**：`release_sequence = major*100 + minor*10 + patch`（6.3.1 → 631）；`build_id` 与镜像 `/etc/zwrt_build` 一致（= 触发 workflow 时的 `github.sha`）
- **构建身份**：`build_id` 是权威标识（补丁 `0041` 之后 `zte-ota` 先比 `build_id`，相同即判已是最新）。上游 tag 与固件内部 `zwrt_version` 可能不同（如 `v7.0.2` 镜像内是 `6.6.0`，同一 commit `bb51fbce` 被连打了 v6.6.0/v7.0.0/v7.0.1/v7.0.2 四个 tag）：`build-meta.json` 同时记录 `upstream_tag` 与 `firmware_version`，不一致时 workflow 会打 warning
- **设备端**：系统设置 → 常规与固件 → 检查更新；或命令行：

```sh
zte-ota check --force
zte-ota download && zte-ota verify && zte-ota apply --keep-config

# 手工验签清单
usign -V -p ota/release-current.pub -m latest.json -x latest.json.sig
```

> 换公钥后镜像只信任本仓库的清单（与上游官方 OTA 解耦）；上游合入后用 `OTA_ENABLED=false` 重编即可回到官方通道。

## 自动构建与本地验证

Workflow：[`.github/workflows/sync-and-build.yml`](.github/workflows/sync-and-build.yml)（cron `23 */6 * * *` + 手动 `workflow_dispatch`）

1. 取 Heroicus/FerroOS 最新 stable release（或指定 `upstream_tag`）；
2. 浅克隆该 tag → `git apply --3way patches/*.patch`（冲突即停，不编译）；
3. 用上游同款 in‑tree ZTE 流程编译 `zte_f7005mv3`（OpenWrt 25.12 + Linux 7.3 + Rust + Go + Node）；
4. `OTA_ENABLED=true` 时签 `latest.json` / `.sig` 并更新滚动 `ota` release → 发布 `f7005mv3-<tag>` release。

```sh
# 手动触发（force=true 重编同版本；skip_build=true 只验证补丁）
gh workflow run sync-and-build.yml -R qqwqtzd/FerroOS-F7005MV3 --ref main \
  -f upstream_tag=v7.0.3 -f force=true -f skip_build=false

# 本地验证补丁能干净应用到上游 tag
sh scripts/validate-patches.sh v7.0.3

# 相关 Rust 测试（离线、零外部 crate）
cd upstream/package/zte/zte-rs && cargo test --offline --locked \
  -p zte-hal -p zte-ota -p ferro-migrate
```

## 仓库结构

```text
patches/            46 个 git-format-patch 补丁（基于上游 v7.0.3）
scripts/            validate-patches.sh（补丁重放验证）· ota_keygen.py（OTA 密钥生成）
ota/                release-current.pub（OTA 公钥，指纹 14c87e468acc0f5f）
.github/workflows/  sync-and-build.yml（跟随上游构建 + OTA 发布）
docs/               F7005MV3_HARDWARE_ZH.md（硬件 / 互刷边界）· THERMAL_ZH.md（PVT 温度与散热）· UPSTREAM_PR.md · DESKTOP_AGENT_HANDOFF.md
PLAN.md             可行性研究 / 缺口清单 / 刷机路线 / OTA 方案
```

本仓库**不存上游代码**：每次构建都以「上游 release tag + 补丁栈」现场生成。

## 参与开发

- 改动走**分支 + PR**（`fix/xxx`、`docs/xxx`），不直接推 `main`；不 force‑push 已发布分支。
- commit 使用 GitHub 身份（`qqwqtzd <4132061+qqwqtzd@users.noreply.github.com>`）与 Conventional Commits
  （如 `fix(pon): …`），正文写根因与验证。
- 改补丁后必须 `sh scripts/validate-patches.sh v7.0.3` 通过，并跑相关 Rust / Python 测试。
- 不提交任何 secret、私钥、真实 SN / MAC / LOID；Issue / PR 里的日志先脱敏。
- 上游 PR：fork [Heroicus/FerroOS](https://github.com/Heroicus/FerroOS)，从 `v7.0.3` 建 `port/f7005mv3`，
  `git am -3 patches/*.patch`，引用 [issue #8](https://github.com/Heroicus/FerroOS/issues/8)（详见 [docs/UPSTREAM_PR.md](docs/UPSTREAM_PR.md)）。

## 文档索引

| 文档 | 内容 |
| --- | --- |
| [docs/F7005MV3_HARDWARE_ZH.md](docs/F7005MV3_HARDWARE_ZH.md) | 硬件规格、原厂 / FerroOS 分区对照、刷前自检、逐机型互刷对照 |
| [docs/THERMAL_ZH.md](docs/THERMAL_ZH.md) | PVT 温度公式核对、原厂对照、thermal trips 与默认 schedutil 策略 |
| [docs/UPSTREAM_PR.md](docs/UPSTREAM_PR.md) | 上游 PR 草稿与实机验证 checklist |
| [docs/DESKTOP_AGENT_HANDOFF.md](docs/DESKTOP_AGENT_HANDOFF.md) | 交接给桌面 agent 的提示词与工作流 |
| [PLAN.md](PLAN.md) | 可行性研究、缺口清单、刷机路线、OTA 方案 |
| 上游 `docs/F7005MV3_INSTALL_ZH.md` | 刷机步骤（由补丁 0009 打入上游树） |

## 致谢与参考

- [Heroicus/FerroOS](https://github.com/Heroicus/FerroOS) —— 上游固件与补丁基线（README 风格与 3‑File board port 规范参考）
- [fxfall/ZWRT](https://github.com/fxfall/ZWRT) —— ZX279133 平台驱动 / DTS 上游（F7005MV3 DTS 来源）
- [traceless/zte133-flash](https://github.com/traceless/zte133-flash)、[vhu231/ZWRT-F7005MV3](https://github.com/vhu231/ZWRT-F7005MV3) —— F7005MV3 免拆刷机 / bootweb / 备份流程
- [OpenWrt](https://openwrt.org/)、[ImmortalWrt](https://github.com/immortalwrt/immortalwrt) —— 构建系统与软件源

## License 与免责声明

- 补丁与文档：**GPL‑2.0‑only**（与上游一致；补丁头带 SPDX）。
- 本项目与中兴通讯、中国移动及任何运营商无关；仅用于你自有或获授权的设备。
- 刷机有变砖风险（尤其误写 `u-boot` / `parameter tags`），请先全分区备份；本项目不承担任何损失。
