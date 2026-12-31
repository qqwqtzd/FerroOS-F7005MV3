# FerroOS-F7005MV3

让 **ZTE ZXHN F7005MV3**（ZX279133，中国移动 10G XG-PON 光猫）跟随
[Heroicus/FerroOS](https://github.com/Heroicus/FerroOS) 上游版本自动出固件的补丁栈 + CI 项目。

- 设计方案与调研：[PLAN.md](PLAN.md)
- 上游 issue：#8「申请适配 ZTE ZXHN F7005MV3」

> 本仓库**不存上游代码**：只放 `patches/`（`git format-patch` 产物）和一个
> GitHub Actions workflow。每次运行都以「上游 release tag + 补丁栈」现场构建。

## 当前状态（Phase 1 + Phase 2 完成，待实机验证）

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
| `0009` | docs（支持矩阵 / `docs/F7005MV3_INSTALL_ZH.md`） |
| workflow | `.github/workflows/sync-and-build.yml`（轮询上游 → 打补丁 → 编译 → Release） |

本地验证（2026-12-31）：
- 9 个补丁对上游 `v6.3.1` `git apply --3way` 通过；对 `main` `git am -3` 0 冲突（16 files, +1051/−11）。
- `cargo test`：`zte-hal` 12、`zte-ota` 74、`ferro-migrate` 40 全过；新增 f7005mv3 用例全过；
  `ferro-apid` 新增用例通过（全量跑在该沙箱里有 7 个 `app_store::proxy` 预存在失败 + 1 个时序
  flake，干净 v6.3.1 同样复现，与本补丁无关）。
- `python3 -m unittest discover -s tools/multi-board` 8/8 通过；合成的 `zte,f7005mv3` 镜像可生成并通过 manifest 校验。

未验证：真实 `make defconfig` / 全量编译（交给 GitHub Actions）；实机刷入（等硬件到货）。

## 目录

```text
patches/                     按功能拆分的 git-format-patch（基于上游 tag 生成）
scripts/validate-patches.sh  本地验证：浅克隆上游 tag 并 git apply --3way 全部补丁
.github/workflows/sync-and-build.yml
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

## OTA：GitHub Releases 能不能当通道？

**能，而且正是上游自己在用的模式**（官方 `ota/latest.json` 在 GitHub Pages，
`boards[*].url` 指向 GitHub Releases 资产）。想让 F7005MV3 走 OTA，需要：

1. **换签名根**：`zte-ota` 用镜像内嵌的 `/rom/usr/share/zte-ota/keys/release-current.pub`
   对 `{manifest}.sig` 做 usign 验签；上游公钥签不了我们的清单。需生成自己的 usign
   密钥对，公钥打进镜像（构建期替换该文件），私钥只放 GitHub Secrets / 离线。
2. **托管清单**：把 `latest.json` + `latest.json.sig` 放到一个固定的滚动 release
   （如 tag `ota`）里，清单 URL 即
   `https://github.com/<you>/<repo>/releases/download/ota/latest.json`
   （`zte-ota` 会自动去取 `.../latest.json.sig`；HTTPS 校验无域名白名单，curl 跟随
   302 到 `objects.githubusercontent.com` 没问题）。
3. **清单字段对齐**：`release_sequence` 必须大于设备 `/rom/etc/zwrt_sequence`
   （上游规则 `major*100+minor*10+patch`，6.3.1 → 631）；`build_id` 必须等于镜像里
   `/rom/etc/zwrt_build`（我们用 `ZWRT_BUILD_ID=${{ github.sha }}` 写入）；
   `boards["zte,f7005mv3"].compat_version = "1.0"`。
4. **设备端指向我们的清单**：改 `zte-ota/src/config.rs` 的 `DEFAULT_MANIFEST_URL`
   （补丁），或出厂 UCI `/etc/config/zte_ota` 写 `custom_manifest_url` + `mirror_mode 'custom'`。

这些属于 **Phase 2/4**（需要 `gen-multi-ota-manifest.py` 的 BoardSpec 补丁 + 密钥）。
**默认（Phase 1）不启用 OTA**：镜像内嵌上游公钥，官方清单没有 `zte,f7005mv3` 条目，
设备只会显示「无更新」；升级通过 Web 上传 `.bin` 或 `sysupgrade`（标准
`nand_do_upgrade` 路径不校验 OTA 清单签名）。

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
