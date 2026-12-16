# 实作手册

## 从工作区运行

以下以 PowerShell 和共享安装目录为例。Claude Code 用户将示例路径中的 .agents 换为 .claude。把 `$skill` 设为当前加载的 SKILL.md 所在文件夹，按任务替换文件名。脚本相对路径以当前工作区为准。依赖和 Python 版本在 [manga.py](../scripts/manga.py) 开头。Windows 启动器依赖 uv，首次可能下载运行时和软件包。已准备好兼容 Python 时直接执行脚本即可。

```powershell
$skill = Join-Path $HOME '.agents/skills/manga-lettering'
$tool = Join-Path $skill 'scripts/manga.ps1'
pwsh -NoProfile -File $tool demo work/trial
pwsh -NoProfile -File $tool preview work/trial/panel.png work/grid.jpg --crop 300 20 500 370 --grid 40
pwsh -NoProfile -File $tool measure work/trial/panel.png --crop 380 72 430 122
pwsh -NoProfile -File $tool glyphs '欢迎回来咚' --extra "$skill/references/extra.txt"
pwsh -NoProfile -File $tool run "$skill/references/demo.py" work/trial/panel.png work/repeat
```

`demo` 在新目录生成日文测试画格并执行汉化。最后一行在另一目录重跑相同配方。新页从自己的坐标重新写 `render(source, out)`，通过 `run 配方.py 原图 工作输出目录` 执行。只运行自己创建或已审阅的 Python 配方。每次使用独立的页号和版本目录，成功后再把交付文件复制到输出区，避免混入上次留存的文件。

## 最小页面配方

```python
from pathlib import Path
import atelier as A
from deliver import export

def render(source, out):
    A.begin(source)  # 可用 strokes=Path(__file__).with_name("笔画.txt") 加载本项目新增字
    A.require("我回来啦～")
    A.allow([332, 50, 470, 299])    # 允许去字和嵌字的范围
    A.protect([363, 300, 445, 368]) # 即便在允许范围内也禁止改动
    A.textclear("363 67 444 68 447 296 361 296", A.sample(353,174), delta=17, pad=2)
    A.add("对白", seed=14)
    A.txt("我回来啦～", 402, 90, 40, 42, 45, "543b49", wt=.075, dx=.4)
    export(out, "01", boxes=[[305, 22, 495, 378]])
```

这里只演示测试画格的一列文字。整页还需要单独处理敲门声，见 [demo.py](demo.py)。`A.begin` 按 EXIF 方向读取不透明 RGB 工作图，重置图层和字形。真正包含透明区域的输入需要先确定背景和透明通道的保留方式。每次仅处理一页。用 `A.im` 和 `A.layer` 访问当前底图和活动图层，避免直接导入会被替换的变量。

### 读图与对色

- 坐标以校正方向后的原图左上为原点，向右和向下为正。矩形是左、上、右、下，右下不包含在内。多边形用点对列表或空格分隔的 x y 数列。允许面尽量贴合文字和描边的实际外沿，保留抗锯齿余量。可一次传多个区域。
- `preview` 默认长边不超过 960，JPEG 质量 88，`--grid` 标签始终是原图坐标。小字、残笔、线条接缝用 `--crop x y u v --limit 0` 输出小块 PNG 原尺寸核对。避免在网格图上取色。
- 对留少量空白的单字执行 `measure`。深底浅字用 `--light`。返回的墨色、背景、笔画宽度和 `initial_wt` 来自亮度分割和距离变换，只作起点。底纹重、双色字和描边字应分别取样。不同角色分别记录一组参数，每层用固定 seed，改动前一层就不会改变后一层的笔触。

### 去字与补绘

- `A.sample(x,y,r=2)` 取原稿小块中位色，返回无井号的 RGB 字符串。平底用 `A.textclear(多边形,底色,dark=True,delta=23,pad=3)`。按相对底色的明暗差找笔迹，膨胀并羽化，反白改 dark=False。可能扩出选区几像素，注意边线和爱心。
- 小块纹理或平缓渐变用 `A.heal(区域,bg=底色,dark=True,delta=22,pad=2,radius=4)`。只在区域内修复，自动排除保护区。省略 bg 时整个选区都会被修复，限已经精确勾出的笔画。检查原文外描边是否也被清干净。
- 大面积渐变先沿同一材质取多个样点。用 `yy,xx=np.ogrid[:A.size[1],:A.size[0]]` 配合 `A.ramp(xx+.1*yy,[100,150,200],["775166","9b7283","cfa2bb"])` 得到色场，交给 `A.shape(多边形,色场,blur=1.2,grain=.8)`。坐标需递增。只在受损部位恢复，不能把整块图刷成同色。
- 跨越头发、衣物、门框等，先分材质修复，再接通轮廓、阴影、排线和分格线。`A.line(点列,颜色,宽度,a=1,soft=1,j=.32)` 控制透明度、平滑和抖动。直框线降低 soft 与 j。被完全遮住的结构只能推测。需要保留的细节可在落字前从 `A.orig` 精确复制回 `A.im`。用 `Image.fromarray(A.im)` 随时检查底图。

