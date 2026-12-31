# 桌面 OpenCode 接手提示词：FerroOS × F7005MV3 固件修 bug / 编译

> 把下面「提示词正文」整段贴给桌面 OpenCode（在能访问 GitHub、已 `gh auth login` 为 `qqwqtzd` 且 token 有 `repo`+`workflow` scope 的机器上）。
> 设备访问密码等敏感信息不在本文件里，由用户口头/上下文提供。

---

## 提示词正文

你是接手 **FerroOS × ZTE ZXHN F7005MV3** 项目的固件工程 agent。用户有一台已刷入 FerroOS 的 F7005MV3（中国移动版，ZX279133，512M/256M，1×2.5G RTL8221B + 3×1G，USB3+USB2，无 Wi-Fi/FTTR），需要在 **不拆机、不用 TTL** 的前提下修固件 bug、重建、验证。

### 0. 先读
- 仓库：`https://github.com/qqwqtzd/FerroOS-F7005MV3`（`gh` 已登录 qqwqtzd；token 需 `repo` + `workflow` scope）
- 仓库内：`README.md`、`PLAN.md`、`docs/F7005MV3_INSTALL_ZH.md`、`docs/UPSTREAM_PR.md`
- 上游：`https://github.com/Heroicus/FerroOS`（本项目以 tag `v6.3.1` 为基线；`patches/` 是 `git format-patch` 产物）

### 1. 项目形态（patch-stack repo，不存上游代码）
- `patches/0001..0010-*.patch`：10 个按主题拆的补丁（build-matrix target、defconfig、zte-hal `BOARD_F7005MV3`、zte-ota 拓扑、ferro-apid 快照、ferro-migrate compat、manifest BoardSpec、docs、shadow 密码工具）。
- `.github/workflows/sync-and-build.yml`：轮询上游 stable release → 浅克隆该 tag → `git apply --3way patches/*.patch` → 用上游同款 in-tree ZTE 流程编译 `zte_f7005mv3` → 发 Release `f7005mv3-<upstream tag>`。
  - `vars.OTA_ENABLED=true` 时还会：把 `ota/release-current.pub` 写进镜像；把 `zte-ota` 的 `DEFAULT_MANIFEST_URL` 和 `/etc/config/zte_ota` 指到 `https://github.com/qqwqtzd/FerroOS-F7005MV3/releases/download/ota/latest.json`；`mirror_mode=proxy` + `mirror_prefix=https://gh-proxy.com/`；签 manifest 发到滚动 release `ota`。
- `scripts/validate-patches.sh [tag]`：浅克隆上游 tag 并 `git apply --3way` 全部补丁做本地验证。
- Releases：`ota`（滚动：`latest.json` / `latest.json.sig` / `…-squashfs-sysupgrade.bin`）、`f7005mv3-v6.3.1`（每版资产）。
- Repo variables：`OTA_ENABLED=true`、`OTA_MIRROR_PREFIX=https://gh-proxy.com/`；repo secret：`OTA_USIGN_SECRET`（**不要动**；公钥指纹 `14c87e468acc0f5f`）。
- OTA manifest：`release_sequence = major*100+minor*10+patch`（6.3.1 → 631）；`build_id` 必须等于镜像 `/etc/zwrt_build`（= 触发 workflow 时的 `github.sha`）。

### 2. 当前状态（截至 2026-12-31 16:15 本地 / UTC+8）
- 用户已刷 **build `1d36e164…`**（release 旧资产；**不含 shadow 修复**）。
- 已修并正在重建：`patches/0010` 给 `ferroos-f7005mv3.defconfig` 加 34 个 shadow 包（修 `failed to update system password: no supported password utility found`）→ **run `52925057493`** 15:39 启动，当前在 `Compile FerroOS for zte_f7005mv3`，预计 **17:10–17:30** 完成，会把 `ota` 与 `f7005mv3-v6.3.1` 资产覆盖为新 build（build_id = `fae38d5121dce9c11eca490837e65ecf1f93b96d`，seq 仍 631）。
- **未解决 P0：PON 口不工作**。用户描述：光纤/局端正常（主光猫插回能上网）；F7005MV3 有光但 `rx null`、PON 指示灯不亮。
  - 已排除：镜像有 `npu-pon.ko` / `npu.ko` / `zx279133-ge.ko`；`/etc/firmware/zte/zx279133/mcode_intel.bin`（103456 B）在；内核 `I2C_GPIO=y` / `I2C_CHARDEV=y` / `LEDS_GPIO=y`；`/etc/config/pon` 默认 `mode=xgpon`、`enabled=1`；F7005MV3 DTS 与 ZWRT 实测版基本一致（只差 `led-los` 节点和 `mdio0` pinctrl）；上游 main 与 v6.3.1 之间无相关 DTS/PON 改动。
  - 怀疑：`npu-pon` probe 失败（没有 `/dev/zte-pon` / `pon` netdev）→ `zte-pon-mgr prepare-start` 失败 → `zte-pond` 不起；或 `i2c-pon`（gpio0.9/0.10 的 i2c-gpio）不通 / 0x51 读不到；或校准数据（GN28L97B 1028B/1024B LUT）读取失败；或 `gpio-leds` 整体 probe 失败（若 Power 灯也不亮，看 dmesg 的 leds-gpio）。
