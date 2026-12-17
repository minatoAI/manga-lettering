# 跨项目字形与笔法

## 先查，再画

命令沿用[实作手册](workflow.md)的 `$tool`。执行 `library --full` 可看到真实库路径、风格名、笔法、字表及来源。默认读取 `~/Documents/Codex/manga-lettering-data`，与程序分开。需要隔离测试或迁移库时设环境变量 `MANGA_LETTERING_LIBRARY` 为绝对路径。无共享库时仍可用内置数据。

```powershell
pwsh -NoProfile -File $tool library
# 仅需要完整字表、笔法与来源时追加 --full
pwsh -NoProfile -File $tool glyphs '咔咯唰呼抖凑啪闪嗖呜呃shua' --style sharp
```

预检与绘制共用同一套规则。先取原始 50 个字和标点，再补三页黑白稿的 10 个新字、手绘小写 a–z、ü 和短横线，最后按归档顺序补共享库缺字。相同字符默认沿用早期写法。指定风格会优先取其变体和笔法，如 `original` 和 `sharp` 的「咔」。项目文件优先级最高。先看原图再选风格，不从文件名推断作者。


默认只显示风格名和数量。仅查询可直接用 Python 3.12 标准库运行 scripts/manga.py library。锐笔参数见[拟声与动作](effects.md)。
