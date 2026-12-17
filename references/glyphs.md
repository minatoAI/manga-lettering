# 补字与笔法

- [原手写库](../assets/strokes.txt) 含 50 个字形和标点。另有 [欢、迎](extra.txt) 两个扩展示例。每行一个字符加空格，随后每个四位点为两位 x 和两位 y，范围 00 至 99，中心约 50，斜杠分笔，每笔至少两点。例 `一 1050 2951 5849 9146`。沿已有偏旁重组新字，留出墨线膨胀的空间。复杂字在实际大小核对中宫、穿插和点画。项目字可用 `A.load_strokes(path)` 覆盖同字，也可直接给 `A.glyphs["字"]` 赋一组由 `A.pts` 创建的中心线。
- 先把译文连起来执行 `glyphs '春天来了！'`。缺字返回码 2。若有可用的本地 [Hanzi Writer Data](https://github.com/chanind/hanzi-writer-data) 单字 JSON 目录或 [Make Me a Hanzi](https://github.com/skishore/makemeahanzi) 的 graphics.txt，可加 `--data 本地路径 --save work/补字.txt`，仅导出缺字的 medians 骨架。指定新文件名，已有文件不会被覆盖。若仍缺字，保留已导出的部分并补齐，再用 `--extra work/补字.txt` 检查。未随包提供外部数据。使用与分享衍生笔画时按来源许可处理，保留来源记录。无数据时直接手绘。

项目用 strokes= 加载，见[页面](workflow.md)。验收后按[归档](archive.md)处理。
