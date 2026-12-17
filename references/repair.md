# 修底

先用 preview 看图，左上为原点，矩形右下不含。用 A.begin 初始化，A.allow 限定编辑面，A.protect 保护装饰和边框。只修底也要检查改动范围。需要初始化示例见[页面](workflow.md)。

### 去字与补绘

- `A.sample(x,y,r=2)` 取原稿小块中位色，返回无井号的 RGB 字符串。平底用 `A.textclear(多边形,底色,dark=True,delta=23,pad=3)`。按相对底色的明暗差找笔迹，膨胀并羽化，反白改 dark=False。可能扩出选区几像素，注意边线和爱心。
- 小块纹理或平缓渐变用 `A.heal(区域,bg=底色,dark=True,delta=22,pad=2,radius=4)`。只在区域内修复，自动排除保护区。省略 bg 时整个选区都会被修复，限已经精确勾出的笔画。检查原文外描边是否也被清干净。
- 大面积渐变先沿同一材质取多个样点。用 `yy,xx=np.ogrid[:A.size[1],:A.size[0]]` 配合 `A.ramp(xx+.1*yy,[100,150,200],["775166","9b7283","cfa2bb"])` 得到色场，交给 `A.shape(多边形,色场,blur=1.2,grain=.8)`。坐标需递增。只在受损部位恢复，不能把整块图刷成同色。
- 跨越头发、衣物、门框等，先分材质修复，再接通轮廓、阴影、排线和分格线。`A.line(点列,颜色,宽度,a=1,soft=1,j=.32)` 控制透明度、平滑和抖动。直框线降低 soft 与 j。被完全遮住的结构只能推测。需要保留的细节可在落字前从 `A.orig` 精确复制回 `A.im`。用 `Image.fromarray(A.im)` 随时检查底图。

只交底图时用下面的检查和另存方式。不要添加占位字层。检查所有接缝和残笔。

~~~python
import numpy as np
from PIL import Image
changed = np.any(A.im != A.orig, axis=2)
if not changed.any() or np.any(changed & ((A.allowed == 0) | (A.protected != 0))):
    raise ValueError("Check repairs and masks")
out.mkdir(parents=True, exist_ok=True)
with (out / "base.png").open("xb") as f:
    Image.fromarray(A.im).save(f, format="PNG")
Image.fromarray(changed).save(out / "diff.png")
~~~
