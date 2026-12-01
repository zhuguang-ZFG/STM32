# GPIO → RC → ADC · 20 秒 / 90 秒原理动画

用 **ngspice 真实仿真数据** 驱动 **Three.js 三维电路**，以 1280×720 设计坐标逐帧渲染中文讲解片；默认输出 20 秒版，`--long` 输出 90 秒合集版，`--1080p` 输出 1920×1080 发布母版，`--whiteboard` 输出字幕驱动的白板手绘版本。

## 电路与数据边界

- 网表：`netlist.cir`。理想 3.3 V GPIO 阶跃 + `R = 10 kΩ` + `C = 1 µF`，`τ = R × C = 10 ms`。
- 接线角色：**PB0 输出** 3.3 V 阶跃，**PA0 / ADC_IN0 高阻采样** 节点电压；两者是同一 MCU 的不同引脚，不是同一引脚自驱自采。画面右侧的 ADC 是逻辑块，不是第二颗芯片。
- ADC 只做理想模型：输入按高阻处理，**不在网表中加载**；12-bit、`Vref = 3.3 V`，`code = round(V / 3.3 × 4095)`。
- 关键点由 `tools/gen_gpio_rc_adc_video.py` 对照解析解校验，超出容差即失败：
  - `V(10 ms) = 2.086 V`（63.2%）
  - `V(15 ms) = 2.564 V` → `3181`
  - `V(50 ms) ≈ 3.278 V`（5τ）→ `4067`
- `data.js` 由生成器从 `response.csv` 写出：3D 页的曲线和读数由它驱动；白板页的 `ART` 线稿是示意图，但曲线游标、数值读数和时间映射由 SPICE 数据驱动。

## 依赖

| 依赖 | 用途 |
|---|---|
| `ngspice` 47 | 运行 `netlist.cir`，产出 `response.csv` |
| Node + `three` | 页面内 3D 电路；`three` 是根 `package.json` 的 devDependency |
| Playwright + Chromium | 逐帧调用 `window.renderAt(t)` 并截图 |
| `ffmpeg` / `ffprobe` | 合帧、混音、H.264/AAC、成片核验 |
| `edge-tts`（可选） | 在线中文配音；失败时使用本机 SAPI 中文语音并在报告中声明 |
| 自录 / 授权配音（发布用） | 五段音频放入 `video/gpio-rc-adc/narration/`，由 `GPIO_RC_TTS_ENGINE=files` 读取；该目录已 gitignore |
| Azure AI Speech（可选，发布用） | 本机设置 `AZURE_SPEECH_KEY` / `AZURE_SPEECH_REGION`，由 `GPIO_RC_TTS_ENGINE=azure` 生成；401/403 直接失败，不回退 |

> **发布注意**：`edge-tts` 走 Edge 在线朗读接口，Microsoft 未明确确认其公开/商用授权；对外发布（尤其商业用途）前请确认授权，或改用自录配音 / Azure AI Speech。AI 合成配音按 B 站规则需主动标注“AI配音/AI合成”。发布母版请走下面的 `files` 路径，报告会记录 `narration.engine` 与 `narration.label`。

```bash
npm install
python tools/gen_gpio_rc_adc_video.py --check
python tools/gen_gpio_rc_adc_video.py --check --1080p
python tools/gen_gpio_rc_adc_video.py --check --whiteboard --1080p
python tools/gen_gpio_rc_adc_video.py --check --long --whiteboard --1080p
```

`--check` 默认检查 7 个 1280×720 关键帧及同一时刻重渲染一致性；加 `--1080p` 时按 1920×1080 截图检查。白板模式额外校验 annotation 的语义分区、字幕关联、时间不重叠、未来区域零泄漏和结尾凝视；长版还会检查 90 秒时序、动态效果边界和 SPICE 曲线完成度。

## 成片

```bash
python tools/gen_gpio_rc_adc_video.py          # 1280×720
python tools/gen_gpio_rc_adc_video.py --1080p  # 1920×1080 发布母版 + B站封面
python tools/gen_gpio_rc_adc_video.py --whiteboard --1080p  # 20 秒白板手绘发布母版
python tools/gen_gpio_rc_adc_video.py --long --whiteboard --1080p  # 90 秒幽默科普合集版
```

产物写到 `final-videos/gpio-rc-adc/`（Git 忽略）：

- `gpio-rc-adc-20s.mp4` — 1280×720、30 fps、600 帧、H.264 + AAC
- `gpio-rc-adc-20s-1080p.mp4` — 1920×1080、30 fps、600 帧、H.264 + AAC，目标视频码率 6 Mbps
- `gpio-rc-adc-20s-whiteboard*.mp4` — 字幕驱动白板模式，可叠加 `--1080p`
- `gpio-rc-adc-20s*.srt` — 五段字幕
- `poster*.png`、`contact-sheet*.jpg`
- `bilibili-cover.png`、`bilibili-cover-whiteboard.png` — 1146×717 专用封面，含“AI 配音”标识
- `media-report*.json` — 时长/帧数/编码/码率核验、SPICE 校验点、配音实际语音、各产物 SHA-256
- `gpio-rc-adc-90s-whiteboard-1080p.mp4` — 90 秒、1920×1080、30 fps、2700 帧、H.264 + AAC
- `gpio-rc-adc-90s-whiteboard-1080p.srt` — 五段长版字幕
- `bilibili-cover-whiteboard-90s.png` — 90 秒版专用封面

