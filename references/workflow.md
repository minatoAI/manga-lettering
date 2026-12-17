# 页面制作

- 先核对范围、译名及交付物。未另行指定时，使用简体、全页汉化、保持竖排、阅读方向、爱心、描边和小声效，译名按语境和用户术语表处理。

1. **读图和清点。** 用 `preview` 看全页，再对难认的小字看原尺寸局部。按阅读顺序在工作文件里记录原文、译文、位置、视觉角色和需要保留的装饰。跨页共用译名和角色口吻。复查画格边缘、背景小字、反白字、气音和拖尾。对有歧义的手写字结合前后格核对，关键不确定处注明。
2. **先做风格样本。** 对不同说话人或工具各取一两个代表字，结合 `measure` 估计墨色和粗细，观察倾斜、字面宽高、线条收尖、重描、间距与留白。先试一列和最难的拟声词。译文太长先自然改写或改断句，再微调字号。

跨页只传术语、风格参数和待确认项。每页保存简表（位置、原文、译文、保护物、状态）。先看缩略全页，再按疑点裁原尺寸局部。局部修改沿用已确认的译文和布局。

~~~powershell
$tool = Join-Path $HOME '.agents/skills/manga-lettering/scripts/manga.ps1'
pwsh -NoProfile -File $tool preview page.png work/page.jpg
pwsh -NoProfile -File $tool measure page.png --crop 380 72 430 122
pwsh -NoProfile -File $tool glyphs '我回来啦～'
~~~

先定表达，声效见[拟声与动作](effects.md)。风格未知才查[库](library.md)，同风格合并预检，缺字见[补字](glyphs.md)。先按笔迹[修底](repair.md)，再排字。草稿可用 psd=False，定稿按[验收](qa.md)检查。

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

- `A.txt(文字,x,y,w,h,dy,颜色,wt=.085,t=0,dx=0,rot=3)` 从首字中心排版，dx 和 dy 为每字位移。竖排多列从右向左逐列调用，横排令 dy=0 并设正 dx。wt 为相对较短边的笔宽比，t 为顺时针角度，rot 为每字角度波动。jit 控制骨架抖动，pressure 控制笔压变化，rough 控制毛边，retrace 控制复描。先匹配轮廓和疏密，再微调随机参数。标点、角标与缩小的尾字可分开摆放。
