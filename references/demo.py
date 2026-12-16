"""Create the small synthetic test panel with 'demo', or use render as a recipe example."""

from pathlib import Path

import atelier as A
import numpy as np
from deliver import export
from PIL import Image, ImageDraw


def render(source, out):
    A.begin(source, strokes=Path(__file__).with_name("extra.txt"))
    A.require("欢迎回来咚")
    A.allow([340, 55, 461, 300], [35, 120, 250, 302])
    A.protect([363, 300, 445, 368])  # Keep the original heart
    A.textclear(
        "363 67 444 68 447 296 361 296", A.sample(353, 174), dark=True, delta=17, pad=2
    )
    # Restrict the gradient repair to the strokes, without painting over the door frame.
    A.heal(
        [(50, 157), (197, 133), (232, 239), (62, 268)],
        bg=A.sample(130, 149),
        delta=50,
        pad=2,
    )
    A.add("欢迎", seed=24)
    A.txt("欢迎回来", 405, 99, 48, 49, 55, "543b49", wt=0.073, t=-2, dx=-1)
    A.add("敲门", seed=38)
    A.effect([("咚", 139, 201, 142, 123, -12, 9)], "503944", sz=7, heavy=True)
    return export(out, "demo", boxes=[[305, 22, 495, 378], [16, 94, 273, 318]])


def demo(out):
    out = Path(out)
    out.mkdir(exist_ok=True, parents=True)
    src = out / "panel.png"
    if src.exists():
        raise FileExistsError("Use a fresh demo directory")
    panel = np.zeros((390, 520, 3), dtype=np.uint8)
    panel[:] = np.linspace([176, 114, 111], [255, 221, 181], 520).astype("uint8")
    image = Image.fromarray(panel)
    d = ImageDraw.Draw(image)
    ink = "#543b49"
    d.rectangle([8, 8, 511, 381], outline=ink, width=4)
    d.line([(265, 11), (264, 379)], fill=ink, width=6)
    d.line([(276, 11), (274, 379)], fill=ink, width=2)
    d.rounded_rectangle(
        [204, 312, 299, 326], radius=7, fill="#fff1d0", outline=ink, width=3
    )
    d.ellipse([310, 26, 492, 368], fill="#fff4dd", outline=ink, width=3)
    d.polygon([(321, 213), (281, 260), (332, 245)], fill="#fff4dd")
    d.line([(321, 213), (281, 260), (332, 245)], fill=ink, width=3)
    d.line(
        [
            (401, 344),
            (381, 324),
            (380, 314),
            (386, 309),
            (393, 309),
            (401, 317),
            (409, 309),
            (418, 309),
            (423, 316),
            (420, 326),
            (401, 344),
        ],
        fill="#bc435b",
        width=4,
        joint="curve",
    )
    # Original letter strokes for the two Japanese labels.
    for path in [
        [(386, 92), (415, 88)],
        [
            (397, 78),
            (398, 115),
            (396, 119),
            (386, 115),
            (388, 107),
            (409, 99),
            (418, 102),
            (420, 111),
            (414, 117),
            (406, 116),
        ],
        [(416, 79), (426, 87)],
        [(383, 146), (404, 143), (409, 149), (406, 165), (402, 172), (394, 169)],
        [(400, 132), (394, 153), (383, 171)],
        [(415, 138), (424, 151)],
        [(398, 187), (410, 191)],
        [
            (387, 202),
            (413, 198),
            (387, 224),
            (400, 214),
            (405, 215),
            (407, 224),
            (421, 224),
        ],
        [(392, 244), (390, 256), (392, 265), (396, 258)],
        [(413, 242), (415, 260), (410, 274), (397, 282)],
        [(76, 189), (119, 174), (132, 216), (84, 231)],
        [(147, 167), (170, 174)],
        [(157, 211), (187, 188), (198, 158)],
    ]:
        d.line(path, fill=ink, width=4 if path[0][0] > 300 else 8, joint="curve")
    image.save(src)
    return render(src, out)