### 补字与笔法

先看[共享字库与笔法](library.md)。`glyphs` 和 `A.begin` 默认读取已归档的字。项目笔画用 `strokes=` 加载。锐笔反白与手写拼音使用 `A.fx`。结束时从已验收页面归档自绘补字。

- [原手写库](../assets/strokes.txt) 含 50 个字形和标点。另有 [欢、迎](extra.txt) 两个扩展示例。每行一个字符加空格，随后每个四位点为两位 x 和两位 y，范围 00 至 99，中心约 50，斜杠分笔，每笔至少两点。例 `一 1050 2951 5849 9146`。沿已有偏旁重组新字，留出墨线膨胀的空间。复杂字在实际大小核对中宫、穿插和点画。项目字可用 `A.load_strokes(path)` 覆盖同字，也可直接给 `A.glyphs["字"]` 赋一组由 `A.pts` 创建的中心线。
- 先把译文连起来执行 `glyphs '春天来了！'`。缺字返回码 2。若有可用的本地 [Hanzi Writer Data](https://github.com/chanind/hanzi-writer-data) 单字 JSON 目录或 [Make Me a Hanzi](https://github.com/skishore/makemeahanzi) 的 graphics.txt，可加 `--data 本地路径 --save work/补字.txt`，仅导出缺字的 medians 骨架。指定新文件名，已有文件不会被覆盖。若仍缺字，保留已导出的部分并补齐，再用 `--extra work/补字.txt` 检查。未随包提供外部数据。使用与分享衍生笔画时按来源许可处理，保留来源记录。无数据时直接手绘。
- `A.txt(文字,x,y,w,h,dy,颜色,wt=.085,t=0,dx=0,rot=3)` 从首字中心排版，dx 和 dy 为每字位移。竖排多列从右向左逐列调用，横排令 dy=0 并设正 dx。wt 为相对较短边的笔宽比，t 为顺时针角度，rot 为每字角度波动。jit 控制骨架抖动，pressure 控制笔压变化，rough 控制毛边，retrace 控制复描。先匹配轮廓和疏密，再微调随机参数。标点、角标与缩小的尾字可分开摆放。
- `A.effect([("咚",139,201,142,123,-12,9)],"503944",sz=7,heavy=True)` 每项为字、中心、宽高、角度、绝对笔宽。sz 为外描边像素，0 关闭。outline 调描边色。heavy 模拟深色铅笔反复扫过，浅色字可自定 `A.pen` 和 `A.paint`。拖尾可用 `p=[A.curve("50 60 70 89 55 126 80 170",.45)]`，再 `A.effect([(p,0,0,0,0,0,4)],sz=3)`。
- `A.block("上",180,210,200,195,-3,26,16)` 依次指定中心、宽高、角度、粗笔宽度和外描边。用 fill、edge、outline 调整内外色。close 可合并小于给定面积的细孔。复杂大字需要单独改骨架，不能只放大普通对白。

### 验收与复现

`export` 在工作目录生成成品、底图、分层 PSD、检查 JSON、字形快照、预览和差异图。boxes 传多组局部矩形可得到原稿、底图、汉化的三联图。草稿可设 psd=False。差异图黄色表示成品变化，蓝色表示底图或字层触及但成品相同，红色表示越界或触及保护区。导出检查同时覆盖底图和每一层非透明像素，发现越界时停止。对有意出血的字核对页面边缘后才使用 allow_edge=True，此参数不会跳过区域和保护检查。

确认 JSON 中图层及位置合理、psd_layers_match 为真，检查 psd_preview_max_delta。脚本重开 PSD 按层用 Pillow 合成，与导出图逐像素比较。图层是可移动的像素层，改字通过配方重绘。确认实际画面没有多余改动，变化比例本身不衡量质量。
