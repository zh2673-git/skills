# make-video（独立仓库，不并入本仓库）

`make-video` **故意不复制**进本仓库。原因：它是 296 个 tracked 文件的独立 npm/TypeScript 工程，
有自己的 tag 与 GitHub Release（26 个 release、28 个 commit），并且它的 `SKILL.md` 明确声明
自己是唯一发布源。把它再复制一份进来，就会造出第三份副本 —— 而 rsi-agent 里那份与独立仓库
已经双向漂移了（`rsi-agent/skills/make-video` 比独立仓库新 16 天，独立仓库又有一批 rsi-agent
里没有的 `scripts/`）。

## 装

```bash
git clone https://github.com/zh2673-git/make-video.git
cd make-video
npm install
```

然后把整个目录移到 `$SKILLS_DIR/make-video`（缺省 `<rsi-agent>/skills/make-video`）。
它需要 Node 与 Python（`MV_PYTHON` 指向 python 可执行文件），并且是唯一需要 `npm install` 的技能。

## 为什么它特殊

| | 其余 46 个技能 | make-video |
|---|---|---|
| 体积 | 合计 ~5 MB | 296 文件 / 3.9 MB（含 `dist/` 构建产物） |
| 依赖 | 无（或单文件 JS/CSS） | npm 依赖树，`node_modules` 3.6 GB |
| 构建 | 无 | `tsc` 编译到 `dist/`，`dist/` 不入库 |
| 发布 | 随本仓库 | 独立 tag + Release |

## 上游改动怎么回流

`make-video` 的改动**只在** <https://github.com/zh2673-git/make-video> 提交。rsi-agent 的
`skills/make-video` 是它的安装副本，不是第二事实源。两边若出现差异，以独立仓库为准，并把
rsi-agent 侧的差异（如 `src/domain/manifest.ts`、`styles/*`、`tests/*`）先提交回独立仓库，
再重新安装。

## 已知未回流

`rsi-agent` 侧 commit `2d7989e`（2026-12-08，"共享片段窗口不再跨挖洞空白"）中的
`src/.../scene.ts` 改动（`if (/\s/.test(run)) continue;`）尚未推回独立仓库。移走或删除
rsi-agent 里那份之前，必须先把它推回去，否则这条工作就丢了。
