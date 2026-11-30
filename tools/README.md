# 素材生成工具

本目录里画 SVG 和 GIF 的脚本只用 Python 标准库。
`gen_narrated.py` 与 `gen_long_lesson.py` 是例外：海报要 Pillow，SVG 栅格化要 Playwright + Chromium，成片还要 edge-tts、ffmpeg，以及能访问微软语音服务的网络。
`assets/photos/` 的 14 张第三方实拍（CC0 ×4、CC BY-SA 4.0 ×4、CC BY-SA 2.0 ×3、MIT ×3）是带来源、许可和 SHA-256 记录的外部二进制资产，不由这些生成脚本重建。`make assets` 只重画海报，不重跑配音（在线语音不是逐比特稳定的）。

## 快速开始

```bash
python3 tools/gen_animations.py     # SVG 动画（CSS @keyframes / SMIL）
python3 tools/gen_boards.py         # 板卡实物结构图
python3 tools/gen_pinouts.py        # G0 / L4 / H7 引脚图
python3 tools/gen_diagrams.py       # 29 张静态框图
python3 tools/gen_stack_diagrams.py --render  # stack-diagram HTML + 明暗 PNG（需已审技能与 Chromium）
python3 tools/gen_gpio_classic.py   # 11 张 GPIO 机制/失败/实验证据 SVG（纯 Python）
python3 tools/gen_reading_path.py   # 第 46 章阅读分支与源码实验流程 → docs/public/figures/
python3 tools/gen_handdraw_illustrations.py   # 33 章首 + 33 章中 + 8 分部 + 6 附录手绘概念图 + manifest
python3 tools/gen_gifs.py           # 24 个教学 GIF（ASCII）
python3 tools/gen_narrated.py --posters   # 每章讲解海报（需 Pillow）
python3 tools/gen_narrated.py --speak     # 配音 MP4 + SRT（还需 edge-tts、ffmpeg、联网）
python3 tools/gen_long_lesson.py --check 03  # 长课 storyboard + 1080p 排版检查
python3 tools/gen_long_lesson.py --speak 03  # 长课配音 + MP4 + SRT + 联系表 + 媒体报告
python3 tools/check_assets.py       # 自检：SVG、GIF、实拍哈希、讲解 MP4、链接
python3 tools/audit_book.py         # ????? PDF ????????????
```

只生成某一个：

```bash
python3 tools/gen_animations.py gpio-blink     # 支持文件名或去掉后缀
python3 tools/gen_gifs.py led-blink
```

## 文件说明

