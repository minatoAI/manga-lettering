# Manga Lettering · 手绘漫画汉化

为手绘漫画做汉化的 Agent Skill，尽量让中文看起来像原作者亲手写的。支持看图和执行本地脚本的 AI Agent 负责读图、翻译和编写每页的绘制配方。Python 脚本负责修底、绘字和检查导出结果。每页仍需目视复核。

![合成示例，从左到右为原稿、修底和汉化](references/demo.jpg)

- 按笔画去字，保护分格线与装饰，保留渐变和纸面纹理。
- 用手绘骨架匹配竖排对白、反白字和跨格声效。先分清声音与无声动作，中文难以准确表达时可用拼音或表现线。
- 导出 PNG、去字底图、分层 PSD 和差异图。PSD 使用像素层，修改文字时重跑配方。
- 通过目视验收后，可将自绘字形和笔法存到独立本地库，跨项目复用。

## 安装

先选你正在使用的 AI Agent 工具（Harness）。下表列出官方文档支持的个人安装目录，装一次可跨项目使用。不同版本、远程环境或自定义配置可能改变搜索路径。

| 工具（点击查看官方说明） | 安装到 |
| --- | --- |
| [Codex](https://developers.openai.com/codex/skills)、[OpenCode](https://opencode.ai/docs/skills/)、[DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/skill/skill-filesystem/README.md) | `~/.agents/skills/manga-lettering/` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `~/.claude/skills/manga-lettering/` |

`~` 表示运行 Agent 的用户主目录。其他工具请查其 Agent Skills 文档。只想在一个项目使用时，可把对应的 `.agents/skills/` 或 `.claude/skills/` 放在项目根目录。已有旧版且能识别时无需重复安装。

准备 Git 和 [uv](https://docs.astral.sh/uv/)，在运行 Agent 的机器上**只执行对应的一行**。Windows PowerShell、macOS 和 Linux 终端均可使用。

**Codex、OpenCode、DeepSeek Harness**

~~~sh
git clone https://github.com/minatoAI/manga-lettering.git "$HOME/.agents/skills/manga-lettering"
~~~

**Claude Code**

~~~sh
git clone https://github.com/minatoAI/manga-lettering.git "$HOME/.claude/skills/manga-lettering"
~~~

## 确认识别并开始使用

重新打开工具，在新会话的技能列表中查找 `manga-lettering`。Codex CLI 可输入 `/skills`，Claude Code 可输入 `/manga-lettering` 调用。找不到时检查安装目录下是否直接包含 `SKILL.md`，以及工具是否启用了该目录的技能发现。

附上有权处理的原稿，在对话中说明需求，例如

> 请使用 manga-lettering 把这页漫画汉化成简体中文，匹配原稿的手写感和声音节奏，保留爱心和描边，交付 PNG 和分层 PSD。

## 可选 · 试跑绘图脚本

在可写的工作目录运行以下命令。安装在 Claude Code 目录时，把命令中的 `.agents` 换成 `.claude`。

~~~sh
uv run --no-project --python 3.12 --script "$HOME/.agents/skills/manga-lettering/scripts/manga.py" demo work/trial
~~~

首次运行可能下载 Python 和依赖。打开 `work/trial/demo_汉化.png` 查看合成示例。试跑只验证绘图环境，技能是否已加载需在 Agent 中确认。

## 深入使用

从[技能入口](SKILL.md)按任务选择[页面制作](references/workflow.md)、[修底](references/repair.md)、[声效](references/effects.md)或[验收](references/qa.md)。[字库查询](references/library.md)默认返回摘要，追加 `--full` 查看完整信息。经用户允许后按[归档指南](references/archive.md)保存字形。配方是可执行的 Python 代码，只运行自己编写或已审阅的文件。请在仓库外处理个人原稿和字库。