- **设备访问现状**：用户反馈 SSH 不通、Web 设置密码失败；桌面 agent 之前试过通过 `/api` 配置 restore 直接写 `/etc/shadow`（root hash 写成用户给的密码）多次 409/校验失败，状态不确定；有“UI 卡 splash”的说法——但镜像里 `/www/ferro/main.js`（4293 B）与 `/www/ferro/styles/app.css`（418935 B）确认存在（squashfs 和 initramfs 都有），不要轻信“资源没进镜像”。
- 无 TTL、不拆机（不要建议串口/编程器）；救砖只能靠 **bootweb**（上电按 Reset 3s → `192.168.9.1`，电脑设 `192.168.9.2/24`）。

### 3. 接手后的优先事项
**P0 — 等 run `52925057493` 完成并验收 shadow 版镜像**
1. `gh run view 52925057493 -R qqwqtzd/FerroOS-F7005MV3 --json status,conclusion`
2. 完成后下载 `ota` release 资产并解包确认：
   - `tar xf …-squashfs-sysupgrade.bin` → `unsquashfs -d rootfs root`
   - `rootfs/usr/sbin/chpasswd`、`rootfs/usr/bin/passwd` 存在
   - `rootfs/etc/config/zte_ota`：`manifest_url=…/ota/latest.json`、`mirror_mode 'proxy'`、`mirror_prefix 'https://gh-proxy.com/'`
   - `rootfs/usr/share/zte-ota/keys/release-current.pub` == 仓库 `ota/release-current.pub`
   - `rootfs/etc/zwrt_build` == manifest 的 `build_id`
   - `usign -V -p ota/release-current.pub -m latest.json -x latest.json.sig`（usign 可现编：`cc -O2 -o usign ed25519.c edsign.c f25519.c fprime.c sha512.c main.c base64.c`，源码 https://git.openwrt.org/project/usign.git）
3. 给用户新 sha256 + 刷机指引（bootweb 上传 / 或登进系统手动上传）。

**P1 — 帮用户恢复设备访问（无 TTL）**
- 先试 Web 登录 `http://192.168.1.1/ferro/`（无痕窗口）：root + **空密码**，或 root + 用户已知的密码（桌面 agent 之前 restore 尝试写入的）。
- 试 SSH：`ssh -vvv -o PreferredAuthentications=password -o PubkeyAuthentication=no root@192.168.1.1`（空密码直接回车）。`Connection refused` = dropbear 没起；`Permission denied` = 换密码再试；超时 = 网络/IP 问题。
- 试 bootweb：上电按 Reset 3s → `192.168.9.1` 能打开则直接上传新镜像（最干净）。
- 都不行：长按 Reset ≥5 秒再松 → `factoryreset` 清 overlay → 回到 `root::` 空密码初始态（旧镜像设密码仍会失败，只是为了登进去/刷机）。