| 文件 | 作用 |
| --- | --- |
| `svgkit.py` | SVG 画布（`Svg`）、配色（`T`）、图元（`rect/text/arrow/waveform/box/chip/legend/header/footer`）与动画片段（`anim_blink/anim_flow/anim_tx/anim_draw/anim_width/smil_motion` …） |
| `anim_basics.py` | 工具链流程、启动流程、存储器映射、时钟树 |
| `anim_gpio.py` | GPIO 点灯、轮询 vs 中断、NVIC 中断流程、SWD/SWO 调试 |
| `anim_comm.py` | UART 帧、I2C 事务、SPI 移位、CAN 仲裁、USB 枚举、Ethernet/lwIP/MQTT 分层 |
| `anim_sys.py` | 定时器/PWM、定时器模式、SAR ADC、DMA 循环、看门狗、IAP、FreeRTOS、低功耗、L4 Stop 2 证据链与 RTOS 系统分层 |
| `gen_boards.py` | BluePill / BlackPill / Nucleo-F411RE / F4-Discovery / F103ZET6 大板 / LQFP48 引脚图 / 外设接线总览 |
| `gen_pinouts.py` | G071 / L476 / H743 的 LQFP 引脚图（脚序来自数据手册，不补脚） |
| `gen_diagrams.py` | 分层架构、工程目录、外设总线、中断优先级、L4 JP6 IDD 接线、网络排错阶梯 |
| `gen_stack_diagrams.py` | 用已审查的 stack-diagram 技能重建 PC13 控制/电流边界 HTML 与明暗 PNG；源在 `tools/stack-diagrams/`，需 Playwright Chromium，不进入零依赖 `make assets` |
| `gen_gpio_classic.py` | 11 张 ch03 机制、代码、失败与实验证据 SVG；修正开漏、寄存器、LCKR、抖动、轮询和专用接线的视觉证据 |
| `gen_handdraw_illustrations.py` | 33 章各两张（章首 + 章中锚点小节）+ 8 分部各一张 + 6 附录各一张 900×560 手绘概念图（`FA-002`），并写出 `assets/illustrations/manifest.json`；不承载工程数据。合并版正文尚未挂接这一层 |
| `minigfx.py` | 位图绘制（含 5×7 点阵字体）+ **手写 GIF89a/LZW 编码器**（差分帧 + 透明索引） |
| `gen_gifs.py` | 24 个教学 GIF（`led-blink`、`pwm-breath`、`uart-bits`、`i2c-timing`、`dma-ring`、`sar-adc` 等）；另有 24 张 `*-zh.gif` 由 `svg2gif.py` 生成，不走这个脚本 |
| `gen_videos.py` | **已停用。** 五帧 ASCII 幻灯。`make assets` 不调用它。直接运行会写出 `assets/video/chNN-*.gif`（自检会失败），`--patch-docs` 会改写章节里的讲解视频。要重放旧幻灯才设 `GEN_VIDEOS_I_KNOW=1` |
| `narration.py` | 第 00–28 章的分镜、口诀和旁白稿，输出 `assets/video/chNN-*.mp4` |
| `narration_ai.py` | AI 续集分镜。`NARRATED_MODULE=narration_ai` 时输出 `assets/video/chsNN-*.mp4` |
| `gen_narrated.py` | 讲解 MP4：晓晓配音、烧录进画面的字幕、SRT、海报；支持分镜专属 SVG/PNG |
| `storyboards.py` | 校验 `video/chNN/storyboard.json`，计算预计时间轴与三关键帧时长 |
| `gen_long_lesson.py` | 长课：三关键帧、章节标记、响度归一、实际成片联系表与媒体报告；源见 `video/README.md` |
| `svg2gif.py` | 把动画 SVG 采样成 `assets/gif/<名字>-zh.gif`（需本机 Chrome、Pillow） |
| `md2mp.py` | 把 `docs/NN-*.md` 和中文速查表转成公众号 HTML，写到 `wechat-mp/`（该目录不进 git） |
| `gen_mp_covers.py` | 从 `final-videos/` 的封面裁公众号头图，写到 `wechat-mp/covers/` |
| `gen_tietu.py` | 公众号竖版贴图，写到 `final-videos/`（该目录不进 git） |
| `gen_animations.py` | 动画总入口（自动跳过不存在的模块） |
| `check_assets.py` | 自检：SVG、教学 GIF 回验、实拍照片哈希/尺寸、正片 MP4、引脚图手册号、Wokwi/Renode 配置、Markdown 链接 |
| `audit_book.py` | ??????????PDF ???????????????????????????????? PDF ?? |
| `ethernet_soak.py` | 共享单调截止点的 TCP echo 长稳探针，以及 close/stall/delay 故障注入对端；协议与 24 h 验收见 `labs/ethernet-24h/` |

`wechat-mp/` 和 `final-videos/` 在根目录 `.gitignore` 里。克隆下来的仓库没有这两个目录；要跑公众号脚本，先在本机准备它们的输入（封面在 `final-videos/`）。目录怎么分，见 [STRUCTURE.md](../STRUCTURE.md)。

## 设计约定

第 46 章的 `ch46-reading-routes.svg` 与 `ch46-source-reading.svg` 由
`gen_reading_path.py` 通过 `svgkit.py` 生成，直接用于现行书稿。
两图使用 FA-029 几何关系图、IG-008 流程布局，沿用书内蓝/绿/赭/灰语义色；
画布宽 720px，最小字级 24px，长说明留在正文。它们是原创阅读示意，不是测量证据。

1. **自包含 SVG**：样式写在 `<style>` 里，动画只用 CSS `@keyframes` 或 SMIL，
   不含 `<script>`、外链资源、外部字体 —— 这样用 `<img>` 引用也能播放动画。
2. **深色卡片主题**：在 GitHub 亮色/暗色主题下都可读。
3. **教学 GIF 的文字只能是 ASCII**：`gen_gifs.py` 的位图字体只覆盖 5×7 英文字形。`*-zh.gif` 是 SVG 截帧，可以有中文，不要把它改回 ASCII。
4. **诚实标注**：所有图都是自绘/程序生成，页脚统一标注「自绘矢量图 · STM32 知识库」。

## 想加一张新图？

见 [CONTRIBUTING.md](../CONTRIBUTING.md) 第五节「新增一个动画的模板」。
