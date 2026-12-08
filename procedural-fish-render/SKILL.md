---
name: procedural-fish-render
description: Clone github.com/vibe-motion/procedural-fish and render the procedural-fish animation. Use for 程序鱼视频.
origin: user
---

# Procedural Fish Render

## Workflow

1. Resolve `skill_dir` and run the helper script:
   ```bash
   skill_dir=""
   for base in "${SKILLS_DIR}" "${AGENTS_HOME:-$HOME/.agents}" "${CLAUDE_HOME:-$HOME/.claude}" "${CODEX_HOME:-$HOME/.codex}"; do
     if [ -d "$base/skills/procedural-fish-render" ]; then
       skill_dir="$base/skills/procedural-fish-render"
       break
     fi
   done
   [ -n "$skill_dir" ] || { echo "procedural-fish-render skill not found under ~/.agents, ~/.claude, or ~/.codex"; exit 1; }

   /usr/local/bin/python "$skill_dir/scripts/render_procedural_fish.py"
   ```
2. Optional parameters:
   ```bash
   /usr/local/bin/python "$skill_dir/scripts/render_procedural_fish.py" \
     --workspace "$(pwd)" \
     --output "out/procedural-fish-custom.mov" \
     --props-file "shared/project/render-presets/default.json"
   ```
3. Return the final absolute video path printed by the script.

## Behavior

- Repository source is fixed to `https://github.com/vibe-motion/procedural-fish` by default.
- If local repo exists, the script performs `git fetch` + `git checkout main` + `git pull --ff-only`.
- If local repo does not exist, the script clones it.
- Rendering always uses project command `pnpm run remotion:render`.
- Default output is `out/procedural-fish-transparent.mov`.
- Default props file is `shared/project/render-presets/default.json`.

## 验收

> 本段由 `zh2673-git/skills` 在并入总仓库时补写：判据全部取自上文「Workflow / Behavior」，未新增要求。原作者未写过验收段，此处只是把它自己已经写明的完成信号集中到一处，好让 `scripts/skill_validate.py --mode full` 能机检。

- [ ] 脚本打印出的成片绝对路径存在、非 0 字节，`ffprobe` 能解出视频流
- [ ] 同一 `--props-file` 重跑得到同样帧（确定性）
- [ ] 默认仓库来源仍是 `https://github.com/vibe-motion/procedural-fish`，没有静默换成别处

## 触发范围（完整描述）

> 目录页只保留一句摘要（单条 120 字符预算，见 `runtime/crates/agent-loop/src/skills.rs`
> 的 `clamp_desc`）。以下是原先写在 frontmatter `description` 里的全文，逐字保留：

Clone or update https://github.com/vibe-motion/procedural-fish and render procedural-fish animation to a video using the project's own render command. Use when the user asks to render 程序鱼/procedural fish, export a 程序鱼视频, or run procedural-fish Remotion rendering.
