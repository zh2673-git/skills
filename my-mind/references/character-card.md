# character-card（本文件在 yuwen-mind 里）

`my-mind` 的「委托关系表」把**字形呈现三档 / 字源校准基准**委托给 `yuwen-mind`。原文写的是
`references/character-card.md`，但那是相对 **yuwen-mind** 的路径，不是相对 my-mind 的——
静态校验会把它当成 my-mind 自己的 references 找不到，于是报 `E_REF_MISSING`。

本仓库里它就在这里：

```
../yuwen-mind/references/character-card.md
```

调用时按 `$SKILLS_DIR/yuwen-mind/references/character-card.md` 解析。

`yuwen-mind` 不可用时，按 `my-mind` 委托关系表的降级路径走：只走「三档指路」
（文字描述 + 指名出处），**禁止伪造字形**。
