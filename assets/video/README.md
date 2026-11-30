# 讲解视频

每条片子是同名的 `.mp4`、`.srt`、`.png`。画面是脚本画的，不是实拍。生成方式见 [assets/README.md](../README.md) 第七节。

## 正片 `ch00`–`ch28`

文件名是 `ch{章号}-{slug}`，由 [tools/narration.py](../../tools/narration.py) 决定，例如 `ch00-learn`、`ch28-rtos-system`。

**编号沿用合并前的公众号连载 00–28**；合并版书稿是 47 章（`ch00`–`ch46`），两者章号不一一对应。正文不再嵌入播放器，直接点开下表文件观看。

| 文件 | 标题 |
| --- | --- |
| [ch00-learn.mp4](ch00-learn.mp4) | 如何学习 STM32 |
| [ch01-env.mp4](ch01-env.mp4) | 开发环境搭建 |
| [ch02-clock.mp4](ch02-clock.mp4) | 选型与时钟 |
| [ch03-gpio.mp4](ch03-gpio.mp4) | GPIO 与 LED |
| [ch04-nvic.mp4](ch04-nvic.mp4) | 中断与 NVIC |
| [ch05-tim.mp4](ch05-tim.mp4) | 定时器与 PWM |
| [ch06-uart.mp4](ch06-uart.mp4) | 串口 UART |
| [ch07-i2c.mp4](ch07-i2c.mp4) | I2C 总线 |
| [ch08-spi.mp4](ch08-spi.mp4) | SPI 总线 |
| [ch09-adc.mp4](ch09-adc.mp4) | ADC 与 DAC |
| [ch10-dma.mp4](ch10-dma.mp4) | DMA |
| [ch11-rtc.mp4](ch11-rtc.mp4) | RTC 与看门狗 |
| [ch12-iap.mp4](ch12-iap.mp4) | Flash 与 IAP |
| [ch13-can.mp4](ch13-can.mp4) | CAN 总线 |
| [ch14-usb.mp4](ch14-usb.mp4) | USB |
| [ch15-rtos.mp4](ch15-rtos.mp4) | FreeRTOS 入门 |
| [ch16-lp.mp4](ch16-lp.mp4) | 低功耗 |
| [ch17-debug.mp4](ch17-debug.mp4) | 调试与优化 |
| [ch18-faq.mp4](ch18-faq.mp4) | 常见问题 |
| [ch19-projects.mp4](ch19-projects.mp4) | 项目实战 |
| [ch20-refs.mp4](ch20-refs.mp4) | 资源与工具 |
| [ch21-boards.mp4](ch21-boards.mp4) | 原理图与图鉴 |
| [ch22-sim.mp4](ch22-sim.mp4) | 仿真实验 |
| [ch23-g0-pins.mp4](ch23-g0-pins.mp4) | STM32G0 引脚 |
| [ch24-l4-pins.mp4](ch24-l4-pins.mp4) | STM32L4 引脚 |
| [ch25-h7-pins.mp4](ch25-h7-pins.mp4) | STM32H7 引脚 |
| [ch26-spl.mp4](ch26-spl.mp4) | STM32F10x SPL |
| [ch27-network.mp4](ch27-network.mp4) | 网络与协议栈 |
| [ch28-rtos-system.mp4](ch28-rtos-system.mp4) | RTOS 系统架构 |

## 续集 `chs01`–`chs12`

正片之后的「STM32 × AI 写代码」。旁白在 [tools/narration_ai.py](../../tools/narration_ai.py)，用 `NARRATED_MODULE=narration_ai` 调用 `tools/gen_narrated.py`。集号 `s01` 会变成文件名前缀 `chs01`。这些片子没有单独的章节文档。

| 文件 | 标题 |
| --- | --- |
| [chs01-ai-basics.mp4](chs01-ai-basics.mp4) | AI 写代码：正确用法 |
| [chs02-ai-uart.mp4](chs02-ai-uart.mp4) | 让 AI 写串口并自测 |
| [chs03-ai-manual.mp4](chs03-ai-manual.mp4) | 把手册喂给 AI |
| [chs04-ai-hal2ll.mp4](chs04-ai-hal2ll.mp4) | 把 HAL 改成 LL |
| [chs05-ai-pwm.mp4](chs05-ai-pwm.mp4) | 让 AI 写 PWM 并验证 |
| [chs06-ai-i2c.mp4](chs06-ai-i2c.mp4) | AI 写 I2C 驱动 |
| [chs07-ai-debug.mp4](chs07-ai-debug.mp4) | 让 AI 帮你调 bug |
| [chs08-ai-rtos.mp4](chs08-ai-rtos.mp4) | AI 写 FreeRTOS 模板 |
| [chs09-ai-boot.mp4](chs09-ai-boot.mp4) | AI 写 Bootloader 跳转 |
| [chs10-ai-errata.mp4](chs10-ai-errata.mp4) | 同名不同位：型号差异 |
| [chs11-ai-templates.mp4](chs11-ai-templates.mp4) | 提示词模板总集 |
| [chs12-ai-capstone.mp4](chs12-ai-capstone.mp4) | 毕业项目：AI 协作写小产品 |

## 已取代

`chai01-ai-gpio` 是上面第一集的早期成片，已移到 [superseded/](superseded/README.md)。续集第一集只认 `chs01-ai-basics`。
