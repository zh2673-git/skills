# 已退役的独立技能仓库（内容留档）

这些技能原先各有一个独立 GitHub 仓库，现已**全部并入本仓库**，独立仓库已删除。
删除前把「本仓库里没有对等副本」的文件原样搬到这里留档，出处与提交号见 `ledger.json`。

搬进技能本体的内容（不是留档，是正式位置）：

| 原仓库 | 现位置 |
|---|---|
| `project-dev-skill`（`skills/project-dev`） | `project-dev/` |
| `project-dev-skill`（`skills/repo-explorer`） | `repo-explorer/` |
| `project-dev-skill`（`skills/tdd`） | `tdd/` |
| `classical-lens-skill` | `classical-lens/` |
| `law-application-skill` | `law-application/` |
| `deepseek-paper`（技能本体） | `deepseek-paper/` |
| `deepseek-paper`（`docs/` 两篇案例论文） | `deepseek-paper/docs/` |
| `K12-skills`（三个子技能） | `math-mind/` `yuwen-mind/` `yingyu-mind/` |

本目录下的文件是各仓库**仓库级**内容（`README.md` / `LICENSE` / `.gitignore`），
它们在技能目录里没有位置——技能目录只装技能本体。保留的原因是可追溯：
README 记录了技能的定位与设计主张，是技能正文之外唯一的说明文字。

文件命名规则：`<原仓库名>__<原文件名>`。

## 合并时做过的规范化

并入时不是逐字复制，改动只有三类，都在 `ledger.json` 的 `mapping` 与提交说明里可查：

1. **补 `origin` 字段**：原仓库没有 `origin`，按本仓库约定显式写成 `origin: user`。
2. **description 收敛到 120 字符**：技能目录页只留一句摘要，原 frontmatter 里的长描述
   逐字搬进正文的「触发范围（完整描述）」一节，不丢字。
3. **剥掉机器绝对路径**：`skill.json` 里的 `source.path` 形如
   `d:/ZH/vibe code/skills/tool/...`，是本机安装位置，随仓库走没有意义。

## 关于留档文件里的旧仓库链接

留档文件是**原文照搬**，因此里面的 `github.com/zh2673-git/<原仓库>` 链接与 `git clone` 命令
现在都是死链。这不是遗漏，是刻意不改：留档的价值在于保持原样，改了就不可核对。
要装这些技能，用本仓库：`git clone https://github.com/zh2673-git/skills`。
同样地，`deepseek-paper/docs/` 下两篇案例论文正文里出现的旧仓库地址也保持原文。

## 相关

- `make-video` **没有**并入：它是独立的 npm 工程（296 文件、13 GB 运行资产），
  有自己的 tag 与 release，仍由 `zh2673-git/make-video` 发布；本仓库只有 `make-video.md` 安装指引。
- `essence-workshop` **没有**并入：它是一个 745 文件的四层框架集合（含 17 个蒸馏人物技能、
  律所工作流等），与本仓库的 `essence-lens` 是两个不同的东西，不是同一技能的旧版本。
