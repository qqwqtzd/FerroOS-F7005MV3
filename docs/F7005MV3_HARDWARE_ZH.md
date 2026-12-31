# ZTE ZXHN F7005MV3（中国移动版）硬件规格与刷机边界

> **适用范围：仅中国移动 ZTE ZXHN F7005MV3（HW V3.0，`vid=5`，`compatible = "zte,f7005mv3", "zte,zx279133"`）。**
> 本仓库构建的 `ferroos-zte-zx279133-zte_f7005mv3-*` 镜像**只适用于这一种硬件**。
>
> **严禁刷入**：`F7005TV3`、`F7015TV3`、`G100S-17N3`、`G100P-17N3-256M`、`G100P-17N6`、
> `G7715V5`、`G7615*`、`F7615UV3B`、`F7715TV3`、`SR1010`、`SG350H` 等任何其它机型；
> 也**不要刷其它运营商（电信/联通）的 F7005MV3 或所谓“通用 ZX279133 包”**，除非已逐项确认
> SoC、分区布局、光模块、板级 `compatible/vid` 与本机完全一致。刷错会因分区/UBI 布局或
> 光口/PHY 配置不同而无法启动、丢失光校准甚至变砖。本流程不要求 TTL/拆机，但刷坏后只能靠
> bootweb（`192.168.9.1`）救回。

## 1. 一眼识别本机（刷前自检，任一项不符就停手）

```sh
cat /tmp/sysinfo/board_name            # 必须是 zte,f7005mv3（或原厂 zte,zxhn-f7005mv3）
tr '\0' '\n' < /proc/device-tree/compatible
# 期望：zte,f7005mv3 / zte,zxhn-f7005mv3 / zte,zx279133（首项为 zte,f7005mv3）
cat /proc/mtd                          # FerroOS/ZWRT 布局必须是 5 个节点（见 §3）
ls /sys/class/net                      # 只有 pon / lan1..lan4 / br-lan 等；没有 wlan*/phy*-ap/fttr0
i2cdetect -l                           # i2c-0  i2c  i2c-pon
```

- 光模块：`/dev/i2c-0` 上 `0x51` 应答；`page 0xff` 的 `0x80..0x86` 读数为 `GN28L97`
  （BOSA 型号 Semtech **GN28L97B**，属 GN28L96/97 同族 1028 B 二进制校准格式）。
- 前面板 9 颗 LED、1×2.5G + 3×1G 网口、USB 3.0 + USB 2.0、无 Wi-Fi / 无 FTTR / 无 POTS / 无 SFP。
- **如果 `compatible` 不是 `zte,f7005mv3`（例如 `zte,f7005tv3`、`zte,f7015tv3`、`zte,g100*`），
  或者 `/proc/mtd` 不是 5 个节点，或者有 Wi-Fi/FTTR 硬件：立刻停止，不要刷本镜像。**

## 2. 硬件清单（以实机诊断 + 上游 DTS + 原厂 issue #8 为准）

