#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""video-subtitle executor.

Protocol: read one JSON {"args": {...}} from stdin, print one JSON
{"ok": true, "result": ...} | {"ok": false, "error": {"code","message"}} to stdout.

Actions
  doctor   environment report
  setup    create isolated venv (yt-dlp + pinned ctranslate2/faster-whisper)
  probe    platform + subtitle availability for a URL
  subs     download platform subtitle track (needs login cookies)
  audio    extract 16k mono wav with yt-dlp + ffmpeg
  asr      transcribe audio -> srt/txt/json (faster-whisper in the venv)
  run      probe -> subs -> (fallback) audio -> asr
  status   list/inspect detached jobs
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid

HOME = os.environ.get("SUBTITLE_HOME") or os.path.join(
    os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "rsi-subtitle")
VENV = os.path.join(HOME, "venv")
VPY = os.path.join(VENV, "Scripts", "python.exe")
JOBS = os.path.join(HOME, "jobs")
MODELS = os.path.join(HOME, "models")
DOWNLOADS = os.path.join(HOME, "downloads")

# Pinned: ctranslate2 4.9.x segfaults (0xC0000005) on this class of machine;
# 4.5.0 + faster-whisper 1.0.3 is the verified-working pair.
CT2_PIN = "ctranslate2==4.5.0"
FW_PIN = "faster-whisper==1.0.3"
PIP_INDEX = os.environ.get("SUBTITLE_PIP_INDEX", "https://pypi.tuna.tsinghua.edu.cn/simple")
HF_ENDPOINT = os.environ.get("SUBTITLE_HF_ENDPOINT", "https://hf-mirror.com")

SUBLANGS = "zh-Hans,zh-CN,zh,zh-Hant,ai-zh,en,en-US"
MIN_CHARS = 50  # fewer than this = treat as "no subtitle"


# ---------------------------------------------------------------- plumbing
def die(code, message):
    print(json.dumps({"ok": False, "error": {"code": code, "message": message}},
                     ensure_ascii=False))
    sys.exit(0)


def ok(result):
    print(json.dumps({"ok": True, "result": result}, ensure_ascii=False))
    sys.exit(0)


def ensure_dirs():
    for d in (HOME, JOBS, MODELS, DOWNLOADS):
        os.makedirs(d, exist_ok=True)


def run(cmd, timeout=300, env=None, cwd=None):
    e = dict(os.environ)
    if env:
        e.update(env)
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout, env=e, cwd=cwd,
                           stdin=subprocess.DEVNULL)
        return {"code": p.returncode,
                "out": p.stdout.decode("utf-8", "replace"),
                "err": p.stderr.decode("utf-8", "replace")}
    except subprocess.TimeoutExpired:
        return {"code": -1, "out": "", "err": "TIMEOUT after %ss" % timeout}
    except FileNotFoundError as ex:
        return {"code": -2, "out": "", "err": "not found: %s" % ex}


def ytdlp_cmd(args):
    """Prefer the venv's yt-dlp (pinned, new); fall back to PATH."""
    exe = os.path.join(VENV, "Scripts", "yt-dlp.exe")
    if os.path.exists(exe):
        return [exe] + args
    sys_exe = shutil.which("yt-dlp")
    if sys_exe:
        return [sys_exe] + args
    return [sys.executable, "-m", "yt_dlp"] + args


def ffmpeg_ok():
    return shutil.which("ffmpeg") is not None


# ---------------------------------------------------------------- subtitles
def parse_ts(s):
    s = s.strip().replace(",", ".")
    parts = s.split(":")
    try:
        if len(parts) == 3:
            h, m, sec = parts
        elif len(parts) == 2:
            h, (m, sec) = 0, parts
        else:
            return 0.0
        return int(h) * 3600 + int(m) * 60 + float(sec)
    except Exception:
        return 0.0


