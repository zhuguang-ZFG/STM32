# GPIO → RC → ADC · 20 秒原理动画

用 **ngspice 真实仿真数据** 驱动 **Three.js 三维电路**，逐帧渲染 1280×720 / 30 fps 的 20 秒中文讲解片。

## 电路与数据边界

- 网表：`netlist.cir`。理想 3.3 V GPIO 阶跃 + `R = 10 kΩ` + `C = 1 µF`，`τ = R × C = 10 ms`。
- 接线角色：**PB0 输出** 3.3 V 阶跃，**PA0 / ADC_IN0 高阻采样** 节点电压；两者是同一 MCU 的不同引脚，不是同一引脚自驱自采。画面右侧的 ADC 是逻辑块，不是第二颗芯片。
- ADC 只做理想模型：输入按高阻处理，**不在网表中加载**；12-bit、`Vref = 3.3 V`，`code = round(V / 3.3 × 4095)`。
- 关键点由 `tools/gen_gpio_rc_adc_video.py` 对照解析解校验，超出容差即失败：
  - `V(10 ms) = 2.086 V`（63.2%）
  - `V(15 ms) = 2.564 V` → `3181`
  - `V(50 ms) ≈ 3.278 V`（5τ）→ `4067`
- `data.js` 由生成器从 `response.csv` 写出，页面不内置手写曲线。

## 依赖

| 依赖 | 用途 |
|---|---|
| `ngspice` 47 | 运行 `netlist.cir`，产出 `response.csv` |
| Node + `three` | 页面内 3D 电路；`three` 是根 `package.json` 的 devDependency |
| Playwright + Chromium | 逐帧调用 `window.renderAt(t)` 并截图 |
| `ffmpeg` / `ffprobe` | 合帧、混音、H.264/AAC、成片核验 |
| `edge-tts`（可选） | 在线中文配音；失败时使用本机 SAPI 中文语音并在报告中声明 |

> **发布注意**：`edge-tts` 走 Edge 在线朗读接口，Microsoft 未明确确认其公开/商用授权；对外发布（尤其商业用途）前请确认授权，或改用自录配音 / Azure AI Speech。AI 合成配音按 B 站规则需主动标注“AI配音/AI合成”。

```bash
npm install
python tools/gen_gpio_rc_adc_video.py --check
```

`--check` 只跑 ngspice、校验 τ/采样点、检查页面排版、7 个 1280×720 关键帧及同一时刻重渲染一致性，输出到 `.temp/gpio-rc-adc/check/`，不生成成片。

## 成片

```bash
python tools/gen_gpio_rc_adc_video.py
```

产物写到 `final-videos/gpio-rc-adc/`（Git 忽略）：

- `gpio-rc-adc-20s.mp4` — 1280×720、30 fps、600 帧、H.264 + AAC
- `gpio-rc-adc-20s.srt` — 五段字幕
- `poster.png`、`contact-sheet.jpg`
- `media-report.json` — 时长/帧数/编码核验、SPICE 校验点、配音实际语音、各产物 SHA-256

网页源本身可检查：启动任意静态服务器后打开 `video/gpio-rc-adc/index.html`（`?capture=1` 关闭自动播放）。页面通过 import map 从根 `node_modules/three/build/` 加载 Three.js。

## 时间轴

`storyboard.json` 是唯一分镜源：五段 cue 连续覆盖 0–20 s，标题、字幕、要点、口播文本都在其中。画面只由 `renderAt(t)` 决定，不依赖真实时间；`--check` 会把同一时刻重渲染成相同像素。

电压时间轴是分段的：0–0.8 s GPIO 仍为低电平；0.8–3.8 s GPIO 已拉高但节点未充电（1.25–2.55 s 用红色 ADC 脉冲演示“立即采样”只得 0 码）；3.8–9.6 s 演示 0–10 ms，9.6–11.2 s 停在 τ；11.2–13.6 s 到 15 ms 采样点并停到 15.8 s；15.8–18.2 s 到 50 ms，随后停在 5τ，并在 ADC 读数下标出比 15 ms 高 886 码。每个关键读数都有独立的停留窗口。