| 部件 | 规格 | 说明 / 实测证据 |
| --- | --- | --- |
| SoC | ZTE ZXIC **ZX279133**，2× Cortex-A53（ARM64），最高 1200 MHz | 含 NPU/PPU 硬件转发、BTTL SEC 硬件加解密；NPU 固件 `mcode_intel.bin`（103,456 B，v0x10001.0x1）在 `/etc/firmware/zte/zx279133/` |
| 内存 | **512 MiB DDR3**（上游 DTS `memory@80000000` 512M；issue #8：Zentel A3T4GF40BBF-HP） | `MemTotal` 约 471 MiB 可用 |
| 闪存 | **256 MiB SPI-NAND**，SkyHigh **ML02G300WHI00**，128 KiB 擦除块，SPI 50 MHz | 挂 `&spifc`；原厂 256M 整片，`/proc/mtd` 见 §3 |
| 上联光口 | **XG-PON 10G 非对称**（GPON 家族），BOSA：**Semtech GN28L97B** | 光模块管理 I2C：`i2c-gpio` 节点 `i2c-pon`（`/dev/i2c-0`），SCL=gpio0.9、SDA=gpio0.10（开漏），7-bit 地址 `0x51`；激光 TX 关断脚 `txp-gpios = <&gpio2 2 GPIO_ACTIVE_LOW>`（拉低发光）；SerDes/XG-PON MAC 见 `&pon_port`（中断 GIC_SPI 6） |
| 光校准数据 | 原厂 `parameter tags`（mtd2）JFFS2 内 `bob_GN28L96_gpon.bin`：**1028 B**（1024 B 载荷 + IEEE CRC32-LE 尾） | A0h 标签 `ZTE_XGPON1ASY`、Part Number `GN28L97`；整定写入 854 字节（Pages 0x82–0x86、A2h、Page 0x81/0x80/0x00，0x81:0x88=0x6a、0x81:0x8d=0x01）。**此分区只读，绝不可擦除** |
| 以太网 | **lan1：1× 2.5GbE** Realtek **RTL8221B-VB-CG**（MDIO0 C45 地址 1，复位 gpio0.8 低有效，2500base-x 经 UNI SerDes/XPCS0）<br>**lan2..lan4：3× 1GbE** 内置 ZTE GE PHY（MDIO0 地址 0xb/0xc/0xd，SMAC1..3 直连 GE 口） | `mdio0` pinctrl 用 `mdio0_pins`（p2-10/p2-11）；启动日志可见 `RTL8221B-VB-CG 2.5Gbps PHY 14f01000.mdio:01` |
| USB | **1× USB 3.0 Host**（`usb@15010000`）+ **1× USB 2.0 Host**（`usb@15008000`） | 无内置 Hub；USB 存储/挂载待实机功能验证 |
| Wi-Fi | **无**（无射频、无天线、无 MT7996/MT7993 或任何 Wi-Fi 芯片） | 能力快照 `has_wifi=false`；FerroOS 向导/菜单/概览/硬件诊断/流控 AQL/节电 Wi‑Fi 休眠等均自动隐藏或跳过 |
| FTTR / POTS | **无 FTTR 从光猫**（无 ZX279201 / UX3326S 伴随芯片）、**无 POTS/FXS**、**无 SFP/SFP+ 光口** | `has_fttr=false`、`has_sfp_combo=false`、`has_fxs=false`；`/sys/class/net` 无 `fttr0` |
| 前面板 LED（9 颗，均低有效） | Power：`green:power` gpio2.6（上电默认亮）<br>PON：`green:pon` gpio3.14（由 `zte-pond` 驱动：LOS 灭 / 未注册闪烁 / O5 常亮）<br>LOS 光信号：`red:los` gpio4.0<br>LAN1..4：`green:lan1..4` gpio4.2/4.3/4.4/4.5（2.5G 口对应 LAN1）<br>USB1：`green:usb1` gpio2.5，USB2：`green:usb2` gpio0.6 | 补丁 0012 补齐了 `red:los` 与 `mdio0` pinctrl，使 DTB 与 ZWRT 实测版一致 |
| 按键 | Reset：gpio0.4（低有效，`KEY_RESTART`，60 ms 去抖） | 上电按住 3–4 秒进 bootweb（`192.168.9.1`）；系统内长按 ≥5 秒清 overlay |
| 板级标识 | 型号 `ZTE ZXHN F7005MV3`，HW `V3.0`，`vid=5`（中国移动），`compatible = "zte,f7005mv3", "zte,zx279133"` | `/api/capabilities`：`board_id=f7005mv3`、`has_pon=true`、`has_usb=true`、端口 5 个（`pon` + `lan1` 2500M + `lan2..lan4` 1000M） |

## 3. 分区布局（256 MiB SPI-NAND）

FerroOS / ZWRT / ImmortalWrt 统一的 **5 分区布局**（`/proc/mtd` 只有 5 行）：

| MTD | 偏移 | 大小 | 名称 | 属性 / 内容 |
| --- | --- | --- | --- | --- |
| mtd0 | `0x00000000` | 3 MiB | `u-boot` | 只读。原厂 133s 安全启动 U-Boot；env 位于 `0x280000`（128 KiB）。**绝不擦写** |
| mtd1 | `0x00300000` | 2 MiB | `others` | 只读。原厂启动元数据；尾部 `0x4C0000`（256 KiB）放 bootweb 救砖程序 |
| mtd2 | `0x00500000` | 2 MiB | `parameter tags` | 只读。原厂唯一 MAC/SN/LOID 与光校准表（JFFS2）。**绝不擦写** |
| mtd3 | `0x00700000` | 16 MiB | `kernel` | 读写。FerroOS FIT 内核 + 内置 DTB（`gzip` + `fit`） |
| mtd4 | `0x01700000` | 233 MiB（`0x0e900000`） | `ubi` | 读写。`ubi0:rootfs`（squashfs）+ `ubi0:rootfs_data`（overlay） |

