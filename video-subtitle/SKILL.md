---
name: video-subtitle
description: 从 B站/抖音/YouTube/快手/小红书/视频号 提取字幕或逐字稿：先探平台字幕轨，拿不到就本地 faster-whisper 出 srt/txt。
tools: tools.json
origin: user
---

# 视频字幕提取

一句话：**有字幕轨就抓，没有就本地转写；失败要能说清是「没登录」还是「真没字幕」。**

## 先判断，再动手
| 平台 | 字幕轨 | 最快路径 | 需要什么 |
|---|---|---|---|
| B站 | 有（UP 的 CC + 平台 AI 字幕） | `probe` → `subs` | **必须登录态**（SESSDATA）。匿名一定拿空 |
| YouTube | 有（人工 + 自动） | `probe` → `subs` | 多数匿名可拿；受限视频要 cookie |
| 抖音 | **没有** | `audio` → `asr` | 无 cookie 也能下音频 |
| 快手 / 小红书 | 基本没有 | `audio` → `asr` | 多数要 cookie |
| 微信视频号 | **没有公开入口、也没有字幕轨** | **录系统声音** → `asr` | 不需要链接/证书/登录 |

**不要跳过 `probe` 直接跑 `asr`**——有字幕轨时抓字幕是秒级、质量高于任何 ASR，跑 ASR 是纯浪费。

## 安装（一次性）
`action=setup` 建独立 venv（默认 `%LOCALAPPDATA%\rsi-subtitle\venv`），装新版 yt-dlp + 钉死的 ct2/faster-whisper。

**必须显式指定解释器**：`{"args":{"action":"setup","python":"D:\\anaconda3\\python.exe"}}`——
默认的 `runtime-env\python\python.exe` **没有 `venv` 模块**，直接 `VENV_FAILED`（本机实测）。

**工具输入是 stdin 上的 JSON**，不要用 `echo` 拼（Windows 吃掉引号）：`python skills/video-subtitle/exec_subtitle.py < args.json`。

为什么独立 venv 且钉版本（实测）：`pip install --target` 会顶掉全局 numpy（顺手把 torch 搞成
`Failed to initialize NumPy`），且缺 `pkg_resources`；`ctranslate2==4.9.1` 加载即崩（`CT2_FORCE_CPU_ISA` 全试过）。
钉 `ctranslate2==4.5.0` + `faster-whisper==1.0.3`（后者还缺 `requests`）。

## 四个子命令（可单跑、可组合）
统一协议：吃 `{"args":{...}}` 回 `{"ok":true,"result":...}` 或 `{"ok":false,"error":{"code","message"}}`。

### 1. `probe` —— 先问平台有没有字幕
`action=probe url=... [cookies=...]` → `subtitle_track` ∈ `platform` / `none-anonymous` / `none` / `unknown`，附 `logical_next`。
`none-anonymous` = 「现在拿不到，不代表没有——多半是没登录」。
### 2. `subs` —— 抓平台字幕（质量最高，优先）
`action=subs url=... [cookies=...] [name=...]` → `xxx.srt` + `xxx.txt`，回 `cues`/`chars`。

- `NEED_LOGIN` = 有字幕但网关在登录态后 → 拿 cookies.txt 重跑
- `NO_SUBTITLE_TRACK` = 这视频真没字幕轨 → 走 `audio` → `asr`
- `SUBTITLE_TOO_SHORT` = 拿到文件但 **< 50 字** → 视为无字幕，走 ASR

阈值是防「静默成功」：yt-dlp 有时产出只有一个 cue 甚至空的 vtt，不设阈值会把垃圾当成品交付。
**抓字幕时不能加 `--no-warnings`**：`WARNING: [BiliBili] Subtitles are only available when logged in` 是区分 `NEED_LOGIN` 与 `NO_SUBTITLE_TRACK` 的唯一可靠信号。

