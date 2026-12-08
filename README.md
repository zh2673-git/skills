# skills · 技能总仓库

rsi-agent 全部技能（内置 + 用户）的**单一事实源**。任何 agent、任何人、任何工具增删改技能，都在这里改；
`rsi-agent` 仓库只保留**内置子集**作为默认技能，其余从这里按需安装。

## 为什么是这个结构

此前技能散在 7 个 GitHub 仓库 + 5 个无 remote 的本地目录里，`rsi-agent/skills/` 又是这些仓库的部署副本，
于是出现双向漂移（`make-video` 的 `skills/` 比独立仓库新了 16 天，而独立仓库又有一批 `skills/` 里没有的
`scripts/`）。一个技能两处真相，就必然有一处是旧的。

并库完成后，那些独立仓库已全部删除（`project-dev-skill` / `classical-lens-skill` /
`law-application-skill` / `deepseek-paper` / `K12-skills`），内容与出处留档在
[`docs/legacy/`](docs/legacy/README.md)。删掉的只是「同一技能的第二个副本」这个隐患，不是历史——
删除前的提交号、每个文件搬到哪、合并时做了哪些规范化，都记在那份台账里。

现在只有一处：**本仓库**。`rsi-agent/skills/` 是它的内置子集，用 `scripts/sync_skills.py` 单向同步，
`--check` 报漂移即红。

## 结构

```
<skill-name>/
  SKILL.md            # 唯一入口：frontmatter(name/description/origin) + 运行时说明
  tools.json          # 可选：声明的工具（装载后默认未启用，需用户批准）
  scripts/            # 可选：技能自带脚本
  references/         # 可选：按需读取的知识文件
registry.json         # 机器可读索引：name/origin/version/description/upstream/files/bytes
install.py            # 安装器：把一个技能目录复制到 $SKILLS_DIR
THIRD-PARTY.md        # 第三方技能与许可证
LICENSE               # MIT
docs/legacy/          # 已退役独立仓库的留档（README/LICENSE/.gitignore + 出处台账）
```

## `origin` 决定它是内置还是用户件

判定是**白名单式**的，写在 `SKILL.md` 的 frontmatter 里：

```yaml
origin: preset   # 内置：随 rsi-agent 发行，装载即启用，UI 里不可删
origin: user     # 用户件：装载后需用户确认启用，可自由增删
```

`runtime/plugins/assets/assets_plugin.py:77-79`：

```python
origin = "preset" if meta.get("origin", "").strip() == "preset" else "user"
```

**缺字段 = user**，写错值（如 `candidate`）= user。所以本仓库每个 SKILL.md 都显式写这一行。

## 安装

技能目录就是 `$SKILLS_DIR` 下的一级子目录，没有别的约定。所以安装 = 复制目录。

```bash
git clone https://github.com/zh2673-git/skills.git
cd skills

# 一次装全部
python install.py --all

# 只装某几个
python install.py git-ops rsi-board unslop

# 看装了哪些 / 有没有落后
python install.py --check
```

`install.py` 的目标目录解析顺序：

1. `--to <dir>`
2. 环境变量 `SKILLS_DIR`
3. `<rsi-agent>/skills`（当前目录的父目录像 rsi-agent 根时）

装完在宿主界面里刷新技能列表即可；`origin: user` 的技能需要你点一次「启用」。

### 装在哪里

**建议装在 rsi-agent 安装目录之外**，用 `SKILLS_DIR` 环境变量指过去。原因不是审美：

`scripts/build-installer.py:345` 卸载时执行 `RMDir /r "$INSTDIR\skills"` —— 整目录删。装在 `$INSTDIR\skills`
里的用户技能，会在卸载 rsi-agent 时一起消失。

```cmd
set SKILLS_DIR=D:\my-skills
```

`SKILLS_DIR` 在宿主的环境变量白名单里（`runtime/crates/host/src/config.rs:154`），缺省值是
`<rsi-agent>/skills`（`config.rs:278`、`config.rs:307-312`）。

## 增删改

- **改**：直接改本仓库，提交，推送。改完在 rsi-agent 侧跑 `python scripts/sync_skills.py --check`，
  内置技能漂移会报出来。
- **加**：新建 `<name>/SKILL.md`，frontmatter 至少 `name` / `description` / `origin`，
  然后跑 `python install.py --reindex` 重建 `registry.json`。
- **删**：删目录 + 跑 `--reindex`。若删的是 `origin: preset`，rsi-agent 侧会红，必须先改那边。

`description` 有 120 字符预算（技能目录页只留一句摘要），`scripts/skill_validate.py` 会拒超长的。

## 与 rsi-agent 的边界

| | 本仓库 | rsi-agent |
|---|---|---|
| 定位 | 全部技能的单一事实源 | 宿主 + 内置技能子集 |
| 技能范围 | 全部（preset + user） | 只有 `origin: preset` |
| 谁改 | 人 / 任意 agent | 通过本仓库同步，不直接改 |

`make-video` 是唯一例外：它是 296 文件的独立 npm 工程，有自己的 tag 与 release，`SKILL.md` 声明自己是
唯一发布源。本仓库只放它的**安装指引**（`make-video.md`），不复制文件——否则就是第三份副本。
它的独立仓库因此**保留**，不在上面那批被删的仓库里。

`essence-workshop` 同样保留：它是 745 文件的四层框架集合（认知 / 内容框架 / 形式 / 工作流，
含 17 个蒸馏人物技能与律所工作流），与本仓库的 `essence-lens`（单个辨析写作技能）不是同一技能的
新旧两版，不能互相替代。

## 第三方技能

见 [THIRD-PARTY.md](THIRD-PARTY.md)。`unslop` 为 CC-BY-4.0，署名必须保留。
