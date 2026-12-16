# Manga Lettering · 手绘漫画汉化

让译文融入画面的 Codex Skill。Codex 读图、翻译并编写逐页绘制配方，Python 在本地修底、绘字并检查导出结果。需要逐页判断和目视复核。

![合成示例，从左到右为原稿、修底和汉化](references/demo.jpg)

- 按笔画去字，保护分格线与装饰，保留渐变和纸面纹理。
- 用手绘骨架匹配竖排对白、反白字和跨格声效。先分清声音与无声动作，中文难以准确表达时可用拼音或表现线。
- 导出 PNG、去字底图、分层 PSD 和差异图。PSD 使用像素层，修改文字时重跑配方。
- 通过目视验收后，可将自绘字形和笔法存到独立本地库，跨项目复用。

## 安装和试跑

在 Windows 上准备 Git、PowerShell 7 和 [uv](https://docs.astral.sh/uv/)。以下命令用于全新安装，已有同名技能时先备份并检查本地改动。

~~~powershell
$skill = Join-Path $HOME '.codex/skills/manga-lettering'
git clone https://github.com/minatoAI/manga-lettering.git $skill
pwsh -NoProfile -File "$skill/scripts/manga.ps1" demo work/trial
~~~

首次运行需要下载 Python 3.12 和依赖。示例使用合成画格，无需提供漫画。其他平台可在仓库根目录运行 `uv run --no-project --python 3.12 --script scripts/manga.py demo work/trial`。

在 Codex 新对话中附上有权处理的原稿，例如这样请求

> 用 $manga-lettering 把这页漫画汉化成简体中文，匹配原稿的手写感和声音节奏，保留爱心和描边，交付 PNG 和分层 PSD。

## 深入使用

阅读[制作流程](references/workflow.md)、[示例配方](references/demo.py)和[字形归档指南](references/library.md)。配方是可执行的 Python 代码，只运行自己编写或已审阅的文件。请在仓库外处理个人原稿和字库。
