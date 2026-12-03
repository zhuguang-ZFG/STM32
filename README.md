<div align="center">

# STM32 学习知识库

**像查手册一样查知识，像看动画一样学原理。**

面向中文学习者的 STM32 系统化知识库：**47 章**（上手卷 ch00 + 卷 0–7 的 ch01–46）+ 6 附录 · 正文引用 347 张站点图 · 16 个示例目录 · 4 份速查表

[![docs](https://img.shields.io/badge/文档-47_章-60a5fa?style=flat-square)](docs/README.md)
[![book](https://github.com/zhuguang-ZFG/STM32/actions/workflows/book.yml/badge.svg)](https://github.com/zhuguang-ZFG/STM32/actions/workflows/book.yml)
[![site](https://img.shields.io/badge/站点图-347_张-22d3ee?style=flat-square)](docs/public/)
[![illustrations](https://img.shields.io/badge/手绘概念图-80_张-c084fc?style=flat-square)](assets/illustrations/)
[![boards](https://img.shields.io/badge/板卡与接线图-11_张-fbbf24?style=flat-square)](assets/boards/)
[![photos](https://img.shields.io/badge/第三方实拍-14_张-10b981?style=flat-square)](assets/photos/)
[![gif](https://img.shields.io/badge/教学_GIF-24_个-f87171?style=flat-square)](assets/gif/)
[![examples](https://img.shields.io/badge/示例目录-16_个-34d399?style=flat-square)](examples/)
[![cheatsheets](https://img.shields.io/badge/速查表-4_份-a78bfa?style=flat-square)](cheatsheets/)
[![tools](https://img.shields.io/badge/素材生成-纯_Python_零依赖-f472b6?style=flat-square)](tools/)
[![license](https://img.shields.io/badge/license-MIT_+_CC_BY_4.0-lightgrey?style=flat-square)](LICENSE)
[![wechat](https://img.shields.io/badge/公众号-SIAI小宇宙-07C160?style=flat-square&logo=wechat&logoColor=white)](#公众号连载版)

<img src="assets/animations/gpio-blink.svg" width="860" alt="GPIO 推挽输出点亮 LED 动画演示">

<sub>▲ 动画：GPIO 推挽输出的电流路径与电平波形同步演示（想看大图可直接打开 SVG 文件）</sub>

</div>

---

> ### 两套图在哪
>
> 正文引用的 347 张图都在 `docs/public/`（`anim` 81 · `images` 186 · `figures` 57 · `arch` 23），由 `book/` 打包进 HTML / PDF / EPUB。
> `assets/` 是合并前的素材库：68 张动画、80 张手绘概念图、48 张 GIF、11 张板卡、引脚与接线图、14 张实拍。正文不读它，它供公众号与讲解片复用。

> ### 公众号连载版
>
> 本教程正在微信公众号「**SIAI小宇宙**」同步连载：与本仓库正文对应的 **00–28 共 29 篇**图文（合并前章号）+ 每章配套讲解视频 + 速查表，
> 手机随时翻。微信搜索「**SIAI小宇宙**」或扫文末二维码关注，关注后回复「**资料**」直达本仓库。
>
> 另外在公众号上单独发了一套「**按报错原文查**」竖版图解（No target / Flash 下载失败 /
> 串口乱码 / 烧完变砖 等），手机上照着现象查比翻 Markdown 快——入口见下面
> [「卡住了？按报错原文查」](#卡住了按报错原文查)表格的「手机版图解」列。
>
> （图文版针对手机阅读重新排版，动画与代码块已适配微信公众号渲染。）

<p align="center"><img src="assets/wechat/wechat-mp-qr.png" width="220" alt="公众号 SIAI小宇宙 二维码"></p>

---

## 这个仓库想解决什么问题

网上 STM32 教程很多，但普遍有三个问题：

| 问题 | 本仓库的做法 |
| --- | --- |
| **只有文字，看不见硬件在干什么** | 每个外设配一张**会动的原理动画**（SVG + CSS 动画，GitHub 页面直接播放） |
| **不知道板子长什么样、引脚怎么接** | 自绘的**板卡实物结构图** + 全引脚标注图 + 外设接线总览 |
| **示例代码抄了跑不起来** | 每个示例都是完整可编译的 HAL 代码 + CubeMX 配置要点 + 常见坑 |

> **诚实声明**：本仓库所有插图都是**作者用代码自绘的矢量图（SVG）与程序生成的光栅动画（GIF）**，
> 不是厂商实拍照片。需要看实拍照片与官方原理图，请通过[第 40 章 · 实验方法与仪器](docs/v6-labs-projects/40-lab-method-instruments.md)里的官方链接查看。

## 卡住了？按报错原文查

新手跑不起来的 90% 都落在这几类。找到你屏幕上那句原话：

| 你看到的现象 | 真正的原因 | 看这里 | 手机版图解 |
| --- | --- | --- | --- |
| `No target connected`、下载按钮灰掉 | 调试器没连上（SWD 接线 / 驱动 / 目标未供电），九成不是芯片坏了 | [第 5 章 · 工具链四步](docs/v0-foundations/05-toolchain-four-steps.md) | [三张图](https://mp.weixin.qq.com/s/Aqg29TrABB_YddQHTPCHjQ) |
| 编译通过，下载报 `Flash Download failed` | 读保护、复位方式、Flash 算法与芯片不匹配 | [第 45 章 · 排障手册](docs/v7-delivery/45-troubleshooting-handbook.md) | [三张图](https://mp.weixin.qq.com/s/BR6WAaTKvxCE_RXVA1FJkw) |
| 串口收到乱码，或第一字节丢失 | 波特率误差、时钟源配错、DMA+IDLE 用法 | [第 13 章 · 串口成帧](docs/v1-drivers/13-uart-framed-protocol.md) | [三张图](https://mp.weixin.qq.com/s/3b5FMfd8BQNwyrTJX94CkA) |
| 烧完程序 SWD 就连不上了 | 调试口被程序关掉（`SYS → Debug` 选成 No Debug、PA13/PA14 被复用） | [第 45 章 · 排障手册](docs/v7-delivery/45-troubleshooting-handbook.md) | [三张图](https://mp.weixin.qq.com/s/Tw_rMgODw9tKdZaNIAl7xQ) |
| 程序卡在 `HardFault_Handler` | 空指针、栈溢出、时钟没使能就配外设 | [第 20 章 · 调试与性能](docs/v2-reliability/20-debug-performance.md) | — |
| I2C 一直返回错误、总线卡死 | 上拉缺失、从机拉低 SDA、缺总线死锁恢复 | [第 16 章 · I2C 与 SPI](docs/v1-drivers/16-i2c-spi.md) | — |
| 中断进不去 / 只进一次 | NVIC 使能顺序、标志未清、优先级分组 | [第 10 章 · NVIC 与 EXTI](docs/v1-drivers/10-interrupts-nvic-exti.md) | — |

> 完整分诊表在 [第 45 章 · 排障手册](docs/v7-delivery/45-troubleshooting-handbook.md)。
> 「手机版图解」是公众号上逐条排过版的竖版长图，手机上照着查比翻 Markdown 快。

## 快速导航

| 想做什么 | 去哪里 |
| --- | --- |
| 从零开始，不知道先学什么 | [第 0 章 · 从开箱到点灯](docs/onramp/00-from-box-to-blink.md) → [第 46 章 · 十八周路线](docs/v7-delivery/46-resources-roadmap-open-source.md) |
| 想按一本书连续阅读 / 下载离线版 | [整书构建与交付](book/README.md)（站点 `npm run docs:build`；自包含印刷 HTML/PDF 与 EPUB 见该指南） |
| 装环境 / 连不上板子 | [第 5 章 · 工具链四步](docs/v0-foundations/05-toolchain-four-steps.md) |
| 选芯片、看懂时钟树 | [第 1 章 · C 内存模型](docs/v0-foundations/01-c-memory-model.md) / [第 8 章 · 时钟与总线](docs/v1-drivers/08-architecture-memory-clock.md) |
| 点亮第一颗 LED | [第 9 章 · GPIO](docs/v1-drivers/09-gpio.md) + [examples/gpio-blink](examples/gpio-blink/) |
| 程序卡死 / 编译不过 | [第 45 章 · 排障手册](docs/v7-delivery/45-troubleshooting-handbook.md) |
| 想选 FreeRTOS / RT-Thread / Zephyr 或设计任务架构 | [第 27 章 · RTOS 选型](docs/v3-rtos/27-rtos-comparison-selection.md) |
| 想做 Ethernet 24 小时与故障注入验收 | [Ethernet 长稳证据实验](labs/ethernet-24h/) |
| 没有板子，先仿真 | [sim/](sim/README.md) · [第 40 章 · 实验方法与仪器](docs/v6-labs-projects/40-lab-method-instruments.md) |
| 只想要速查表 | [cheatsheets/](cheatsheets/README.md) |
| 想看所有动画和实物图 | [assets/README.md](assets/README.md) |
| 想看讲解视频怎么编号 | [assets/video/](assets/video/README.md) |
| 想自己改图 / 生成素材 | [tools/](tools/)（纯 Python，零依赖） |
| 想搞清仓库目录各自干什么 | [STRUCTURE.md](STRUCTURE.md) |
| 想看 MCU 来源工程与任务历史（仓内子树） | [mcu/README.md](mcu/README.md)（保留固件与历史上下文；现行书稿已合并到根 `docs/`） |

> 姊妹仓库：[**BMS-Z**](https://github.com/zhuguang-ZFG/BMS-Z) —— 学完 STM32 往上走一层：从入门到产品级的电池管理系统（BMS）中文自学路线。

## 合并书稿与来源工程边界

B5 已将两书正文合为《通往单片机之路》：根 `docs/` 是现行书稿，根 `book/` 是统一构建；`mcu/` 保留来源固件与任务历史，不再维护第二套站点/书稿。

|维度|STM32 知识库（本书）|通往单片机之路（MCU 姊妹书）|
|---|---|---|
| 读者入口|[README.md](README.md) / [docs/README.md](docs/README.md)|[mcu/README.md](mcu/README.md)|
|Git 目录范围|`docs/`、`examples/`、`book/`、`cheatsheets/`、`assets/`、`tools/`、`labs/`、`sim/` 等根域|`mcu/` 保留代码/固件与任务历史（`mcu/code/`、`mcu/.trellis/` 等）；旧书稿/站点树已合并退役|
|维护边界|合并正文改 `docs/`，书籍构建改 `book/`；示例与素材按各自目录说明维护|固件改 `mcu/code/`，保留来源出处与任务状态；不恢复退役的旧文档/站点树|
| 构建/验收|`npm run docs:build`（站点）/ `make book-pdf` / `make book-epub` / `make book-check` / `make site-check` / `make check`（现行命令与依赖见 [构建指南](book/README.md)；`make book` 现在调用 VitePress，需先 `npm ci`；Windows 可加 `PY=python`）|合并版站点与书稿统一由根 `docs/` + `book/` 验收；MCU 固件按保留的工程说明执行，旧 `/mcu/` 入口由兼容存根处理|
|身份/根|Git 仓库根即本仓根域|区分 Git 根、来源工程根 `mcu/`；现行站点根为 `/STM32/`，旧 `/mcu/` 路径只作兼容存根|

现行合并证据见 [`plans/2026-11-12-merged-book/`](plans/2026-11-12-merged-book/)；此前 subtree 规划保留在 `plans/2026-11-11-mcu-merge/`，按历史语境阅读。本次本地构建修复未执行发布。

## 动画演示（GitHub 页面直接播放）

<table>
<tr>
<td width="50%"><img src="assets/animations/clock-tree.svg" alt="时钟树动画"><br><sub>▲ 时钟树：8 MHz 晶振 → PLL ×9 → 72 MHz，脉冲沿树流动</sub></td>
<td width="50%"><img src="assets/animations/nvic-interrupt-flow.svg" alt="中断流程动画"><br><sub>▲ 中断全流程：置标志 → NVIC 仲裁 → 硬件入栈 → ISR → 出栈</sub></td>
</tr>
<tr>
<td><img src="assets/animations/timer-pwm.svg" alt="PWM 动画"><br><sub>▲ PWM：CNT 与 CCR 比较，占空比随时间变化</sub></td>
<td><img src="assets/animations/i2c-transaction.svg" alt="I2C 时序动画"><br><sub>▲ I2C：START / 地址 / ACK / 数据 / STOP 逐拍演示</sub></td>
</tr>
<tr>
<td><img src="assets/animations/dma-circular.svg" alt="DMA 循环搬运"><br><sub>▲ DMA 循环模式：CPU 与 DMA 并行工作</sub></td>
<td><img src="assets/animations/freertos-scheduler.svg" alt="FreeRTOS 调度"><br><sub>▲ FreeRTOS：任务状态迁移 + 抢占式调度甘特图</sub></td>
</tr>
</table>

完整清单（68 张 SVG 动画）见 [assets/README.md](assets/README.md)。下面 6 张是标准库生成的教学 GIF；`assets/gif/` 里共 24 张 ASCII 光栅图，另有 24 张 `*-zh.gif` 由 `tools/svg2gif.py` 从 SVG 采样、给公众号用，不是这 24 张的译文：

<div align="center">
<img src="assets/gif/led-blink.gif" width="330" alt="LED 闪烁 GIF">
<img src="assets/gif/pwm-breath.gif" width="330" alt="PWM 呼吸灯 GIF">
<br>
<img src="assets/gif/uart-bits.gif" width="330" alt="UART 逐位发送 GIF">
<img src="assets/gif/sar-adc.gif" width="330" alt="SAR ADC 逐次逼近 GIF">
<br>
<img src="assets/gif/i2c-timing.gif" width="330" alt="I2C 时序 GIF">
<img src="assets/gif/dma-ring.gif" width="330" alt="DMA 环形缓冲 GIF">
<br>
<sub>▲ GIF 用标准库手写的 GIF89a/LZW 编码器生成，帧间差分 + 透明索引压缩；文字为 ASCII（内置点阵字体限制）</sub>
</div>

## 手绘概念图（33 章首 + 33 章中 + 8 分部 + 6 附录）

已覆盖 ch00–ch32 的章首图与章中图、8 张分部概念图与 6 张附录图，均为 900×560，清单在 [`assets/illustrations/manifest.json`](assets/illustrations/manifest.json)。**这组图的章号沿用合并前的 33 章方案，和合并版 47 章 TOC 不是同一套**：图里的 `ch01` 是工具链（合并书 [ch05](docs/v0-foundations/05-toolchain-four-steps.md)）、`ch05` 是定时器/PWM（[ch12](docs/v1-drivers/12-timers-pwm.md)）、`ch16` 是低功耗（[ch18](docs/v2-reliability/18-low-power.md)）。这些 SVG 目前只作为素材保留：**合并版正文尚未挂接**，网页与 PDF 都不渲染它们。它们只负责建立直觉，不替代技术图；引脚、时序和电气参数仍以各章技术图和手册为准。

<table>
<tr>
<td width="50%"><img src="assets/illustrations/ch00-handdraw.svg" alt="ch00 手绘概念图：从第一盏灯走到能验收的系统"><br><sub>▲ ch00：从第一盏灯走到能验收的系统（学习路线，合并书 ch46）</sub></td>
<td width="50%"><img src="assets/illustrations/ch05-handdraw.svg" alt="ch05 手绘概念图：齿轮咬合出可测量的波形"><br><sub>▲ ch05：齿轮咬合出可测量的波形（定时器/PWM，合并书 ch12）</sub></td>
</tr>
<tr>
<td><img src="assets/illustrations/ch16-handdraw.svg" alt="ch16 手绘概念图：睡着的芯片在电池月亮下短暂醒来"><br><sub>▲ ch16：睡着的芯片在电池月亮下短暂醒来（低功耗，合并书 ch18）</sub></td>
<td><img src="assets/illustrations/ch28-handdraw.svg" alt="ch28 手绘概念图：中断、任务、驱动、网络与应用组成一套系统"><br><sub>▲ ch28：中断、任务、驱动、网络与应用组成一套系统（系统组成，合并书无单章对应）</sub></td>
</tr>
</table>

完整清单与章节对应见 [assets/README.md](assets/README.md) 第五节。

## 实物结构图与接线图（自绘矢量图）

<div align="center">
<img src="assets/boards/bluepill-stm32f103c8t6.svg" width="880" alt="BluePill 实物结构图">
<br><sub>▲ Blue Pill（STM32F103C8T6）：20+20 排针定义、板载元件编号标注、典型参数</sub>
</div>

| 图 | 说明 |
| --- | --- |
| [bluepill-stm32f103c8t6.svg](assets/boards/bluepill-stm32f103c8t6.svg) | 蓝色药丸最小系统板：排针定义、BOOT 跳线、1.5 kΩ USB 上拉、山寨识别点 |
| [blackpill-stm32f411ce.svg](assets/boards/blackpill-stm32f411ce.svg) | 黑色药丸（WeAct V3.1）：Type-C、25 MHz 晶振、100 MHz 主频 |
| [nucleo-f411re.svg](assets/boards/nucleo-f411re.svg) | 官方 Nucleo-64：板载 ST-Link/V2-1、Morpho + Arduino 排针 |
| [f4-discovery.svg](assets/boards/f4-discovery.svg) | 官方 F4-Discovery：加速度计、音频 DAC、MEMS 麦克风、4 颗用户 LED |
| [f103zet6-dev.svg](assets/boards/f103zet6-dev.svg) | F103ZET6 大板：FSMC LCD、SD 卡、CAN/RS485/RS232、双 Flash |
| [pinout-bluepill.svg](assets/boards/pinout-bluepill.svg) | **LQFP48 全 48 脚编号图** + 复用功能对照 + 看引脚图的 5 个要点 |
| [peripheral-wiring.svg](assets/boards/peripheral-wiring.svg) | 8 个入门外设的接线总览与资源冲突提示 |
| [stlink-v2-swd-wiring.svg](assets/boards/stlink-v2-swd-wiring.svg) | ST-Link/V2 与目标板 SWD 接线：SWDIO/SWCLK/GND 最小集、VTref、NRST 与 SWO |
| [pinout-stm32g071rb-lqfp64.svg](assets/boards/pinout-stm32g071rb-lqfp64.svg) | G071RB LQFP64，脚序来自 DS12232 Rev 5 Table 12 |
| [pinout-stm32l476rg-lqfp64.svg](assets/boards/pinout-stm32l476rg-lqfp64.svg) | L476Rx LQFP64，脚序来自 DS10198 Rev 11 Figure 16 |
| [pinout-stm32h743zi-lqfp144.svg](assets/boards/pinout-stm32h743zi-lqfp144.svg) | H743xI LQFP144，脚序来自 DS12110 Rev 11 Figure 7 |

## 学习路线图

```text
阶段一 · 入门（约 4 周）      阶段二 · 进阶（约 6 周）        阶段三 · 实战（约 8 周）
──────────────────────      ──────────────────────        ──────────────────────
环境搭建 / 点灯               DMA + 双缓冲                  RTOS 多任务
GPIO 输入输出                  ADC 采样与滤波                 USB / CAN / 以太网
中断与 NVIC                    RTC / 看门狗 / 低功耗          IAP 远程升级
定时器与 PWM                   Flash 读写 / IAP               LCD / 摄像头 / 音频
串口收发与 printf              I2C 传感器 / SPI Flash         综合项目（见 19 章）
I2C / SPI 基础                 FreeRTOS 入门                 开源自己的库
产出：能独立调通 5 个外设       产出：能读懂时序图与手册         产出：能交付一个完整产品原型
```

每章文末都有「动手实验」和自测清单，做完就算过关。详细说明见
[第 46 章 · 十八周路线](docs/v7-delivery/46-resources-roadmap-open-source.md)。


## 章节目录

47 章按卷组织：上手卷（ch00）+ 卷 0–7（ch01–46），另有附录 A–F。逐章的一句话摘要和配套动画只维护在 [docs/README.md](docs/README.md)。

| 卷 | 章 | 从这里进 |
| --- | --- | --- |
| 上手 | ch00 | [从开箱到点灯](docs/onramp/00-from-box-to-blink.md) |
| 0 语言与构建 | ch01–07 | [第 1 章 · C 内存模型](docs/v0-foundations/01-c-memory-model.md) |
| 1 裸机驱动 | ch08–17 | [第 9 章 · GPIO](docs/v1-drivers/09-gpio.md) |
| 2 可靠性 | ch18–20 | [第 19 章 · 看门狗与 HardFault](docs/v2-reliability/19-watchdog-reset-hardfault.md) |
| 3 RTOS | ch21–27 | [第 21 章 · 为什么上 RTOS](docs/v3-rtos/21-why-rtos.md) |
| 4 多平台与连接 | ch28–35 | [第 28 章 · 换芯片的差异](docs/v4-platforms/28-chip-migration-differences.md) |
| 5 运动控制 | ch36–39 | [第 36 章 · 电机驱动与供电](docs/v5-motion/36-motor-driver-power.md) |
| 6 实验与项目 | ch40–42 | [第 40 章 · 实验方法与仪器](docs/v6-labs-projects/40-lab-method-instruments.md) |
| 7 交付 | ch43–46 | [第 46 章 · 路线与资料](docs/v7-delivery/46-resources-roadmap-open-source.md) |

写新章节前先读 [docs/CONTENT_GUIDE.md](docs/CONTENT_GUIDE.md)，并只改 `docs/README.md` 里的目录行。


## 示例代码与速查表

16 个示例中，7 个提供完整固件构建入口，`freertos-task` 仅提供宿主测试，其余是待集成源码。先按[示例总索引](examples/README.md#四如何把示例跑起来)选择跑法，再照各 README 构建、下载与观察。下表使用现行合并书章号。

| 示例 | 难度 | 涉及外设 | 对应章节 |
| --- | --- | --- | --- |
| [spl-f1-blink](examples/spl-f1-blink/) | ★★ | SPL GPIO + SysTick + CMake/OpenOCD | 05 / 07 |
| [gpio-blink](examples/gpio-blink/) | ★ | GPIO 推挽输出 | 00 / 09 |
| [exti-key](examples/exti-key/) | ★★ | EXTI + NVIC + 消抖 | 10 |
| [timer-pwm](examples/timer-pwm/) | ★★ | TIM PWM 输出 | 12 |
| [uart-dma-idle](examples/uart-dma-idle/) | ★★★ | UART + DMA + IDLE + 环形缓冲 | 00 / 13 / 14 |
| [dma-memcopy](examples/dma-memcopy/) | ★★★☆ | DMA1 Channel1 内存到内存 + 4 KiB SRAM 缓冲 | 14 |
| [i2c-oled](examples/i2c-oled/) | ★★★ | 硬件 I2C + SSD1306 | 16 |
| [spi-flash](examples/spi-flash/) | ★★★ | SPI + W25Q64 | 16 |
| [adc-dma](examples/adc-dma/) | ★★★ | ADC 多通道 + DMA + 滤波 | 14 / 15 |
| [rtc-alarm](examples/rtc-alarm/) | ★★ | RTC + 闹钟 + 备份域 | 11 |
| [freertos-task](examples/freertos-task/) | ★★★★ | FreeRTOS 多任务 + 队列 | 22 |
| [iap-bootloader](examples/iap-bootloader/) | ★★★★ | Flash 编程 + 跳转 APP | 17 |
| [can-bxcan](examples/can-bxcan/) | ★★★★ | bxCAN 环回 / 过滤器 / Bus-Off | 35 |
| [usb-cdc](examples/usb-cdc/) | ★★★★ | USB CDC 虚拟串口 | 35 |
| [usb-hid](examples/usb-hid/) | ★★★★ | USB HID 键盘 | 35 |
| [motor-dc-speed](examples/motor-dc-speed/) | ★★★★ | TIM PWM + 正交编码器 + PI 速度环 | 36–39 |

速查表（打印出来贴显示器旁边那种）：

| 速查表 | 内容 |
| --- | --- |
| [HAL 速查表](cheatsheets/HAL速查表.md) | 各外设常用 HAL 函数、参数、返回值与错误码 |
| [寄存器速查表](cheatsheets/寄存器速查表.md) | GPIO / RCC / TIM / USART / NVIC 关键位 |
| [外设总线与引脚速查表](cheatsheets/外设总线与引脚速查表.md) | F103/F411 总线挂载表、默认引脚、AF 编号 |
| [错误码与排查速查表](cheatsheets/错误码与排查速查表.md) | HAL 状态机、25+ 条现象→原因→定位手段 |

## 仓库结构

```text
STM32/
├── README.md                 ← 你在这里（门户首页）
├── STRUCTURE.md              ← 目录约定、本轮改动、后续事项
├── Makefile                  ← make assets / check / book（VitePress）/ book-pdf / site-check
├── package.json              ← 站点工具链（VitePress）；npm run docs:build
├── docs/                     ← 47 章书稿（onramp/ + v0–v7 卷目录 + appendix/）+ CONTENT_GUIDE.md
│   └── .vitepress/           ← 站点配置、主题与共用场景元数据（data/scenes.json）
├── book/                     ← 整书构建包：checks / contracts / build_html / build_epub / build_print_edition
├── examples/                 ← 16 个示例目录；7 个完整固件构建入口，分类见 examples/README.md
├── labs/                     ← 真板证据协议（目前：ethernet-24h）
├── sim/renode/               ← Renode .resc
├── cheatsheets/              ← 4 份中文速查表 + README
├── stm32-book/               ← 已退役旧树的本地残留（非现行构建入口）
├── assets/                   ← 动画、板卡图、实拍、GIF、讲解视频、公众号二维码
└── tools/                    ← 生成脚本（清单见 tools/README.md）

不入库（.gitignore，只在作者本机）：wechat-mp/ 、 final-videos/
```

各目录的入口文件和「不要混放」的边界写在 [STRUCTURE.md](STRUCTURE.md)。

## 素材是怎么来的（可复现）

板卡图、引脚图和下面命令里的教学 GIF 用 Python 标准库就能重新生成。`assets/gif/*-zh.gif` 由 `tools/svg2gif.py` 从 SVG 采样，需要本机 Chrome 和 Pillow。
`assets/photos/` 的 14 张第三方实拍不由脚本生成，来源页、许可、处理方式与 SHA-256 记录在该目录的 README：

```bash
# 生成 SVG 动画（CSS/SMIL 动画，GitHub 页面直接播放）
python3 tools/gen_animations.py

# 生成板卡实物结构图、系列引脚图与静态框图
python3 tools/gen_boards.py
python3 tools/gen_pinouts.py
python3 tools/gen_diagrams.py

# 生成 6 个光栅 GIF（内置 5×7 点阵字体 + 手写 GIF89a/LZW 编码器）
python3 tools/gen_gifs.py

# 自检：SVG 是否合法 XML、GIF 解码回来是否与源帧逐像素一致
python3 tools/check_assets.py
```

`tools/minigfx.py` 里的 GIF 编码器支持**帧间差分 + 透明索引**（未变化的像素不重复编码），
所以 24 帧的 480×300 动画只有 7.5 KB。`tools/check_assets.py` 自带 LZW 解码器，
会把生成的 GIF 解回像素与原帧逐字节比对，避免「图能生成但打不开」的尴尬。

## 开发主线与旧支归档

sole development line = **`main`**。原合流规格 `stm32-book/BOOK_CLASSIC_CONVERGE_SPECS.md` 已随 B5 站点切换（`44c0fdb0`）从本仓库移除，现行约束见 [`docs/CONTENT_GUIDE.md`](docs/CONTENT_GUIDE.md) 与 `book/contracts.py`。

历史分支 **`feat/strip-spec-voice`**（tip `b1f03cb`）与 **`feat/handraw-sketch-system`**（tip `23e319e`）已于 **2026-11-04** 标为 **停更/归档**：规则与技能已 Port 进 main，远程 tip 保留只读历史，不再在旧支改 docs。

## 贡献指南

欢迎 PR / Issue，尤其是这三类：

1. **纠错**：寄存器位、时序参数、公式、引脚复用写错了 —— 请附上手册页码或截图。
2. **补动画**：用 `tools/svgkit.py` 写一个新动画（记得在 `assets/README.md` 里登记）。
3. **补示例**：新增一个 `examples/xxx/`（`main.c` + `README.md`），要求真实可编译。

动手前请读 [docs/CONTENT_GUIDE.md](docs/CONTENT_GUIDE.md)（文章骨架、命名、图文规范），
提交信息建议：`docs(05): 补充 PWM 占空比公式与呼吸灯动画`。

## 许可与声明

- **代码**（`examples/`、`tools/`）采用 [MIT License](LICENSE)。
- **文档与仓库原创图片**采用 **CC BY 4.0**；`assets/photos/` 中 14 张第三方实拍保持原许可（Nucleo-64 ×2 为 **CC0 1.0**；其余板卡、仪器与器件的逐张许可与署名见 [照片清单](assets/photos/README.md)）。转载/二次创作请按对应资产的来源记录署名。
- SVG / GIF / 引脚图均为作者自绘或程序生成；`assets/photos/` 的 14 张实拍来自 Wikimedia Commons 与 GitHub `tardate/LittleArduinoProjects`，作者、原图页与处理记录见 [照片清单](assets/photos/README.md)。STM32、Nucleo、Discovery 等是 STMicroelectronics 的商标，本仓库仅用于学习交流，与 ST 官方无隶属关系。

## Roadmap

- [x] 47 章知识文档 + 写作规范
- [x] 68 张 SVG 动画（清单见 [assets/README.md](assets/README.md)，含 G0 启动与 SWD 恢复）
- [x] 7 张板卡结构图 + 3 张芯片引脚图 + 1 张 SWD 接线图 + 14 张带许可记录的第三方实拍（CC0 ×4）
- [x] 24 个零依赖生成的 GIF 动画（`led-blink` 等 24 张 ASCII 光栅图）+ 24 张 `*-zh.gif` 公众号动图 + 素材自检工具
- [x] 16 个示例目录 + 4 份速查表（含 SPL/CMake、UART DMA、4 KiB DMA 内存搬运、bxCAN 与 USB CDC/HID）
- [x] 第 00–28 章讲解视频 + `chs0`/`chs1` 两集续集（`assets/video/`，约 2–4 分钟 MP4，中文配音 + SRT，脚本可复现，不是实拍）
- [x] Wokwi 工程（核心示例的 diagram.json + wokwi.toml）与 Renode `.resc`，见第 40 章
- [x] H7 / G0 / L4 引脚图（`assets/boards/`，脚序来自 DS12232 / DS10198 / DS12110）与芯片迁移方法（第 28 章）
- [ ] 英文版（原 `docs/en/` 已随合并版下线，未随 47 章重建）

---

<div align="center">
<sub>如果这个仓库帮你少踩了一个坑，欢迎点个 ⭐ Star —— 这是持续更新的最大动力。</sub>
<br><br>
<b>持续更新中 · 最后更新见 commit 记录</b>
</div>


