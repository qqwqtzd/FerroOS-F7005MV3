# F7005MV3 PVT 温度读数与散热策略调研

日期：2026-01-01。适用：中国移动 ZTE ZXHN F7005MV3（ZX279133，`compatible = "zte,f7005mv3"`）。

## 结论（TL;DR）

- 温度链路：`drivers/hwmon/zx279133-pvt.c`（上游 `150-hwmon-zx279133-pvt.patch`）。
  `ttrim=8` 从 eFuse NVMEM 读出，每次温度转换前写入 `PVT_TRIM`（0x04）硬件校准寄存器；
  hwmon 与 `thermal_zone0` 同源（`HWMON_C_REGISTER_TZ`）。
- **不添加人为温度偏移**。原先「驱动偏高约 8°C」的依据是拿 A 机（cnjn 的 ZX279133 调试机，
  dmesg `raw=0x1df`）按本驱动公式算出的 60.6°C，去对 B 机（SR7410）原厂 `/proc/tempsensor`
  的 52–53°C——两台设备、两个 raw，不能互标；该假设撤回。
- 反向证据表明换算公式是原厂自己的：
  - 同 SoC 的 SK-D840N 原厂反编译设备树（`woodnaonly/zx279133-ponwrt-build`
    `decompiled/sk-d840n-stock.dts`）中的 `pvt@10e70000` 节点：
    `compatible = "zxic,zx-pvt-sensor-cln22ulp"`、`param-efuse-ttrim-bits = <0x88a 0x05>`、
    `coeff-multiple = <0xf4240>`、`param-calc-temperature = <0x64a1 0x17c34 0x4add 0x782a 0xcbbc>`。
    驱动使用的多项式与 mainline `drivers/net/phy/mxl-gpy.c` 的 PVT 温度公式一致：
    `T(mC) = -25761e-12·N^4 + 97332e-9·N^3 - 191650e-6·N^2 + 307620e-3·N - 52156`，
    `N` 为 10-bit raw，量程 `[-52156, 137961] mC`。
  - 原厂 F7015TV3（同 ZX279133、同 F7015 板系）在 35°C 机柜中用原厂固件读到 **74°C+**，
    甚至每隔几分钟重启，加风扇后降到约 52°C（zeruns 拆解，2024-06）。原厂 ZX279133 的正常
    工作区间本来就在 50–75°C 量级。
  - 本机 GN28L97 光模块 DDM 温度实测 54°C（另一台原厂 F7005MV3 空载 58.98°C）。
    光模块都 54°C，说明密封盒内环境温度已经很高；SoC 结温 60–64°C 与光模块读数自洽。
- 所以 **0–4°C 室温下空载 60–64°C 可能是真实读数**（密闭弱电箱/机身积热），不是换算 bug。
  若要最终坐实，唯一可靠方法是在**同一台机**上临时恢复原厂固件（已有整片备份），同一时刻记录
  原厂 `/proc/tempsensor` 与 dmesg 的 `Enabled with temp 0x...` raw，再决定是否加板级偏移。

## 为什么从备份里拿不到原厂温度公式

| 备份分区 | 实际情况 |
| --- | --- |
| `mtd7-kernel1.bin` / `mtd8-kernel2.bin` | 头部 `0x99999999 44444444 55555555 aaaaaaaa` 是 ZTE 加密容器；原厂串口日志有 `CBC decrypt OK!` / `sec mode!`，内核镜像 AES-CBC 加密，无法解出内建的 `zx_pvt_sensor_cln22ulp` 驱动 |
| `mtd12-rootfs1.bin` 等 | JFFS2（magic `0x1985`），已用自写解析器提取 1688 个文件 / 37 个 `.ko`；只有用户态读 `/proc/tempsensor` 的 `libpdtcmapi.so`、`libcommfun.so`，没有换算公式 |
| `mtd9-osgi1.bin` 等 | UBI 内嵌 squashfs（xz），本次未成功解包；原厂温度换算不在 OSGi 用户态 |
| `mtd3-parameter_tags.bin` | 只有 `bob_GN28L96_gpon.bin`（光模块校准）和 SN/MAC，无温度校准 |

## 已采取的措施

1. **热保护**（补丁 `0026`，已合入 main）：F7005MV3 DTS include
   `zx279133-zte-g100-thermal.dtsi`（trips 75/82/88/100°C：75°C→1100MHz、82°C→900MHz、
   88°C→688128/500MHz、100°C critical），并禁用 1300/1400MHz OPP（固定 Vcore 会掉压）。
   旧 build 上 `thermal_zone0` 只有 `No trip points found`，新 build 起生效。
