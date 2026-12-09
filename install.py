#!/usr/bin/env python
"""技能总仓库安装器（标准库 only）。

技能目录就是 $SKILLS_DIR 下的一级子目录，没有别的约定 —— 所以安装 = 复制目录。
本脚本只做四件事：解析目标目录、复制/更新技能、检查落后、重建 registry.json。

用法：
    python install.py --all                 # 装本仓库全部技能
    python install.py git-ops unslop        # 只装这几个
    python install.py --check               # 对比已装与仓库版本
    python install.py --reindex             # 重建 registry.json
    python install.py --list                # 列出本仓库技能

目标目录解析顺序：--to > $SKILLS_DIR > <当前目录的父目录>/skills（若像 rsi-agent 根）
刻意不猜别的路径：猜错会把技能装进一个宿主永远不读的目录，而失败是静默的。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HUB = Path(__file__).resolve().parent

# 机器本地产物，不是技能本体：装过去只会污染宿主目录
SKIP_DIRS = {"outputs", "config", ".scratch", ".rsi", "gen-scenes", "node_modules",
             "__pycache__", ".venv", "venv", ".git", "projects", "dist", ".pytest_cache"}
SKIP_FILE_RE = re.compile(r"(\.bak|\.bak_.*|\.patchbak|\.log|\.pyc|\.tmp|~)$", re.I)
SKIP_TOP = {"registry.json", "install.py", "README.md", "THIRD-PARTY.md",
            "make-video.md", ".gitignore", "LICENSE"}


def read_front(text: str) -> dict:
    m = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
    if not m:
        return {}
    out = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def discover() -> dict[str, Path]:
    """本仓库里的技能目录：含 SKILL.md 的一级子目录。"""
    out = {}
    for p in sorted(HUB.iterdir()):
        if p.is_dir() and (p / "SKILL.md").is_file():
            out[p.name] = p
    return out


def target_dir(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    env = os.environ.get("SKILLS_DIR", "").strip()
    if env:
        return Path(env).expanduser().resolve()
    # 本仓库通常被 clone 在 rsi-agent 旁边或内部；父目录像 rsi-agent 根才用它
    parent = HUB.parent
    if (parent / "scripts" / "rsi_common.py").is_file() or (parent / "run.cmd").is_file():
        return parent / "skills"
    raise SystemExit(
        "install: 无法确定目标技能目录。请用 --to <dir> 或设置环境变量 SKILLS_DIR。\n"
        "        （缺省目标是 <rsi-agent>/skills，但当前目录不像 rsi-agent 根）")


# ── 树哈希（tree-v1）─────────────────────────────────────────────────────────────
# 安装通道的校验依据：registry.json 里每条技能带一个 sha256，应用内安装时复算比对。
#
# 算法必须对换行/BOM 不敏感，否则 Windows checkout 与 codeload 的 tar.gz 会算出不同值，
# 校验要么永远失败、要么只能被关掉（关掉就等于没有校验）。故先规范化再逐文件哈希。
#
#   tree-v1 = sha256( "\n".join(f"{rel}\0{sha256(norm(content)).hexdigest()}" for rel in sorted) )
#
# 文件集合 = copy_skill 会复制的那些（同 SKIP_DIRS / SKIP_FILE_RE 规则）——
# 覆盖了不复制的东西，等于给用户装完就对不上的哈希。
HASH_ALGO = "tree-v1"


def _norm_bytes(raw: bytes) -> bytes:
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    return raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def _walk_files(root: Path) -> dict[str, Path]:
    """copy_skill 视角下的技能文件集合（rel posix 路径 -> 绝对路径）。"""
    out: dict[str, Path] = {}
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        rel_dir = os.path.relpath(dp, root)
        for f in fn:
            if SKIP_FILE_RE.search(f):
                continue
            rel = f if rel_dir == "." else os.path.join(rel_dir, f)
            out[rel.replace("\\", "/")] = Path(dp) / f
    return out


def tree_sha256(root: Path) -> str:
    """规范化后的整树哈希（tree-v1）。与 rsi-agent scripts/skill_install.py 同算法。"""
    h = hashlib.sha256()
    files = _walk_files(root)
    for i, rel in enumerate(sorted(files)):
        if i:
            h.update(b"\n")
        fh = hashlib.sha256(_norm_bytes(files[rel].read_bytes())).hexdigest()
        h.update(rel.encode("utf-8") + b"\x00" + fh.encode("ascii"))
    return h.hexdigest()


def copy_skill(src: Path, dst: Path) -> tuple[int, int]:
    dst.mkdir(parents=True, exist_ok=True)
    n = size = 0
    for dp, dn, fn in os.walk(src):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        rel = os.path.relpath(dp, src)
        out = dst if rel == "." else dst / rel
        for f in fn:
            if SKIP_FILE_RE.search(f):
                continue
            out.mkdir(parents=True, exist_ok=True)
            shutil.copy2(Path(dp) / f, out / f)
            n += 1
            size += (Path(dp) / f).stat().st_size
    return n, size


def same_tree(a: Path, b: Path) -> bool:
    def walk(root: Path) -> dict[str, int]:
        out = {}
        for dp, dn, fn in os.walk(root):
            dn[:] = [d for d in dn if d not in SKIP_DIRS]
            for f in fn:
                if SKIP_FILE_RE.search(f):
                    continue
                p = Path(dp) / f
                out[str(p.relative_to(root)).replace("\\", "/")] = p.stat().st_size
        return out
    wa, wb = walk(a), walk(b)
    if set(wa) != set(wb):
        return False
    for rel in wa:
        if (a / rel).read_bytes() != (b / rel).read_bytes():
            return False
    return True


def head_commit() -> str:
    """本仓库当前 HEAD；取不到就空串（registry 仍可用，但安装通道会拒绝按 commit 取包）。"""
    try:
        r = subprocess.run(["git", "-C", str(HUB), "rev-parse", "HEAD"],
                           capture_output=True, text=True, timeout=10)
        return r.stdout.strip() if r.returncode == 0 else ""
    except Exception:
        return ""


def reindex() -> dict:
    skills = discover()
    rows = []
    for name, path in skills.items():
        text = (path / "SKILL.md").read_text(encoding="utf-8", errors="replace")
        meta = read_front(text)
        files = size = 0
        for dp, dn, fn in os.walk(path):
            dn[:] = [d for d in dn if d not in SKIP_DIRS]
            for f in fn:
                if SKIP_FILE_RE.search(f):
                    continue
                files += 1
                size += (Path(dp) / f).stat().st_size
        rows.append({
            "name": name,
            "origin": "preset" if meta.get("origin", "").strip() == "preset" else "user",
            "description": meta.get("description", "")[:200],
            "version": meta.get("version", ""),
            "path": name,
            "upstream": meta.get("upstream", ""),
            "files": files,
            "bytes": size,
            "has_tools_json": (path / "tools.json").is_file(),
            # 安装通道校验依据（tree-v1，见文件头部说明）
            "sha256": tree_sha256(path),
        })
    rows.sort(key=lambda r: (r["origin"] != "preset", r["name"]))
    payload = {
        "name": "zh2673-git/skills",
        # 安装通道按 commit 取包（不按 main）：registry 声明自己在哪个提交上生成，
        # 客户端就用那个提交的 tarball——否则「先看 registry 再下 main」是 TOCTOU。
        "commit": head_commit(),
        "hash_algo": HASH_ALGO,
        "description": "技能总仓库：rsi-agent 内置技能 + 全部用户技能的单一事实源",
        "install": "python install.py --all（目标目录取 --to / $SKILLS_DIR / <rsi-agent>/skills）",
        "count": len(rows),
        "preset_count": sum(1 for r in rows if r["origin"] == "preset"),
        "user_count": sum(1 for r in rows if r["origin"] == "user"),
        "skills": rows,
    }
    (HUB / "registry.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return payload


def main() -> int:
    ap = argparse.ArgumentParser(description="技能总仓库安装器")
    ap.add_argument("names", nargs="*", help="技能名（缺省配合 --all）")
    ap.add_argument("--all", action="store_true", help="装全部技能")
    ap.add_argument("--to", default=None, help="目标技能根目录")
    ap.add_argument("--check", action="store_true", help="只对比，不写")
    ap.add_argument("--reindex", action="store_true", help="重建 registry.json")
    ap.add_argument("--list", action="store_true", help="列出本仓库技能")
    ap.add_argument("--force", action="store_true", help="目标已存在且不同也覆盖")
    args = ap.parse_args()

    skills = discover()

    if args.list:
        for name, p in skills.items():
            meta = read_front((p / "SKILL.md").read_text(encoding="utf-8", errors="replace"))
            print("%-30s %-6s %s" % (name, meta.get("origin", "user"),
                                     meta.get("description", "")[:60]))
        return 0

    if args.reindex:
        payload = reindex()
        print(json.dumps({"ok": True, "count": payload["count"],
                          "preset": payload["preset_count"],
                          "user": payload["user_count"]}, ensure_ascii=False))
        return 0

    names = list(skills) if args.all else args.names
    if not names:
        ap.error("需要技能名，或用 --all / --list / --check / --reindex")
    unknown = [n for n in names if n not in skills]
    if unknown:
        print(json.dumps({"ok": False, "code": "E_UNKNOWN_SKILL", "skills": unknown},
                         ensure_ascii=False))
        return 2

    dst_root = target_dir(args.to)
    dst_root.mkdir(parents=True, exist_ok=True)

    results = []
    for n in names:
        dst = dst_root / n
        if dst.exists() and same_tree(skills[n], dst):
            results.append({"skill": n, "state": "same"})
            continue
        if dst.exists() and not args.force and not args.check:
            # 已装且内容不同：不静默覆盖 —— 用户可能已经本地改过
            results.append({"skill": n, "state": "differs", "action": "skipped",
                            "hint": "加 --force 覆盖，或先备份"})
            continue
        if args.check:
            results.append({"skill": n, "state": "missing" if not dst.exists() else "differs"})
            continue
        files, size = copy_skill(skills[n], dst)
        results.append({"skill": n, "state": "installed", "files": files, "bytes": size})

    print(json.dumps({"ok": True, "dest": str(dst_root), "results": results},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
