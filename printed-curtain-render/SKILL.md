---
name: printed-curtain-render
description: Browser p5.js curtain that weaves artwork and optional text into moving strands. Use for 线帘/幕布, 图片织入布料, fabric reveal.
origin: user
---

# Printed Curtain Render

## Workflow

1. Resolve the source image, optional text lines, palette, and output directory.
2. Resolve the installed skill directory and run `scripts/create_printed_curtain.py`.
3. Wait for `VALIDATION=PASS` and `OUTPUT_HTML=<absolute path>`.
4. Serve the output directory over HTTP and inspect the result in a browser. Do not use `file://`; browser canvas security can prevent local artwork pixels from being sampled.
5. Return the absolute HTML path, the local-server command, and the chosen artwork settings.

## Quick Start

```bash
/usr/local/bin/python scripts/create_printed_curtain.py \
  --image "/absolute/path/to/artwork.png" \
  --text "VIBE MOTION" \
  --output-dir "$(pwd)/out/printed-curtain"
```

## Installed Skill Resolution

Use the installed skill copy, not a source checkout of this skill collection:

```bash
skill_dir=""
for base in "${SKILLS_DIR}" "${AGENTS_HOME:-$HOME/.agents}" "${CLAUDE_HOME:-$HOME/.claude}" "${CODEX_HOME:-$HOME/.codex}"; do
  if [ -d "$base/skills/printed-curtain-render" ]; then
    skill_dir="$base/skills/printed-curtain-render"
    break
  fi
done
[ -n "$skill_dir" ] || { echo "printed-curtain-render skill not found under ~/.agents, ~/.claude, or ~/.codex"; exit 1; }

/usr/local/bin/python "$skill_dir/scripts/create_printed_curtain.py" \
  --image "/absolute/path/to/artwork.png" \
  --text "VIBE MOTION" \
  --output-dir "$(pwd)/out/printed-curtain"
```

## Preview

Serve the generated directory, then open the printed URL:

```bash
/usr/local/bin/python -m http.server 8000 --directory "$(pwd)/out/printed-curtain"
```

- Move the pointer across the curtain to push individual strands aside.
- Press `H` to toggle the live controls and image picker.
- Press `R` to rebuild the cloth.
- Drop a PNG, JPEG, or WebP on the canvas for a temporary in-browser replacement.

## Customization

- Repeat `--text` to add multiple centered text lines.
- Use `--image-fit contain|cover|stretch` and the `--image-x`, `--image-y`, `--image-width`, and `--image-height` artboard controls to place artwork on the 1200×1600 material canvas.
- Use `--text-y`, `--text-width`, `--text-height`, `--text-gap`, `--font-family`, and `--font-weight` to refine type.
- Use `--cloth-color`, `--ink-color`, and `--background-color` with CSS hex colors.
- Use `--overwrite` only to update generated filenames in an existing output directory. It keeps unrelated files.
- Edit generated `artwork.js` for fine-grained image layers or per-line colors without forking the physics engine.

## Behavior

- Copy the bundled p5.js simulation and the selected image into a portable output directory; do not upload user artwork or require a network connection.
- Bake artwork into the cloth's material coordinates so it stretches, folds, and separates with the strands instead of floating above them.
- Simulate 40 Verlet strands and interpolate the visible weave for a dense curtain at modest physics cost.
- Fit the stage to a centered 3:4 frame and preserve artwork proportions on other window shapes.
- Refuse a non-empty output directory unless `--overwrite` is explicit.
- Generate a text-only `VIBE MOTION` curtain when neither `--image` nor `--text` is supplied.

## Requirements

- Python 3.9+
- A modern browser with Canvas support

## License

The bundled curtain engine is adapted from Jason Labbe's **Dynamic ropes 2** and remains licensed under CC BY-SA 4.0. Preserve its source attribution and share adaptations under the same license.

## 验收

> 本段由 `zh2673-git/skills` 在并入总仓库时补写：判据全部取自上文「Workflow / Behavior」，未新增要求。原作者未写过验收段，此处只是把它自己已经写明的完成信号集中到一处，好让 `scripts/skill_validate.py --mode full` 能机检。

- [ ] 脚本输出含 `VALIDATION=PASS` 且 `OUTPUT_HTML=` 是绝对路径
- [ ] 该 HTML 存在、非 0 字节，浏览器打开能看到线帘在动
- [ ] 给了文字时文字被织进帘子（不是浮在上面）

## 触发范围（完整描述）

> 目录页只保留一句摘要（单条 120 字符预算，见 `runtime/crates/agent-loop/src/skills.rs`
> 的 `clamp_desc`）。以下是原先写在 frontmatter `description` 里的全文，逐字保留：

Generate a browser-based p5.js curtain simulation that weaves user-supplied PNG, JPEG, or WebP artwork and optional text into individually moving strands. Use when users ask for an interactive curtain or thread simulation, artwork woven into cloth or ropes, image-bearing fabric motion, 可交互线帘/幕布, 图片织入布料, printed curtain effects, or a customizable browser-based fabric reveal.