### 3. `audio` —— 抽音频（匿名可走）
`action=audio url=... [start=秒] [end=秒] [name=...]` → 16kHz 单声道 wav，并 `ffprobe` 回读校验。
短样片用 `start/end`（内部走 `--download-sections` + `--force-keyframes-at-cuts`），比下整片快一个量级。

### 4. `asr` —— 本地转写
`action=asr audio=<wav> [model=small] [language=zh] [vad=false] [detach=true]` → `xxx.srt`/`.txt`/`.json`。

**`vad` 默认关，不要随手打开**：`vad_filter=true` 触发 Silero ONNX VAD，本机表现为「打印 `model-ready` 之后立刻 `0xC0000005`」——看着像模型崩，其实是 VAD 那条路径崩（同一 wav、同一 venv，只改这一个参数：`false` → exit 0 / 24 segs；`true` → exit 3221225477）。

模型按质量选：`tiny`(75MB，专名必错，**只验链路**) < `small`(461MB，**默认交付**) < `medium`+(>1GB，算力够就用)。

首次跑要下模型，可能很慢 → 长音频一律 `detach=true`，用 `action=status` 轮询。
**`small` 权重在本机下不动**：`hf-mirror` 的 xet 协议会卡在 383 MB 不动。改从 ModelScope 拉
（sha256 与 HF 完全一致，实测 3.5 MB/s）：
`curl -L -o model.bin https://modelscope.cn/models/pengzhendong/faster-whisper-small/resolve/master/model.bin`
（连同 `config.json`/`tokenizer.json`/`vocabulary.txt`）放进
`%LOCALAPPDATA%\rsi-subtitle\models\models--Systran--faster-whisper-small\snapshots\<hash>\` 即可；**别用 `curl -C -` 跨源续传**，sha256 会不匹配。

### 5. `run` —— 一条命令走完整流水线
`action=run url=... [cookies/start/end/model/detach]`：`probe → 有字幕就 subs（成功即返回）→ 否则 audio → asr`，返回体 `route` 说明走了哪条路。
`action=status [job=...]` 看后台任务；`action=doctor` 体检 yt-dlp 版本 / ffmpeg / venv / 已缓存模型。

## 凭证：说清楚，不假装不需要
**B站字幕 = SESSDATA 登录态。** 本机实测：`api.bilibili.com/x/player/v2` 匿名返回 `subtitles: []` + `need_login_subtitle: true`；热门榜 25 条 **0 条**有字幕（其中 4 条 `need_login_subtitle=false` 但字幕仍空 —— **「不需要登录」≠「有字幕」**）。

**别指望 `--cookies-from-browser`**（本机三种全失败）：`edge` → `Could not copy Chrome cookie database`（DB 被锁）；
`chrome` → `Failed to decrypt with DPAPI`（新版 app-bound 加密）；`firefox` → `could not find firefox cookies database`。
正确引导是**让用户用浏览器扩展导出 `cookies.txt`**（Get cookies.txt LOCALLY 之类），再 `cookies=<路径>`。

## 视频号：拿不到链接也能出逐字稿
**实测结论**：网页版纯 JS 壳，匿名只拿得到元数据+封面，**没有播放地址、也没有字幕轨**。
所以别纠结「先拿到链接」——拿到链接也不会有字幕。正确姿势反过来：
**让电脑把声音放出来 → 录系统声音回环 → 本地 ASR**，不需要链接、证书、登录。

```bash
python outputs/rec_system_audio.py --list                    # 0) 看 loopback 设备
python outputs/rec_system_audio.py -o v.wav --seconds 180    # 1) 微信里播，同时录
python skills/video-subtitle/exec_subtitle.py < asr_in.json  # 2) 转写
# asr_in.json = {"args":{"action":"asr","audio":"D:\\...\\v.wav","model":"small","language":"zh"}}
```
实测（2026-12-04）：播 440 Hz → 录回 **439.9 Hz**；播中文 TTS 两句 → 录 9.00 s → `small` 转出
「今天我们来聊一聊视频号怎么提取**字幕** / 这是一个测试**句子**」，**与原句逐字一致**（同一 wav 用 `tiny`
会听成「资诺 / 剧则」，所以正式交付必须 `small`）。脚本依赖 `pyaudiowpatch` + `numpy`。

**三个坑（别"优化"掉）**：
1. **必须跟随当前默认输出设备**，不能取第一个 loopback——本机 Realtek idx=16 / 蓝牙 idx=17，戴蓝牙时录 Realtek 就是 **0 帧**。
2. **安静时别同步 `stream.read()`**：WASAPI 回环没声音时不送帧，`read()` 永久阻塞（"脚本卡死"的真因）→ daemon 线程读 + 主线程计时 + 写完 `os._exit`。
3. **`p.open(input=True)` 已启动流，再调 `start_stream()` 会弄坏它**（只读到第 1 块就 `Stream is stopped`）；**回调模式在本机回环上 0 触发**（实测 9 秒 0 帧）。

**视频号本身**：短链 `https://weixin.qq.com/sph/<11位id>` 对任何 id 都只回同一个 **2733 字节** JS 壳；
11 位 id 是独立短码空间（`AoPX5bEBDd==` 解出 7 字节），与 8 字节 `oid` 不能互转。匿名唯一能用的是
`POST .../finder-preview/api/feed/get_feed_info`（带 `Origin`+`Referer`+JSON，`{"baseReq":{"generalToken":""},"shortUri":"<id>"}`
→ 201 元数据+封面，**无 videoUrl、无字幕**）。本 skill 只做 `probe` 回 `none-anonymous` 并引导走录音；
**不装根证书、不跑 MITM、不改 `engineConfig.json`**（`ltaoo/wx_channels_download` 需要这些，属用户自担风险）。
完整取证见 `outputs/wechat-channels-links-research.md`。

