# K12-skills · K12 学科思维教练

> 一套面向 K12（义务教育 → 高中）的学科 AI Skills 集合。设计哲学只有一句话：**不做答案投喂，只教「怎么想到的」。**

## 收录的 Skills

| Skill | 签名模型 | 核心引擎（references/） |
|---|---|---|
| **yuwen-mind** 语文思维教练 | 文章 = 五蕴之流：色→受→想→行→识，字理为地基 | 五蕴写作（顺流五步）、逆五蕴阅读、字理解剖（字三问 + 字根串字 + 字形呈现三档）、家长跟进、备课教案 |
| **math-mind** 数学思维教练 | 知识点 = 函数签名：输入条件 → 输出结论 + 题面特征识别器 | 拆题（逆向五步）、知识点解剖（知识卡 + 例题包）、家长跟进问题弹药库、备课教案、HTML 导出 |
| **yingyu-mind** 英语思维教练 | 句子 = 函数调用：单词=参数、谓语=函数名、句型=函数签名 | 词汇卡（词根词缀参数家族 + 串词）、拆句（解析调用链）、写作（通过编译的合法构造）、家长跟进、备课教案 |

三个 skill 均按角色分流：**学生**（要思路 / 要理解 / 问来历）、**家长**（跟进与辅导）、**老师**（备课出教案），覆盖义务教育至高中主干。

## 共同设计纪律

三个 skill 共享同一套骨架，能力文件互不复制：

- **生命周期**：init（按入口加载主引擎）→ start（主管道顺序推进）→ stop（过拦截门才输出）→ destroy（会话即焚，不落盘）。
- **拦截门**：输出前逐项校验（入口门 → 锚点门 → 反伪造门 → 收敛门），任一不过不输出。
- **反伪造**：字源以汉典 /《说文解字》校准，词源以 etymonline /《牛津高阶》校准；名言查不到不冠人名；不确定一律标〔待查证〕，禁止编造。
- **显式导出**：默认不生成任何文件；用户显式要求时才导出为单文件 HTML（换壳不改写、缺锚先补、落盘后回报完整路径）。

## 目录结构

```
K12-skills/
├── yuwen-mind/            语文思维教练
│   ├── SKILL.md
│   ├── program.md
│   ├── references/        wuyun-writing / wuyun-reading / character-card / parent-toolkit / lesson-plan
│   └── docs/
├── math-mind/             数学思维教练
│   ├── SKILL.md
│   ├── program.md / project-development-prompt.md
│   ├── references/        deconstruct / knowledge-card / parent-toolkit / lesson-plan / export-html
│   └── docs/
└── yingyu-mind/           英语思维教练
    ├── SKILL.md
    ├── program.md
    └── references/        word-card / sentence-deconstruct / writing / parent-toolkit / lesson-plan
```

## 使用

把任意 skill 文件夹复制进宿主（如 Trae 等 Agent IDE）的 skills 目录即可。每个 `SKILL.md` 自包含入口分流与生命周期，无外部依赖。

## 版本

见 [Releases](../../releases)。当前版本：**v0.1.0**。