### 授权配音（发布用）

90 秒发布母版不依赖 edge-tts。按 `storyboard-long.json` 的 `cues[].say` 录五段，放到 `video/gpio-rc-adc/narration/`（已 gitignore），文件名 `00-hook`、`01-rc`、`02-tau`、`03-sample`、`04-settle`，扩展名用任意 ffmpeg 可读格式：

```bash
GPIO_RC_TTS_ENGINE=files \
GPIO_RC_NARRATION_DIR=video/gpio-rc-adc/narration \
python tools/gen_gpio_rc_adc_video.py --long --whiteboard --1080p
```

- 缺段、空段或短于 0.5 s 直接失败，不会静默回退到在线 TTS。
- 报告 `narration.engine` 为 `files`；封面徽标默认 `授权配音`。若音源是 AI 合成（如 Azure AI Speech），设 `GPIO_RC_NARRATION_LABEL="AI 配音"` 并按 B 站规则标注。
- 录音超出 cue 窗口时会用 `atempo` 最多压到 1.6 倍；仍超出即失败。
- Windows cmd 用 `set VAR=...`，PowerShell 用 `$env:VAR='...'`。

### Azure AI Speech（可选）

如果已开通 Azure AI Speech，在本机设置 key 和 region（不要把 key 写进仓库或对话），再运行：

```bash
GPIO_RC_TTS_ENGINE=azure python tools/gen_gpio_rc_adc_video.py --long --whiteboard --1080p
```

- 音色、语速、音调默认读取 `storyboard-long.json`（`zh-CN-YunxiNeural`、`-4%`、`-2Hz`），可用 `GPIO_RC_TTS_VOICE` / `GPIO_RC_TTS_RATE` / `GPIO_RC_TTS_PITCH` 覆盖。
- 报告 `narration.engine` 为 `azure`，封面徽标为 `AI 配音`，按 B 站规则标注。
- 401/403 直接失败，不会静默回退到 edge-tts。

## 白板模式

白板模式参考 `srt-whiteboard-animation` 的工程约束，但保留本项目的 ngspice 数据、旁白和确定性渲染：

- `whiteboard.json` 是唯一分区标注源：五个语义区域与五段字幕一一对应，含整数像素区域、开始/持续时间、保护区。
- 每个区域只在自身时间窗内出现；允许掩码 = 区域减去后续区域和 `protectedRegions`，未开始区域不能提前露线。
- 每个区域先连续 `ink` 走线，再以轮廓扫描 `color` 添彩；所有区域共享持久画布，已画内容不消失；笔杆标识为“小电讲电路”。
- 结尾保留至少 500 ms 完整画面凝视；`window.renderAt(t)` 仍只由时间决定，便于逐帧渲染和回归检查。
- 动态效果包括电荷粒子、ADC 采样脉冲、SPICE 曲线游标、活动面板高亮、进度条和字幕入场；全部由 `renderAt(t)` 确定性计算。

白板页源文件是 `whiteboard.html` / `whiteboard.js`，短版标注是 `whiteboard.json`，90 秒版标注是 `whiteboard-long.json`；3D 页 `index.html` / `scene.js` 继续保留。长版采用“旁白先行 → 分镜/时序 → 音效 → 合成”的顺序，参考了 `video_explainer` 的工程管线。

网页源本身可检查：启动任意静态服务器后打开 `video/gpio-rc-adc/index.html`（`?capture=1` 关闭自动播放）。页面通过 import map 从根 `node_modules/three/build/` 加载 Three.js。

## 时间轴

`storyboard.json` 是唯一分镜源：五段 cue 连续覆盖 0–20 s，标题、字幕、要点、口播文本都在其中。画面只由 `renderAt(t)` 决定，不依赖真实时间；`--check` 会把同一时刻重渲染成相同像素。

电压时间轴是分段的：0–0.8 s GPIO 仍为低电平；0.8–3.8 s GPIO 已拉高但节点未充电（1.25–2.55 s 用红色 ADC 脉冲演示“立即采样”只得 0 码）；3.8–9.6 s 演示 0–10 ms，9.6–11.2 s 停在 τ；11.2–13.6 s 到 15 ms 采样点并停到 15.8 s；15.8–18.2 s 到 50 ms，随后停在 5τ，并在 ADC 读数下标出比 15 ms 高 886 码。每个关键读数都有独立的停留窗口。