## 硬字幕 OCR（画面里烧死的字幕）
只在「没有人声」或「音轨被音乐盖住」时才走，不在本 skill 内实现：
`YaoFANGUK/video-subtitle-extractor`（PaddleOCR + 关键帧）：「关键帧 → 文本区检测 → OCR → 去重出 srt」。

## 排查顺序（照这个查，别跳）
1. `doctor` —— yt-dlp 太旧？ffmpeg 在不在？venv 建了没？
2. `probe` —— `platform` 就别浪费算力；`none-anonymous` + B站 = **就是没登录**；`unknown` = 连元数据都拿不到，看 `notes`。
3. `subs` 的 code —— 三选一，含义完全不同（见上）。
4. `asr` 崩了 —— 「`model-ready` 之后崩」= VAD，关掉；「加载模型就崩」= ct2 版本，降级。出空文本 = 没人声或 `language` 传错，用 `start/end` 截 30 秒人声段先验。

## 验收（交活前过这两条）
1. `srt` 存在，能读到 ≥1 条带 `-->` 的 cue；`chars` 合理（**每分钟语音约 150–250 字**，偏离说明截错段或转写坏了）；时间戳单调递增、末条 `end` ≤ 音频时长。
2. 交付时**说明走了哪条路线**（平台字幕 / ASR / 哪个模型）——质量差别就来自这里。

## 触发范围（完整描述）

> 目录页只保留一句摘要（单条 120 字符预算，见 `runtime/crates/agent-loop/src/skills.rs`
> 的 `clamp_desc`）。以下是原先写在 frontmatter `description` 里的全文，逐字保留：

从 B站/抖音/YouTube/快手/小红书/视频号 提取字幕或逐字稿：先探平台字幕轨（B站需登录态），拿不到就抽音频跑本地 faster-whisper 出 srt/txt。含本机实测的 VAD 段错误、cookies-from-browser 全失效、字数<50 判无字幕三条硬判据。
