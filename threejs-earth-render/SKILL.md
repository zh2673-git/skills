---
name: threejs-earth-render
description: Clone github.com/vibe-motion/threejs-earth, render the Three.js Earth route animation via Puppeteer. Use for 地球飞线.
origin: user
---

# Three.js Earth Render

## Workflow

1. Use `scripts/render_threejs_earth.py` from this skill.
2. Pass `--workspace` when the user specifies where the source checkout should live; otherwise use the current directory.
3. Pass `--output` when the user specifies a GIF/MP4 path; otherwise use `out/threejs-earth.gif`.
4. For customized routes, edit `threejs-earth/src/routeConfig.js` first and render with `--skip-update` so local edits are preserved.
5. Run the script and wait for completion.
6. Return the final absolute output path printed by the script.

## Command

```bash
/usr/local/bin/python scripts/render_threejs_earth.py \
  --workspace "$(pwd)" \
  --output "$(pwd)/out/threejs-earth.gif"
```

## Installed Skill Resolution

Use the installed skill copy, not the source repo checkout:

```bash
skill_dir=""
for base in "${SKILLS_DIR}" "${AGENTS_HOME:-$HOME/.agents}" "${CLAUDE_HOME:-$HOME/.claude}" "${CODEX_HOME:-$HOME/.codex}"; do
  if [ -d "$base/skills/threejs-earth-render" ]; then
    skill_dir="$base/skills/threejs-earth-render"
    break
  fi
done
[ -n "$skill_dir" ] || { echo "threejs-earth-render skill not found under ~/.agents, ~/.claude, or ~/.codex"; exit 1; }

/usr/local/bin/python "$skill_dir/scripts/render_threejs_earth.py" \
  --workspace "$(pwd)" \
  --output "$(pwd)/out/threejs-earth.gif"
```

## Behavior

- Repository source is fixed to `https://github.com/vibe-motion/threejs-earth.git` by default.
- Reuse `workspace/threejs-earth` if it exists; otherwise clone it.
- If the repo already exists, fetch and fast-forward the target branch unless `--skip-update` is passed.
- Serve the Three.js app through a local HTTP server; do not open it with `file://`.
- Use Puppeteer, not Remotion, because this is a browser-based 3D scene.
- Seek each frame through `window.__SCENE_3D_EXPORT__.setFrame(frame)` so frames are independently reproducible.
- Capture a PNG frame sequence, then encode `.gif` or `.mp4` with `ffmpeg`.
- Default render is a 30 fps GIF at 448 px wide. Use `--output-width 0` to keep the native 2048 x 1152 capture.

## Project Notes

- Default route is Hangzhou to Paris in `src/routeConfig.js`.
- The app exports a 16:9 scene at 2048 x 1152 for `--render-scale 1` and 4096 x 2304 for `--render-scale 2`.
- The scene uses CDN imports for Three.js and local high-resolution Earth texture assets, so network access is required on first load.

## Requirements

- `git`
- `node`
- `npm`
- `ffmpeg`
- network access for clone/update, CDN imports, and Puppeteer installation

## 验收

> 本段由 `zh2673-git/skills` 在并入总仓库时补写：判据全部取自上文「Workflow / Behavior」，未新增要求。原作者未写过验收段，此处只是把它自己已经写明的完成信号集中到一处，好让 `scripts/skill_validate.py --mode full` 能机检。

- [ ] 脚本打印出的产物绝对路径存在、非 0 字节（`.gif` 或 `.mp4`）
- [ ] 页面经本地 HTTP 服务加载，不是 `file://`
- [ ] 逐帧通过 `window.__SCENE_3D_EXPORT__.setFrame(frame)` 定位，帧可独立复现
- [ ] 改了 `routeConfig.js` 时必须带 `--skip-update` 渲染，否则改动会被覆盖

## 触发范围（完整描述）

> 目录页只保留一句摘要（单条 120 字符预算，见 `runtime/crates/agent-loop/src/skills.rs`
> 的 `clamp_desc`）。以下是原先写在 frontmatter `description` 里的全文，逐字保留：

Clone or update https://github.com/vibe-motion/threejs-earth and render the Three.js Earth route animation with Puppeteer frame capture. Use when users ask for 三维地球航线动画, Three.js Earth, 地球飞线, globe route animation, or exporting an Earth GIF/MP4/PNG sequence.
