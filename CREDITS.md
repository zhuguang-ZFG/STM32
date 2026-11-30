# 资料来源与致谢

本仓库的目标是**把散落的知识整理成一条可执行的路径**，因此内容大量参考了官方手册与公开资料。
下面把来源说清楚，也方便你顺着这些链接深入。

## 一、图片与动画的来源（重要）

| 类型 | 位置 | 来源 |
| --- | --- | --- |
| SVG 原理动画（68 个，主集 31 + 流动图 37） | `assets/animations/` | **本仓库作者用代码绘制**，脚本见 `tools/anim_*.py`，采用 CC BY 4.0 |
| 板卡结构图（7 张）+ 芯片引脚图（3 张）+ SWD 接线图（1 张） | `assets/boards/` | **本仓库作者依据官方数据手册/开源原理图绘制的矢量图**，脚本见 `tools/gen_boards.py`、`tools/gen_pinouts.py`。**不是厂商实拍照片** |
| Nucleo-64 实拍（2 张） | `assets/photos/` | Ordercrazy / Thomas Springer 摄影，Wikimedia Commons，[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)；F411RE [原图页](https://commons.wikimedia.org/wiki/File:Embedded_World_2016,_Stm32_Nucleo.jpg)、F401RE [原图页](https://commons.wikimedia.org/wiki/File:Embedded_World_2016,_STM_Nucleo_401.jpg)；处理尺寸与校验和见 `assets/photos/README.md` |
| Blue Pill 实拍（4 张） | `assets/photos/` | Avandalen：[Blue_Pill.jpg](https://commons.wikimedia.org/wiki/File:Blue_Pill.jpg)；Popolon：[Core Learning Board module Arduino STM32 F103 C8T6.jpg](https://commons.wikimedia.org/wiki/File:Core_Learning_Board_module_Arduino_STM32_F103_C8T6.jpg)（2018-09-08）；以上两张均为 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0)（署名—相同方式共享）；Paul Gallagher：[tardate/LittleArduinoProjects `BluePill_usb_powered.jpg`](https://github.com/tardate/LittleArduinoProjects/blob/master/ARM/STM32F103C8T6/BluePill/assets/BluePill_usb_powered.jpg) 与 [`BluePill_build.jpg`](https://github.com/tardate/LittleArduinoProjects/blob/018885e631bf0a6f874c57d9165e5f0ee3575d02/ARM/STM32F103C8T6/BluePill/assets/BluePill_build.jpg)，均为 [MIT](https://github.com/tardate/LittleArduinoProjects/blob/018885e631bf0a6f874c57d9165e5f0ee3575d02/LICENSE)（Copyright (c) 2014 Paul Gallagher；前者 USB 供电、板载 LED 点亮，不判定为 PC13；后者面包板 + USB-TTL 接线）；STM32F103C8T6 板卡外观识别用；处理尺寸与校验和见 `assets/photos/README.md` |
| 静态框图与分章图（178 个 SVG：138 张 `sample-*` 分章/附录图 + 11 张 `classic-03-*` + 29 张主题框图） | `assets/diagrams/` | **本仓库作者用代码绘制**；主题框图见 `tools/gen_diagrams.py`，GPIO 经典图见 `tools/gen_gpio_classic.py`，分章图见 `tools/gen_sample_figures.py` 与 `tools/sample_figs_*/`，采用 CC BY 4.0 |
| PC13 stack 边界图（1 组） | `assets/diagrams/stack-gpio-pc13-led*` | 本仓库设计内容；模板与构建器 [stack-diagram](https://github.com/caru-ini/stack-diagram)（MIT，审查提交 `9e90a3b`）；[Lucide](https://lucide.dev) 图标（ISC）；Geist / JetBrains Mono 字体（SIL OFL 1.1）。许可文本见 `tools/stack-diagrams/` |
| 章首、章中、分部与附录手绘概念图（80 张） | `assets/illustrations/` | **本仓库作者用代码绘制**，脚本见 `tools/gen_handdraw_illustrations.py`，采用 CC BY 4.0；只用于建立直觉，不承载工程数据 |
| 知识轨手绘图（285 张 PNG + 285 个 SVG 源，一一成对） | `assets/illustrations/handraw/` | 知识轨概念插画，图注与徽章一律标「原理示意 / 非实拍」，不作实拍、仪器或实验证据。每张 PNG 都有同名 SVG 源，可由 `tools/handraw_track/`（`hd.py` + `fig_chNN.py` / `fig_arch_*.py`，种子固定）重建，采用 CC BY 4.0。早期 89 张无 SVG 源的底稿已于 2026-11-18 退役，去向与恢复方式见 `assets/illustrations/handraw/RETIRED.md`；其中 AI 生成的概念图（ch00–12 早期版本）同样在 git 历史内，需要时按该文件恢复 |
| 光栅动画（48 个 GIF：24 张 ASCII 教学图 + 24 张公众号 `*-zh` 动图） | `assets/gif/` | 24 张 ASCII 图由 `tools/minigfx.py`、`tools/gen_gifs.py` 用纯 Python 渲染并手写 GIF 编码器生成；24 张 `*-zh.gif` 由 `tools/svg2gif.py` 从 SVG 采样，需本机 Chrome 与 Pillow |

> 除 `assets/photos/` 的 14 张第三方实拍（板卡、仪器与器件；逐张许可与署名见 [assets/photos/README.md](assets/photos/README.md)），以及 stack HTML/PNG 内嵌的 Lucide 图标和 Geist/JetBrains Mono 字体外，本仓库图形资产均为自绘或程序生成。实拍在正文中按真实型号标注，不将 F401RE/F411RE 冒充 NUCLEO-L476RG；不得用 AI 生成图冒充实拍证据。
> 真实板卡的官方照片、原理图与 Gerber 仍以对应厂商产品页为准。

## 二、官方手册（本仓库反复引用）

| 文档 | 适用系列 | 说明 |
| --- | --- | --- |
| **RM0008** | STM32F101/102/103/105/107 | F1 参考手册（寄存器、外设、时钟树） |
| **RM0383** | STM32F411xC/E | F411 参考手册 |
| **RM0090** | STM32F405/407/415/417 | F4 参考手册 |
| **RM0399** | STM32H745/755、STM32H747/757 | 双核架构、共享存储、HSEM、启动与复位 |
| **RM0433** | STM32H742/H743/H750/H753 | H7 总线矩阵与 Ethernet MAC/MTL/DMA |
| **PM0214** | Cortex-M4 | 内核编程手册（NVIC、SysTick、SCB、MPU） |
| **PM0056** | Cortex-M3 | 内核编程手册 |
| **DS5319** | STM32F103x8/B | F103C8T6 数据手册（引脚定义、电气特性） |
| **DS10314** | STM32F411xC/E | F411 数据手册 |
| **AN2606** | 全系列 | 出厂 Bootloader 与启动模式说明 |
| **AN3965/AN4657** | F1/F4 | IAP 应用笔记 |
| **AN4839** | Cortex-M7 / STM32F7/H7 | L1 Cache、MPU 属性与 DMA 一致性 |
| **UM1724** | Nucleo-64 | Nucleo 用户手册（跳线、SB 电阻、引脚映射） |
| **UM2407** | STM32H7 Nucleo-144 (MB1364) | H743ZI2 Ethernet PHY、RJ45 与板级配置 |
| **UM1713** | STM32Cube + lwIP | Ethernet HAL、lwIP 与有/无 RTOS 应用结构 |
| **UM1472** | STM32F4DISCOVERY | Discovery 用户手册 |

ST 官网文档中心：<https://www.st.com/resource/en/>

协议语义优先查 [IETF RFC Editor](https://www.rfc-editor.org/)（TCP/UDP/DHCP/DNS/TLS）与 [OASIS MQTT 5.0](https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html)；库的执行上下文与 API 边界查 [lwIP upstream](https://www.nongnu.org/lwip/2_1_x/) 和 [Mbed TLS 官方文档](https://mbed-tls.readthedocs.io/)。

系统与 RTOS 章节冻结到官方发布：

- [FreeRTOS Kernel V11.3.2](https://github.com/FreeRTOS/FreeRTOS-Kernel/releases/tag/V11.3.2)；
- [RT-Thread v5.3.0](https://github.com/RT-Thread/rt-thread/releases/tag/v5.3.0)；
- [Zephyr v4.4.2](https://github.com/zephyrproject-rtos/zephyr/releases/tag/v4.4.2)；
- [CMSIS 6.4.0 / CMSIS-RTOS2 2.3.0](https://github.com/ARM-software/CMSIS_6/releases/tag/v6.4.0)；
- [STM32H745 CMSIS device header](https://github.com/STMicroelectronics/cmsis_device_h7/blob/81db1ec63cdc191fae1565b772da3ea5aa29a683/Include/stm32h745xx.h)，由 STM32CubeH7 commit `8ec3113d4039d30ba9dc2bf0cb6eefc756b48d06` 冻结到子模块 commit `81db1ec63cdc191fae1565b772da3ea5aa29a683`。

以上来源用于核对调度、IPC、设备模型、构建配置和 API 边界；本书不再分发其源码或文档。

## 三、社区与开源项目

- **ST 官方社区**：<https://community.st.com/> —— 官方工程师会回答，比搜索更可靠
- **libopencm3**：<https://github.com/libopencm3/libopencm3> —— 开源固件库，适合看寄存器级实现
- **ChibiOS / RT-Thread / Zephyr / FreeRTOS**：主流开源 RTOS，源码本身就是最好的教材
- **unslop**：<https://github.com/heydamir/unslop> —— Damir Sokolovsky，CC BY 4.0；用于本书/视频 UI 红线审查与五行视觉方向，不复制其示例页面或生成故事片
- **PlatformIO**：<https://docs.platformio.org/page/platforms/ststm32.html> —— 跨平台工具链与板卡定义
- **Wokwi / Renode**：在线与本地仿真，可以在没有硬件时验证逻辑
- **中文社区**：正点原子、野火、硬汉嵌入式、电子发烧友、B 站相关课程（仅作索引，不转载内容）

## 四、数据准确性说明

- 所有寄存器位、公式、时序参数均标注了来源手册章节，便于核对；
- 不同型号（F1/F4/H7）寄存器位定义可能不同，遇到差异以对应系列手册为准；
- 如果你发现错误，欢迎提 Issue 或 PR（见 [CONTRIBUTING.md](CONTRIBUTING.md)），
  附上手册页码或实测截图，我们会尽快修正。

## 五、致谢

感谢 STMicroelectronics 提供详尽的公开文档，感谢所有开源固件库与社区作者 —— 
正是因为这些资料是公开的，学习嵌入式才不需要任何门槛。

## 六、样本章的改写吸收（v1.1.0）

第 00 章和第 03 章用改写吸收补了四块：原理与边界、关键插图、时序或状态、坑与出处卡。吸收的是事实，用本书的句子重写，并配上自绘静态图。手册正文、官方插图和 PDF 不放进仓库。社区原文这一对样本没有吸收；GPL、LGPL 和未写许可的材料仍只留在上面的索引里。

| 作品 | 许可证 | 用在 | 链接 |
| --- | --- | --- | --- |
| RM0008 Rev 21（2021-02），第 3.4 节表 9，以及第 9.2.7 节、第 9.3.5 节表 36 | ST 文档条款；只链接并改写事实，不转载手册 | 第 00 章启动状态；第 03 章 LCKR 与 SWD 脚 | https://www.st.com/resource/en/reference_manual/rm0008-stm32f101xx-stm32f102xx-stm32f103xx-advanced-arm-based-32-bit-mcus-stmicroelectronics.pdf |
| DS5319 Rev 20（2025-07），表 5、图 8、注 5 | ST 文档条款；只链接并改写事实，不转载手册 | 第 03 章 LQFP48 的 PA0 第 10 脚、PC13 第 2 脚，以及 3 mA / 2 MHz / 30 pF | https://www.st.com/resource/en/datasheet/stm32f103c8.pdf |

### 第 04 章与第 06 章（v1.1.1）

第 04 章和第 06 章用改写吸收补了同样的四块。吸收的是事实，用本书的句子重写，并配上自绘静态图。手册正文、官方插图、社区原文和 MaJerle 的函数不放进仓库。论坛帖只留链接。

| 作品 | 许可证 | 用在 | 链接 |
| --- | --- | --- | --- |
| RM0008 Rev 21（2021-02），第 9.4.3 到 9.4.6 节、第 10.3.6 节，以及第 27.3.3 节、第 27.6.3 节、第 27.6.4 节 | ST 文档条款；只链接并改写事实，不转载手册 | 第 04 章 EXTI 与 EXTICR；第 06 章 16 倍采样、BRR `0x271` 误差 0、FE 的清除顺序 | https://www.st.com/resource/en/reference_manual/rm0008-stm32f101xx-stm32f102xx-stm32f103xx-advanced-arm-based-32-bit-mcus-stmicroelectronics.pdf |
| PM0056 Rev 7（2024-12），第 2.3.6 节、第 2.3.7 节，以及第 2.1.3 节 Table 7 | ST 文档条款；只链接并改写事实，不转载手册 | 第 04 章 8 寄存器入栈、尾链不改变抢占权、PRIMASK 挡不住 NMI | https://www.st.com/resource/en/programming_manual/pm0056-stm32f10xxx-cortex-m3-programming-manual-stmicroelectronics.pdf |
| DS5319 Rev 20（2025-07），图 8 与表 5 | ST 文档条款；只链接并改写事实，不转载手册 | 第 06 章 LQFP48 第 30 脚 PA9、第 31 脚 PA10 | https://www.st.com/resource/en/datasheet/stm32f103c8.pdf |
| MaJerle stm32-usart-uart-dma-rx-tx | MIT | 第 06 章坑卡：持续 DMA 接收时读到写位置为止，缓冲区不是一条拍平的帧 | https://github.com/MaJerle/stm32-usart-uart-dma-rx-tx/commit/c242589d766eada3ad1d795630f2b1c2482a2af8 |
| STM32CubeF4 v1.28.3 的 UART_ReceptionToIdle_CircularDMA | BSD-3-Clause | 第 06 章坑卡：循环 DMA 的 Size 是写位置。范围停在这个 F446 例程，不把它的引脚说成 F103 | https://github.com/STMicroelectronics/STM32CubeF4/tree/v1.28.3/Projects/STM32446E-Nucleo/Examples/UART/UART_ReceptionToIdle_CircularDMA |

### 第 02、05、08、09 章（v1.2.2）

第 02、05、08、09 章用改写吸收补了同样的四块。吸收的是事实，用本书的句子重写，并配上自绘静态图。手册正文、官方插图和厂商数据手册不放进仓库。

| 作品 | 许可证 | 用在 | 链接 |
| --- | --- | --- | --- |
| RM0008 Rev 21（2021-02），中密度第 7.2 节、第 7.2.7 节、第 7.3.2 节，第 15 章，第 25.5.1 节，第 11 章与第 11.4 节 | ST 文档条款；只链接并改写事实，不转载手册 | 第 02 章 72 MHz、2 个等待和 CSS；第 05 章 1 kHz 与 MOE；第 08 章 Mode 0 与 9 MHz；第 09 章 12 MHz 下的 21 µs 和校准 | https://www.st.com/resource/en/reference_manual/rm0008-stm32f101xx-stm32f102xx-stm32f103xx-advanced-arm-based-32-bit-mcus-stmicroelectronics.pdf |
| DS5319 Rev 20（2025-07），图 8 与表 5 | ST 文档条款；只链接并改写事实，不转载手册 | 第 02 章第 5、6、29 脚；第 05 章第 16 脚 PA6；第 08 章第 14–17 脚；第 09 章第 9 脚 VDDA、第 10 脚 PA0，以及 C8 有两只 ADC、没有 DAC | https://www.st.com/resource/en/datasheet/stm32f103c8.pdf |
| 本仓库 `examples/spi-flash` | MIT | 第 08 章坑卡：0x9F 之后的三字节是 0xEF、0x40、0x17，页 256 字节，状态字节位 0 在例程里当成忙 | https://github.com/zhuguang-ZFG/STM32/tree/main/examples |

### 第 01、07、10、11 章（v1.2.3）

第 01、07、10、11 章用改写吸收补了同样的四块。吸收的是事实，用本书的句子重写，并配上自绘静态图。手册正文、官方插图和厂商数据手册不放进仓库。

| 作品 | 许可证 | 用在 | 链接 |
| --- | --- | --- | --- |
| DS5319 Rev 20（2025-07），表 5、表 25、表 41、表 42，第 2.3.13、2.3.14、2.3.15 节 | ST 文档条款；只链接并改写事实，不转载手册 | 第 01 章第 34 脚和第 37 脚；第 07 章第 42、43 脚与 0x801E；第 10 章只有 DMA1；第 11 章 LSI 30/40/60 kHz、第 1/3/4 脚和 10 个备份寄存器 | https://www.st.com/resource/en/datasheet/stm32f103c8.pdf |
| RM0008 Rev 21（2021-02），第 13、18、19、20、26 章 | ST 文档条款；只链接并改写事实，不转载手册 | 第 07 章地址字节与 ACK；第 10 章 CNDTR；第 11 章 1 秒、窗口和 PRL | https://www.st.com/resource/en/reference_manual/rm0008-stm32f101xx-stm32f102xx-stm32f103xx-advanced-arm-based-32-bit-mcus-stmicroelectronics.pdf |
| PM0075，Doc ID 17863 Rev 2（2012-08） | ST 文档条款；只链接并改写事实，不转载手册 | 第 01 章读保护键 0xA5 与整片擦除；第 11 章 WDG_SW | https://www.st.com/resource/en/programming_manual/pm0075-stm32f10xxx-flash-memory-microcontrollers-stmicroelectronics.pdf |
| PM0056 Rev 7（2024-12），向量表 | ST 文档条款；只链接并改写事实，不转载手册 | 第 01 章第 0 字是 MSP，第 1 字是复位 | https://www.st.com/resource/en/programming_manual/pm0056-stm32f10xxx-cortex-m3-programming-manual-stmicroelectronics.pdf |
| 本仓库 `examples/i2c-oled` | MIT | 第 07 章坑卡：器件地址宏是 0x78 | https://github.com/zhuguang-ZFG/STM32/tree/main/examples |

### 第 12、13、14、15 章（v1.3.0）

第 12、13、14、15 章用改写吸收补了同样的四块。吸收的是事实，用本书的句子重写，并配上自绘静态图。手册正文、官方插图、USB-IF 原文、ISO 原文和厂商数据手册不放进仓库。

| 作品 | 许可证 | 用在 | 链接 |
| --- | --- | --- | --- |
| RM0008 Rev 21（2021-02），闪存、bxCAN、USB 设备 | ST 文档条款；只链接并改写事实，不转载手册 | 第 12 章 1 KB 页和两把钥匙；第 13 章 500 kbit/s 与总线关闭；第 14 章全速设备。中容量表印 USB_LP_CAN_RX0，互联型表才印 USB_LP_CAN1_RX0 | https://www.st.com/resource/en/reference_manual/rm0008-stm32f101xx-stm32f102xx-stm32f103xx-advanced-arm-based-32-bit-mcus-stmicroelectronics.pdf |
| DS5319 Rev 20（2025-07），表 5 | ST 文档条款；只链接并改写事实，不转载手册 | 第 13 章第 45、46 脚和第 5、6 脚；第 14 章第 32、33 脚 | https://www.st.com/resource/en/datasheet/stm32f103c8.pdf |
| FreeRTOS Kernel V11.3.2 | MIT | 第 15 章 0x50、字栈和互斥量。不吸收网站正文 | https://github.com/FreeRTOS/FreeRTOS-Kernel/releases/tag/V11.3.2 |
| 本仓库 `examples/iap-bootloader`、`examples/can-bxcan`、`examples/usb-cdc`、`examples/freertos-task` | MIT | 第 12 章 0xB800；第 13 章预分频 9 和左移 5；第 14 章 0x1209/0x0001；第 15 章 TIM4 和 128/192/256 字 | https://github.com/zhuguang-ZFG/STM32/tree/main/examples |

### 第 16、17、18、19 章（v1.3.1）

第 16、17、18、19 章用改写吸收补了同样的四块。吸收的是事实，用本书的句子重写，并配上自绘静态图。手册正文、官方插图、灯珠厂商手册和 CAN 收发器厂商手册不放进仓库。

| 作品 | 许可证 | 用在 | 链接 |
| --- | --- | --- | --- |
| DS5319 Rev 20（2025-07），表 16、表 18、表 26，图 31，LSE 振荡器节 | ST 文档条款；只链接并改写事实，不转载手册 | 第 16 章 14 µA 与 24 µA；第 18 章 0.1 µF 和 5 pF 到 15 pF | https://www.st.com/resource/en/datasheet/stm32f103c8.pdf |
| RM0008 Rev 21（2021-02），电源控制 | ST 文档条款；只链接并改写事实，不转载手册 | 第 16 章退出 Stop 后回到 HSI | https://www.st.com/resource/en/reference_manual/rm0008-stm32f101xx-stm32f102xx-stm32f103xx-advanced-arm-based-32-bit-mcus-stmicroelectronics.pdf |
| PM0056，DEMCR bit 24 与 DWT_CYCCNT | ST 文档条款；只链接并改写事实，不转载手册 | 第 17 章 72 个计数是 1 µs，硬件断点是 6 个 | https://www.st.com/resource/en/programming_manual/pm0056-stm32f10xxx-cortex-m3-programming-manual-stmicroelectronics.pdf |
| 本仓库 `examples/freertos-task`、`examples/iap-bootloader` | MIT | 第 18 章 TIM4；第 19 章一张 `0xB800` | https://github.com/zhuguang-ZFG/STM32/tree/main/examples |