2. **默认调频**（补丁 `0035`）：
   - `ferro-migrate` 新增 R12 reconciler：把 F7005MV3 未改动的旧默认
     `performance/500000/1200000` 一次性迁移到 `schedutil/500000/1000000`；
     用户自定义过的不覆盖；写一次 `f7005_schedutil_default=1` 标记，后续刷机不再改。
   - 设置向导的「一键优化」对 F7005MV3 也改为 `schedutil @ 1000 MHz`，其它板仍为
     `performance @ 1200 MHz`。
3. **不修改 PVT 驱动换算**；`1200 MHz` 仍可从 UI 手动选择（安全上限）。

## 实测与验证

设备端（旧 build `26df667`，补丁 0026/0035 之前）：

- `performance @ 1200 MHz` 空载：`temp1_input` 从开机 50.6°C 升到 2h15m 的 64.5°C（`raw≈500`），
  `in0_input=868 mV`，光模块 54°C。
- 临时切 `schedutil` + `max 1100000`：空闲降到 500M–1G，温度 62.8–63.6°C，基本不变；
  单核 100% busy 只涨约 0.7°C → 温度主要是盒内积热，不是 CPU 频率。
- `thermal_zone0`（soc-thermal）存在但没有 trip（`dmesg: No trip points found`）。

构建侧验证（本次改动）：

- `scripts/validate-patches.sh v6.3.1`：35 个补丁均可干净重放。
- `cargo test --offline -p ferro-migrate --lib`：41 passed（含 R12 新测试）。
- `cargo test --offline -p ferro-apid setup_wizard`：20 passed。
- 注：`cargo test -p ferro-apid` 全量高并发时约有 5 个依赖 `/tmp`/时序的旧测试互相干扰，
  单独运行均通过，与本改动无关。

构建产物验证（2027-01-01，run `53109781499`，`build_id=5f75a30`）：

- Release `f7005mv3-v6.3.1` 的 `SHA256SUMS.txt` 全部校验通过；镜像内 `/etc/zwrt_build`
  = `5f75a3070751e62da16bbe5b8ba6f612c2e29092`，补丁包 35 个。
- 从 FIT 提取的 `fdt-1`（`board.dtb`）：`soc-thermal` trips = 75000 / 82000 / 88000 / 100000，
  `cooling-maps` = (1,1) / (3,3) / (4,5)，`opp-1300000000` 与 `opp-1400000000` 均 `status=disabled`。
- `ota/latest.json`（`release_sequence=631`、`build_id=5f75a30`）用 `ota/release-current.pub`
  验签通过；其中 `zte,f7005mv3` 条目的 sha256 与下载的 sysupgrade 镜像一致。

## 后续可选项

- 如果实机新 build 在夏季仍稳定在 85–100°C 区间，可考虑：
  - 改善弱电箱通风 / 给外壳加散热；
  - 把 `schedutil` 上限再降到 900MHz（以性能换温度，实测收益很小）；
  - 确认原厂 `/proc/tempsensor` 与本驱动在同机同 raw 下的差异后，再在 DTS 增加板级温度偏移
    （目前没有可靠标定，故不加）。
- 光模块 DDM 温度是独立的第三方传感器，可作为判断机内温度的旁证。

## 参考

- SK-D840N 原厂设备树（PVT 系数）：
  <https://github.com/woodnaonly/zx279133-ponwrt-build/blob/main/decompiled/sk-d840n-stock.dts>
- mainline `mxl-gpy.c`（同多项式）：
  <https://github.com/torvalds/linux/blob/master/drivers/net/phy/mxl-gpy.c>
- F7015TV3 拆解（原厂 35°C 机柜 74°C+，加风扇 52°C）：
  <https://blog.zeruns.com/archives/797.html>
- F7005MV3 拆解（安全启动 CBC decrypt、分区、FIT）：
  <https://xiaozou123.cn/china-mobile-zte-f7005mv3-xgpon-ont-teardown/>
- F7005MV3 刷机与光模块 DDM（光模块 58.98°C）：
  <https://godsun.pro/blog/zte-f7005mv3-pon-npu-sqm.html>
- `cnjn/linux-mainline-zte-zxslc-sr1010`（PVT 驱动与 ttrim 校准）
- `MiohalationM/zteplus`（SR7410 `/proc/tempsensor` 52–53°C、SR7100 dmesg raw `0x1a1`）