def fmt_ts(t):
    if t < 0:
        t = 0
    ms = int(round((t - int(t)) * 1000))
    s = int(t)
    return "%02d:%02d:%02d,%03d" % (s // 3600, (s % 3600) // 60, s % 60, ms)


def parse_vtt(text):
    cues = []
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        lines = [ln for ln in block.split("\n") if ln.strip()]
        if not lines:
            continue
        idx = next((i for i, ln in enumerate(lines) if "-->" in ln), None)
        if idx is None:
            continue
        try:
            a, b = lines[idx].split("-->")[:2]
            start, end = parse_ts(a.split()[0]), parse_ts(b.split()[0])
        except Exception:
            continue
        body = []
        for ln in lines[idx + 1:]:
            ln = re.sub(r"<[^>]+>", "", ln).strip()
            if ln and ln not in body:
                body.append(ln)
        if not body:
            continue
        txt = " ".join(body)
        # bilibili AI subs emit progressive duplicates: keep only new tail
        if cues and txt == cues[-1][2]:
            continue
        cues.append((start, end, txt))
    return cues


def parse_srt(text):
    cues = []
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        lines = [ln for ln in block.split("\n") if ln.strip()]
        idx = next((i for i, ln in enumerate(lines) if "-->" in ln), None)
        if idx is None:
            continue
        a, b = lines[idx].split("-->")[:2]
        body = " ".join(ln.strip() for ln in lines[idx + 1:])
        body = re.sub(r"<[^>]+>", "", body).strip()
        if body:
            cues.append((parse_ts(a), parse_ts(b), body))
    return cues


def write_outputs(cues, stem):
    srt = os.path.join(DOWNLOADS, stem + ".srt")
    txt = os.path.join(DOWNLOADS, stem + ".txt")
    with open(srt, "w", encoding="utf-8") as f:
        for i, (a, b, t) in enumerate(cues, 1):
            f.write("%d\n%s --> %s\n%s\n\n" % (i, fmt_ts(a), fmt_ts(b), t))
    with open(txt, "w", encoding="utf-8") as f:
        f.write("\n".join(t for _, _, t in cues))
    return srt, txt, sum(len(t) for _, _, t in cues)


# ---------------------------------------------------------------- actions
def action_doctor(args):
    ensure_dirs()
    ytdlp = ytdlp_cmd(["--version"])
    r = run(ytdlp, timeout=90)
    ff = run(["ffmpeg", "-version"], timeout=30)
    info = {
        "home": HOME,
        "venv_exists": os.path.exists(VPY),
        "yt_dlp": (r["out"] or r["err"]).strip().splitlines()[0] if (r["out"] or r["err"]) else "MISSING",
        "yt_dlp_source": "venv" if os.path.exists(os.path.join(VENV, "Scripts", "yt-dlp.exe")) else "PATH",
        "ffmpeg": ff["out"].splitlines()[0] if ff["code"] == 0 else "MISSING",
        "models_cached": sorted(os.listdir(MODELS)) if os.path.isdir(MODELS) else [],
        "pip_index": PIP_INDEX,
    }
    if info["yt_dlp"] and info["yt_dlp"][:4].isdigit():
        try:
            year = int(info["yt_dlp"].split(".")[0])
            if year < 2024:
                info["warning"] = ("系统 yt-dlp 太旧（%s），B站 WBI 签名/字幕逻辑会失效。"
                                   "先跑 action=setup 装新版到独立 venv。" % info["yt_dlp"])
        except ValueError:
            pass
    ok(info)


def action_setup(args):
    ensure_dirs()
    if not os.path.exists(VPY):
        base = args.get("python") or sys.executable
        if not os.path.exists(base):
            base = shutil.which("python") or sys.executable
        r = run([base, "-m", "venv", VENV], timeout=300)
        if r["code"] != 0 or not os.path.exists(VPY):
            die("VENV_FAILED", "创建 venv 失败: %s\n%s" % (r["out"][-800:], r["err"][-800:]))
    steps = []
    for pkg in (["yt-dlp"], [CT2_PIN, FW_PIN, "requests"]):
        cmd = [VPY, "-m", "pip", "install", "--no-input", "-i", PIP_INDEX] + pkg
        r = run(cmd, timeout=900)
        steps.append({"pkgs": pkg, "code": r["code"],
                      "tail": (r["out"] + r["err"]).strip().splitlines()[-3:]})
        if r["code"] != 0:
            die("PIP_FAILED", "安装 %s 失败: %s" % (pkg, (r["out"] + r["err"])[-1500:]))
    v = run([VPY, "-c", "import ctranslate2,faster_whisper;print(ctranslate2.__version__, faster_whisper.__version__)"],
            timeout=120)
    ok({"venv": VENV, "steps": steps, "versions": v["out"].strip() or v["err"][-300:]})


PLATFORM_HINTS = {
    "bilibili.com": "bilibili",
    "b23.tv": "bilibili",
    "douyin.com": "douyin",
    "iesdouyin.com": "douyin",
    "tiktok.com": "tiktok",
    "youtube.com": "youtube",
    "youtu.be": "youtube",
    "channels.weixin.qq.com": "wechat_channels",
    "kuaishou.com": "kuaishou",
    "xiaohongshu.com": "xiaohongshu",
    "xhslink.com": "xiaohongshu",
}


def detect_platform(url):
    low = url.lower()
    for k, v in PLATFORM_HINTS.items():
        if k in low:
            return v
    return "unknown"


def cookies_args(args):
    out = []
    if args.get("cookies"):
        out += ["--cookies", args["cookies"]]
    elif args.get("cookies_from_browser"):
        out += ["--cookies-from-browser", args["cookies_from_browser"]]
    return out


def action_probe(args):
    url = args.get("url")
    if not url:
        die("NO_URL", "缺少 url")
    ensure_dirs()
    plat = detect_platform(url)
    res = {"platform": plat, "url": url, "subtitle_track": "unknown", "notes": []}

    if plat == "wechat_channels":
        res["subtitle_track"] = "none"
        res["notes"].append("视频号无公开内容接口、无字幕轨；只能 MITM 解密下载（见 wx_channels_download）后走 audio+asr。")
        ok(res)

    r = run(ytdlp_cmd(["-J", "--no-warnings", "--skip-download"] + cookies_args(args) + [url]),
            timeout=180)
    if r["code"] != 0:
        res["subtitle_track"] = "unknown"
        res["notes"].append("yt-dlp 取元数据失败：" + (r["err"].strip().splitlines() or ["?"])[-1])
        res["logical_next"] = "换 --cookies 重试，或直接 action=audio 抽音频走 asr。"
        ok(res)

    try:
        meta = json.loads(r["out"])
    except Exception:
        die("BAD_JSON", "yt-dlp -J 输出不是 JSON")

    subs = meta.get("subtitles") or {}
    autos = meta.get("automatic_captions") or {}
    real = {k: v for k, v in subs.items() if k != "danmaku"}
    real_auto = {k: v for k, v in autos.items() if k != "danmaku"}
    res.update({
        "title": meta.get("title"),
        "duration_secs": meta.get("duration"),
        "uploader": meta.get("uploader"),
        "extractor": meta.get("extractor_key"),
        "subtitle_langs": sorted(real.keys()),
        "auto_caption_langs": sorted(real_auto.keys()),
        "danmaku_only": (sorted(subs.keys()) == ["danmaku"]) if subs else False,
    })
    if real or real_auto:
        res["subtitle_track"] = "platform"
        res["logical_next"] = "action=subs（带同样的 cookies）直接取字幕，零 ASR 成本。"
    else:
        res["subtitle_track"] = "none-anonymous"
        if plat == "bilibili":
            res["notes"].append("B站匿名一定拿不到字幕（api/x/player/v2 返回 need_login_subtitle=true）。"
                                "有登录态才会出现 ai-zh 等条目。")
        res["logical_next"] = "带 --cookies（SESSDATA）重跑 probe；仍未登录态则 action=audio -> action=asr。"
    ok(res)


def action_subs(args):
    url = args.get("url")
    if not url:
        die("NO_URL", "缺少 url")
    ensure_dirs()
    stem = args.get("name") or re.sub(r"[^0-9A-Za-z._-]+", "_", url)[-60:] or "subs"
    before = set(os.listdir(DOWNLOADS))
    # NOTE: no --no-warnings here — the "subtitles are only available when logged in"
    # warning is the ONLY reliable signal that the platform gate is login, not absence.
    cmd = ytdlp_cmd(["--skip-download", "--write-subs", "--write-auto-subs",
                     "--sub-langs", SUBLANGS, "--sub-format", "vtt",
                     "-o", os.path.join(DOWNLOADS, stem + ".%(ext)s")]
                    + cookies_args(args) + [url])
    r = run(cmd, timeout=300)
    new = [f for f in os.listdir(DOWNLOADS) if f not in before and f.endswith(".vtt")]
    if not new:
        blob = (r["err"] + "\n" + r["out"]).lower()
        tail = (r["err"] or r["out"]).strip().splitlines()[-2:]
        if "logged in" in blob or "login" in blob and "subtitle" in blob:
            die("NEED_LOGIN",
                "平台有字幕但必须登录（yt-dlp: subtitles are only available when logged in）。"
                "请提供 cookies.txt（浏览器装 Get cookies.txt 扩展导出，B站关键是 SESSDATA），"
                "再用 cookies=/path/to/cookies.txt 重跑。yt-dlp 尾部: %s" % " | ".join(tail))
        if "no subtitles for the requested languages" in blob:
            die("NO_SUBTITLE_TRACK",
                "该视频确实没有字幕轨（含 AI 字幕）。走 action=audio -> action=asr。"
                "yt-dlp 尾部: %s" % " | ".join(tail))
        die("NO_SUBTITLE_FILE", "没有产出任何 .vtt。yt-dlp 尾部: %s" % " | ".join(tail))

    best = None
    for f in new:
        text = open(os.path.join(DOWNLOADS, f), encoding="utf-8", errors="replace").read()
        cues = parse_vtt(text)
        chars = sum(len(t) for _, _, t in cues)
        if best is None or chars > best[2]:
            best = (f, cues, chars)
    f, cues, chars = best
    if chars < MIN_CHARS:
        die("SUBTITLE_TOO_SHORT",
            "%s 只有 %d 字（阈值 %d），视为无字幕。走 action=audio -> action=asr。" % (f, chars, MIN_CHARS))
    srt, txt, chars = write_outputs(cues, stem)
    ok({"source_vtt": os.path.join(DOWNLOADS, f), "srt": srt, "txt": txt,
        "cues": len(cues), "chars": chars, "yt_dlp_code": r["code"]})


def action_audio(args):
    url = args.get("url")
    if not url:
        die("NO_URL", "缺少 url")
    ensure_dirs()
    if not ffmpeg_ok():
        die("NO_FFMPEG", "找不到 ffmpeg，请先装（winget install Gyan.FFmpeg 或 choco install ffmpeg）。")
    stem = args.get("name") or "audio_%s" % uuid.uuid4().hex[:8]
    section = []
    if args.get("start") is not None or args.get("end") is not None:
        s = args.get("start") or 0
        e = args.get("end") or "inf"
        section = ["--download-sections", "*%s-%s" % (s, e), "--force-keyframes-at-cuts"]
    wav = os.path.join(DOWNLOADS, stem + ".wav")
    cmd = ytdlp_cmd(["--no-warnings", "-f", "bestaudio"] + section +
                    ["-x", "--audio-format", "wav",
                     "--postprocessor-args", "-ar 16000 -ac 1",
                     "-o", os.path.join(DOWNLOADS, stem + ".%(ext)s")]
                    + cookies_args(args) + [url])
    r = run(cmd, timeout=args.get("timeout") or 900)
    if not os.path.exists(wav):
        die("AUDIO_FAILED", "没有产出 wav。yt-dlp 尾部: %s"
            % " | ".join((r["err"] or r["out"]).strip().splitlines()[-3:]))
    probe = run(["ffprobe", "-v", "error", "-show_entries",
                 "stream=sample_rate,channels", "-of", "default=nw=1", wav], timeout=60)
    ok({"wav": wav, "bytes": os.path.getsize(wav),
        "probe": probe["out"].strip() or probe["err"][:200]})


ASR_SCRIPT = r'''
import json, sys, time
from faster_whisper import WhisperModel
cfg = json.load(open(sys.argv[1], encoding="utf-8"))
t0 = time.time()
m = WhisperModel(cfg["model"], device="cpu", compute_type="int8",
                 cpu_threads=cfg.get("threads", 4), download_root=cfg["models"])
print("model-ready %.1fs" % (time.time()-t0), flush=True)
segs, info = m.transcribe(cfg["audio"], language=cfg.get("language") or None,
                          beam_size=cfg.get("beam", 5),
                          vad_filter=bool(cfg.get("vad", False)))
out = []
for s in segs:
    txt = s.text.strip()
    if txt:
        out.append([round(s.start, 2), round(s.end, 2), txt])
        print("%.2f %.2f %s" % (s.start, s.end, txt), flush=True)
json.dump({"language": info.language, "duration": info.duration, "segments": out},
          open(cfg["json"], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("DONE %.1fs segs=%d" % (time.time()-t0, len(out)), flush=True)
'''


def action_asr(args, detach=False):
    audio = args.get("audio")
    if not audio or not os.path.exists(audio):
        die("NO_AUDIO", "audio 文件不存在: %s" % audio)
    if not os.path.exists(VPY):
        die("NO_VENV", "ASR 需要独立 venv，先跑 action=setup（一次性，装 yt-dlp + faster-whisper 到 %s）。" % VENV)
    ensure_dirs()
    stem = args.get("name") or os.path.splitext(os.path.basename(audio))[0] + "_asr"
    cfg = {
        "model": args.get("model") or "small",
        "audio": os.path.abspath(audio),
        "models": MODELS,
        "language": args.get("language") or "zh",
        "beam": int(args.get("beam") or 5),
        "vad": bool(args.get("vad", False)),
        "threads": int(args.get("threads") or (os.cpu_count() or 4)),
        "json": os.path.join(DOWNLOADS, stem + ".json"),
    }
    cfg_path = os.path.join(JOBS, stem + ".cfg.json")
    json.dump(cfg, open(cfg_path, "w", encoding="utf-8"), ensure_ascii=False)
    script = os.path.join(JOBS, "_asr.py")
    open(script, "w", encoding="utf-8").write(ASR_SCRIPT)
    env = {"KMP_DUPLICATE_LIB_OK": "TRUE", "HF_ENDPOINT": HF_ENDPOINT,
           "HF_HUB_DISABLE_SYMLINKS_WARNING": "1"}
    cmd = [VPY, script, cfg_path]

    if detach:
        log_path = os.path.join(JOBS, stem + ".log")
        log = open(log_path, "w", encoding="utf-8")
        e = dict(os.environ)
        e.update(env)
        p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, env=e,
                             creationflags=0x00000008 | 0x00000200 if os.name == "nt" else 0)
        return {"job": stem, "pid": p.pid, "log": log_path, "json": cfg["json"],
                "note": "后台转写中。用 action=status job=%s 轮询。" % stem}

    r = run(cmd, timeout=args.get("timeout") or 3600, env=env)
    if r["code"] == 3221225477 or r["code"] == -1073741819:
        # Two known causes, both verified on this machine:
        #  a) vad_filter=True -> Silero ONNX VAD segfaults (0xC0000005) right after "model-ready"
        #  b) ctranslate2 >= 4.6 binary incompatibility -> segfault on model load
        hint = ("重试时传 vad=false（本机 Silero ONNX VAD 会段错误，这是已知问题）。"
                if cfg.get("vad") else
                "若是 ctranslate2 版本问题，执行 `%s -m pip install %s %s` 后重试。" % (VPY, CT2_PIN, FW_PIN))
        die("ASR_SEGFAULT",
            "转写子进程段错误退出（0xC0000005）。日志尾部: %s。%s"
            % (" | ".join((r["out"] + r["err"]).strip().splitlines()[-2:]), hint))
    if not os.path.exists(cfg["json"]):
        die("ASR_FAILED", "转写没有产出 JSON（exit=%s）。输出尾部: %s"
            % (r["code"], (r["out"] + r["err"]).strip().splitlines()[-4:]))
    data = json.load(open(cfg["json"], encoding="utf-8"))
    cues = [(s[0], s[1], s[2]) for s in data["segments"]]
    srt, txt, chars = write_outputs(cues, stem)
    if chars < 10:
        die("ASR_EMPTY", "ASR 跑完但没有文本（%d 字）。多半是这段音频没有人声，或语言参数不对。" % chars)
    ok({"srt": srt, "txt": txt, "segments": len(cues), "chars": chars,
        "detected_language": data.get("language"), "duration": data.get("duration")})