- 原厂布局在 `0x00700000..0x10000000` 区间分为 `wlan(2M)+usercfg(8M)+middle(6M)+kernel1(40M)+kernel2(40M)+osgi1(50M)+osgi2(50M)+plugin_data(53M)`；前 7 MiB（`u-boot` / `others` / `parameter tags`）与 FerroOS 完全相同，且 `parameter tags` 只有 **2 MiB**（F7005TV3/F7015TV3/G100 均为 4 MiB）。
- 原厂 `bootcmd=zxboot`；要让新内核从 `0x700000` 启动，必须由社区免拆脚本改写 U-Boot env 为
  `bootweb → kernel @0x700000 (FIT) → 过渡 initramfs → 原厂 zxboot` 回退链（详见
  `docs/F7005MV3_INSTALL_ZH.md` / `traceless/zte133-flash` / `vhu231/ZWRT-F7005MV3`）。
- `parameter tags` 中：tag 256 = MAC；tag 512 = 12 位真 GPON SN（如 `ZTEGxxxxxxxx`，格式为 4 位厂商 + 8 位十六进制）；
  tag 2176/2177 为 RCOM 占位值，不应当作真实 SN 使用；光校准文件见 §2。
- 镜像元数据：`CONTROL` 为 `BOARD=zte_f7005mv3`；`DEVICE_COMPAT_VERSION=1.0`；
  `flash_topology=single_ubi_no_rescue`（无 rescue 分区、无自动双槽回滚）；只接受本仓库构建的
  `ferroos-zte-zx279133-zte_f7005mv3-squashfs-sysupgrade.bin`（或 `-initramfs.itb`）。

## 4. 严禁互刷机型对照（刷前必看）

| 机型 | `compatible` / 运营商 | 关键差异 | 结论 |
| --- | --- | --- | --- |
| **ZTE ZXHN F7005MV3（中国移动，HW V3.0，vid=5）** | `zte,f7005mv3`（别名 `zte,zxhn-f7005mv3`） | 本仓库目标：param tags 2 M @0x500000；kernel 16 M @0x700000；UBI 233 M @0x1700000；GN28L97B XG-PON | ✅ 唯一适用 |
| F7005MV3 电信版 / 联通版 / 其它批次 | 常见不同 `vid` / 板级 DTS / 光模块或校准文件不同 | 未验证；可能改动 LED/PHY/光模块/BOSA/分区 | ❌ **不要刷**（先实机比对 §1 全部项） |
| ZTE ZXHN **F7005TV3**（中国电信，vid=4） | `zte,f7005tv3` / `zte,zxhn-f7005tv3` | param tags **4 M**；kernel 16 M @0x1700000；UBI 216 M @0x2700000；10G-EPON GN28L97 | ❌ 严禁互刷 |
| ZTE ZXHN **F7015TV3** | `zte,f7015tv3` / `zte,zxhn-f7015tv3` | param tags **4 M**；kernel 16 M @0x900000；UBI 230 M @0x1900000 | ❌ 严禁互刷 |
| ZTE **G100S-17N3 / G100P-17N3-256M / G100P-17N6** | `zte,g100s-17n3` / `zte,g100p-17n3-256m` / `zte,g100p-17n6` | kernel @0x1c00000 + UBI 464 M @0x2c00000；MT7993 Wi-Fi 7；ZX279201+UX3326 FTTR | ❌ 严禁互刷 |
| `G7715V5 / F7615UV3B / F7715TV3 / G7615* / SR1010 / SG350H / D849N` 等其它 ZX279133 板 | 各异 | DTS/分区/光口/PHY/Wi‑Fi/FTTR 均不同 | ❌ 严禁互刷 |

> 本仓库镜像内 `zte-ota` / `sysupgrade` 还会按 `board` 与 `compat_version=1.0` 做跨板守卫；
> 但**不要依赖守卫**：刷机前先核对 §1 的 5 项。

## 5. 实机验证记录（2026-12-31）

- 已刷入 build `fae38d5121dce9c11eca490837e65ecf1f93b96d`（补丁 0001–0010，含 shadow 密码工具修复）：
  bootweb 刷机成功、5 分区正常、Web 首次登录与设置密码正常、LAN/RTL8221B 正常。
- PON 实机诊断：`npu-pon` 驱动 probe 正常（`/dev/zte-pon`、`pon` netdev、`zte-pond` 运行）、
  `i2c-0` 可访问 BOSA `0x51`；但 Rust 校准程序把芯片 ID 写死为 `GN28L96`，而本机光模块
  `page 0xff:0x80..0x86` 报告 `GN28L97`，导致 `calib_status=failed`、DDM 全 0、LOS=1、光口不注册。
  → 已在补丁 0011 修复（接受 `GN28L97`），补丁 0012 补齐 DTS `mdio0` pinctrl 与红色 LOS 灯，
  补丁 0013 完成纯有线机型的向导/模块适配；新 build 的 PON O5 注册待实机复验。
- 尚待实机逐项验证：XG-PON O5 注册 / OMCI / PPPoE、lan1 2500M 协商、USB 3.0/2.0 存储、LED 全亮测试。