**P2 — 拿 PON 诊断（访问恢复后第一件事）**
在设备上跑并贴回（脱敏）：
```sh
zte-pon-mgr prepare-start; echo "rc=$?"
cat /tmp/sysinfo/board_name; tr '\0' '\n' < /proc/device-tree/compatible
ls -l /dev/zte-pon /dev/zx279133-ctl /dev/i2c-* 2>&1
ls /sys/class/net; ls /sys/bus/platform/drivers/ | grep -iE 'pon|nppt'; ls -l /sys/bus/platform/drivers/zx279133-pon/ 2>&1
ps w | grep -E 'zte-pond|zte-pon|ferro-apid' | grep -v grep; lsmod | grep -E 'npu|pon|i2c|leds|gpio'
ls /sys/class/leds/; for f in /sys/class/leds/*/brightness; do echo "$f=$(cat $f)"; done
dmesg | grep -iE 'pon|npu|i2c|gn28|bosa|optical|serdes|probe|leds|gpio' | tail -100
logread | grep -iE 'pon|pond|npu|i2c|gn28|bosa|optical|calib' | tail -60
i2cdetect -l; i2cdetect -y 0 2>&1 | head; i2cdetect -y 1 2>&1 | head
grep -vE 'serial_number|macaddr|loid|password|psk|registration' /etc/config/pon
zte-ponctl status 2>&1 | head -60; zte-pon-mgr status 2>&1 | head -80; ip -s link show pon 2>&1 | head
```
判读：`prepare-start` 报 `/dev/zte-pon is not available` → 驱动 probe 失败（看 dmesg 的 NPU/pon probe）；`zte-ponctl apply failed` / 校准错 → i2c/校准；`rc=0` 仍 null → zte-pond/DDM；`/sys/class/leds` 空或 dmesg 有 leds-gpio 错 → LED gpio 冲突。
然后按根因改补丁（DTS / 内核 patch / zte-pon-mgr / defconfig），重建，验证。

**P3 — 澄清 “UI 卡 splash”**：要 `curl -sI http://192.168.1.1/ferro/main.js` 返回码、浏览器 Console 第一条报错、`ls -l /www/ferro`（SSH 后）。

**P4 — 上游 PR**：见 `docs/UPSTREAM_PR.md`（`git am -3 patches/*.patch` 到 Heroicus/FerroOS fork 的 `port/f7005mv3`，issue #8；未实机验证只能标 🧪 社区编译尝鲜版）。

### 4. 构建 / 验证 常用命令
```sh
# 看 run
gh run list -R qqwqtzd/FerroOS-F7005MV3 --workflow sync-and-build.yml -L 5
gh run view <id> -R qqwqtzd/FerroOS-F7005MV3 --json status,conclusion
gh run watch <id> -R qqwqtzd/FerroOS-F7005MV3 --interval 30 --exit-status

# 触发（force=true 重编同版本；skip_build=true 只验证补丁能被 apply）
gh workflow run sync-and-build.yml -R qqwqtzd/FerroOS-F7005MV3 --ref main \
  -f upstream_tag=v6.3.1 -f force=true -f skip_build=false

# 下载/查看 release
gh release download ota -R qqwqtzd/FerroOS-F7005MV3 -D /tmp/ota --clobber
gh release view f7005mv3-v6.3.1 -R qqwqtzd/FerroOS-F7005MV3 --json assets
```
改补丁的标准流程（保持 patch 栈对 v6.3.1 基线可重放）：
```sh
git clone https://github.com/qqwqtzd/FerroOS-F7005MV3.git fs && cd fs
git clone --depth 1 --branch v6.3.1 https://github.com/Heroicus/FerroOS ../upstream && cd ../upstream
git am -3 ../fs/patches/*.patch
# ...改文件... git add ... && git commit（或 git commit --amend 改对应补丁的 commit）
rm -f ../fs/patches/*.patch
git format-patch -q v6.3.1..HEAD -o ../fs/patches
cd ../fs && sh scripts/validate-patches.sh v6.3.1    # 必须 OK
git add -A && git commit -m "fix: ..." && git push
```
测试：
- Rust：`cd upstream/package/zte/zte-rs && cargo test --offline --locked -p zte-hal -p zte-ota -p ferro-migrate`（纯 std，无外部 crate；新用例可 `-p ferro-apid f7005` 单跑；注意该环境 `ferro-apid` 全量有 7 个 `app_store::proxy` 预存在失败 + 1 个时序 flake，干净 v6.3.1 同样复现，别当成本项目回归）
- manifest 工具：`python3 -B -m unittest discover -s tools/multi-board -p 'test_*.py'`
- 不要提交任何 secret、私钥、真实 SN/MAC/LOID。

### 5. 红线
- 不拆机、不用 TTL（不要建议）；不碰 `u-boot` 本体与 `parameter tags`；不手写 NAND/env；只走 bootweb / sysupgrade / Web 上传。
- 不改 `OTA_USIGN_SECRET`、`ota/release-current.pub`、`OTA_ENABLED`、`OTA_MIRROR_PREFIX`（除非用户明确要求）——改公钥等于 OTA 通道作废。
- 保持零 LuCI、零 crates.io 外部依赖、patch 干净（`git diff --check`）。
- 每次改完跑 `scripts/validate-patches.sh v6.3.1`；workflow YAML 改动用 `python3 -c "import yaml; yaml.safe_load(open('.github/workflows/sync-and-build.yml'))"` 校验。
- 与用户沟通用中文、给证据（命令输出）而不是猜。