def action_status(args):
    ensure_dirs()
    jobs = []
    for f in sorted(os.listdir(JOBS)):
        if not f.endswith(".log"):
            continue
        stem = f[:-4]
        log_path = os.path.join(JOBS, f)
        body = open(log_path, encoding="utf-8", errors="replace").read()
        done = "DONE " in body
        crashed = "Traceback" in body
        jobs.append({
            "job": stem,
            "state": "done" if done else ("crashed" if crashed else "running"),
            "tail": body.strip().splitlines()[-4:],
            "srt": os.path.join(DOWNLOADS, stem + ".srt") if done else None,
        })
    want = args.get("job")
    if want:
        jobs = [j for j in jobs if j["job"] == want] or jobs
    ok({"jobs": jobs[-20:]})


def action_run(args, detach=False):
    url = args.get("url")
    if not url:
        die("NO_URL", "缺少 url")
    steps = []
    # 1) probe
    r = run(ytdlp_cmd(["-J", "--no-warnings", "--skip-download"] + cookies_args(args) + [url]),
            timeout=180)
    plat = detect_platform(url)
    have_subs = False
    if r["code"] == 0:
        try:
            meta = json.loads(r["out"])
            subs = {k: v for k, v in (meta.get("subtitles") or {}).items() if k != "danmaku"}
            autos = {k: v for k, v in (meta.get("automatic_captions") or {}).items() if k != "danmaku"}
            have_subs = bool(subs or autos)
            steps.append({"step": "probe", "platform": plat,
                          "subtitle_langs": sorted(set(subs) | set(autos))})
        except Exception:
            steps.append({"step": "probe", "error": "metadata unparsable"})
    else:
        steps.append({"step": "probe", "platform": plat, "error": r["err"][-300:]})

    # 2) try platform subs
    if have_subs:
        try:
            import io
            buf = io.StringIO()
            old = sys.stdout
            stem = re.sub(r"[^0-9A-Za-z._-]+", "_", url)[-60:] or "subs"
            r2 = run(ytdlp_cmd(["--no-warnings", "--skip-download", "--write-subs",
                                "--write-auto-subs", "--sub-langs", SUBLANGS,
                                "--sub-format", "vtt",
                                "-o", os.path.join(DOWNLOADS, stem + ".%(ext)s")]
                               + cookies_args(args) + [url]), timeout=300)
            vtts = [f for f in os.listdir(DOWNLOADS)
                    if f.startswith(stem) and f.endswith(".vtt")]
            best = None
            for f in vtts:
                cues = parse_vtt(open(os.path.join(DOWNLOADS, f), encoding="utf-8",
                                      errors="replace").read())
                ch = sum(len(t) for _, _, t in cues)
                if best is None or ch > best[2]:
                    best = (f, cues, ch)
            if best and best[2] >= MIN_CHARS:
                srt, txt, chars = write_outputs(best[1], stem)
                ok({"route": "platform-subtitle", "steps": steps,
                    "srt": srt, "txt": txt, "chars": chars})
            steps.append({"step": "subs", "result": "empty or too short, fall back to ASR"})
        except Exception as ex:
            steps.append({"step": "subs", "error": str(ex)[:200]})

    # 3) audio
    stem = args.get("name") or ("run_%s" % uuid.uuid4().hex[:8])
    section = []
    if args.get("start") is not None or args.get("end") is not None:
        section = ["--download-sections", "*%s-%s" % (args.get("start") or 0, args.get("end") or "inf"),
                   "--force-keyframes-at-cuts"]
    wav = os.path.join(DOWNLOADS, stem + ".wav")
    r3 = run(ytdlp_cmd(["--no-warnings", "-f", "bestaudio"] + section +
                       ["-x", "--audio-format", "wav", "--postprocessor-args", "-ar 16000 -ac 1",
                        "-o", os.path.join(DOWNLOADS, stem + ".%(ext)s")]
                       + cookies_args(args) + [url]), timeout=args.get("timeout") or 900)
    if not os.path.exists(wav):
        die("AUDIO_FAILED", "抽音频失败（平台 %s）。yt-dlp 尾部: %s"
            % (plat, " | ".join((r3["err"] or r3["out"]).strip().splitlines()[-3:])))
    steps.append({"step": "audio", "wav": wav, "bytes": os.path.getsize(wav)})
    if not os.path.exists(VPY):
        ok({"route": "audio-only", "steps": steps,
            "next": "ASR 未就绪：先跑 action=setup（一次性）。音频已在 %s。" % wav})
    out = action_asr({"audio": wav, "name": stem, "model": args.get("model"),
                      "language": args.get("language"), "timeout": args.get("timeout")},
                     detach=detach)
    return out


# ---------------------------------------------------------------- main
def main():
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except Exception as ex:
        die("BAD_INPUT", "stdin 不是 JSON: %s" % ex)
    args = payload.get("args") or {}
    action = (args.get("action") or "doctor").strip().lower()
    detach = bool(args.get("detach"))

    handlers = {
        "doctor": lambda: action_doctor(args),
        "setup": lambda: action_setup(args),
        "probe": lambda: action_probe(args),
        "subs": lambda: action_subs(args),
        "audio": lambda: action_audio(args),
        "asr": lambda: action_asr(args, detach=detach),
        "run": lambda: action_run(args, detach=detach),
        "status": lambda: action_status(args),
    }
    if action not in handlers:
        die("BAD_ACTION", "未知 action=%s，可选：%s" % (action, ", ".join(sorted(handlers))))
    try:
        result = handlers[action]()
    except SystemExit:
        raise
    except Exception as ex:
        import traceback
        die("INTERNAL", "%s: %s\n%s" % (type(ex).__name__, ex, traceback.format_exc()[-1200:]))
    if result is not None:
        ok(result)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        pass
