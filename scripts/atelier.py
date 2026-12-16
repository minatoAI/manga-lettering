"""Single-page lettering and restoration primitives. Start each page with begin()."""

import itertools
import random
from pathlib import Path

import cv2 as cv
import letterbank as bank
import numpy as np
from PIL import Image, ImageOps
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.ndimage import gaussian_filter1d

cv.setNumThreads(3)


def rgb(c):
    return np.array(list(bytes.fromhex(c)) if type(c) == str else c, dtype=float)


def pts(s):
    return (
        np.array([float(t) for t in s.split()]).reshape(-1, 2)
        if type(s) == str
        else np.array(s, float)
    )


def curve(p, soft=1):
    p = pts(p)
    if len(p) < 2:
        return p
    t = np.r_[
        0, np.cumsum(np.maximum(0.01, np.linalg.norm(np.diff(p, axis=0), axis=1)))
    ]
    u = np.linspace(0, t[-1], 2 + int(t[-1] * 1.7))
    l = np.array([np.interp(u, t, a) for a in p.T]).T
    return (
        l
        if not soft or len(p) < 3
        else l * (1 - soft) + CubicSpline(t, p, bc_type="natural")(u) * soft
    )


def blend(dest, src, a):
    a = a[..., None]
    dest[:] = np.clip(dest * (1 - a) + a * src + 0.5, 0, 255).astype("uint8")


def shape(s, c, stroke=0, soft=0, blur=0.4, alpha=1, jitter=0, grain=0):
    p = curve(s, soft)
    if jitter:
        p += rng.normal(size=p.shape) * jitter
    pad = int(4 + stroke + blur * 3)
    x, y = np.maximum(0, p.min(0).astype(int) - pad)
    u, v = np.minimum(size, p.max(0).astype(int) + pad)
    if u <= x or v <= y:
        raise ValueError("shape outside canvas")
    m = np.zeros(((v - y) * 3, (u - x) * 3), np.uint8)
    z = np.int32((p - [x, y]) * 3 + 1)
    if stroke:
        cv.polylines(m, [z], False, 255, max(1, int(stroke * 3)), cv.LINE_AA)
    else:
        cv.fillPoly(m, [z], 255, cv.LINE_AA)
    m = cv.resize(m, (u - x, v - y), interpolation=cv.INTER_AREA)
    if blur:
        m = cv.GaussianBlur(m, (0, 0), blur)
    color = c[y:v, x:u] if isinstance(c, np.ndarray) and c.ndim == 3 else rgb(c)
    if grain:
        color = color.astype(float) + rng.normal(0, grain, (v - y, u - x, 1))
    blend(im[y:v, x:u], color, m.astype(float) * (alpha / 255))


def line(s, c, w, a=1, soft=1, j=0.32):
    shape(s, c, w, soft, 0.42, a, j)


def textclear(s, bg, dark=True, delta=23, pad=3):
    p = pts(s).astype("int32")
    x, y, w, h = cv.boundingRect(p)
    x0, y0 = max(0, x - 10), max(0, y - 10)
    w = min(size[0], x + w + 10) - x0
    h = min(size[1], y + h + 10) - y0
    x, y = x0, y0
    if min(w, h) <= 0:
        raise ValueError("mask outside canvas")
    a = im[y : y + h, x : x + w]
    m = np.zeros((h, w), np.uint8)
    cv.fillPoly(m, [p - np.int32([x, y])], 255)
    color = rgb(bg)
    d = (a.astype(float) - color).mean(2)
    m[(d if not dark else -d) < delta] = 0
    k = cv.getStructuringElement(cv.MORPH_ELLIPSE, (2 * pad + 1, 2 * pad + 1))
    m = cv.GaussianBlur(cv.dilate(m, k), (5, 5), 0.8)
    blend(a, color + rng.normal(0, 0.68, (h, w, 1)), m / 255)


def ramp(axis, coords, colors):
    colors = np.array([rgb(c) for c in colors])
    f = PchipInterpolator(coords, colors)
    return np.broadcast_to(
        np.clip(f(np.clip(axis, *[coords[0], coords[-1]])), 0, 255).astype("uint8"),
        im.shape,
    )


ASSETS = Path(__file__).resolve().parents[1] / "assets"
R = np.random.default_rng(808)
glyphs = {}


active_pen = {}
used = {}


def install_glyphs(data, overwrite=True):
    for ch, raw in data.items():
        if overwrite or ch not in glyphs:
            glyphs[ch] = [
                np.array([(int(p[:2]), int(p[2:])) for p in stroke.split()], float)
                for stroke in raw.split("/")
            ]


def load_strokes(path, *, overwrite=True):
    path = Path(path)
    if path.suffix.lower() == ".json":
        profile = bank.decode(path.read_bytes())
        install_glyphs(profile["glyphs"], overwrite)
        if overwrite:
            active_pen.clear()
            active_pen.update(profile["pen"])
    else:
        install_glyphs(bank.parse(path.read_text(encoding="utf-8-sig")), overwrite)


def prepare(style=None, strokes=None, pen=None):
    data, settings = bank.lookup(style)
    glyphs.clear()
    active_pen.clear()
    used.clear()
    install_glyphs(data)
    active_pen.update(settings)
    if strokes:
        load_strokes(strokes)
    if pen is not None:
        active_pen.update(bank.pack("project", "project", {}, pen)["pen"])


def remember(ch):
    # Preserve portable integer skeletons only. Freeform paths stay in the recipe.
    if not isinstance(ch, str):
        return
    strokes = glyphs[ch]
    if any(
        len(q) < 2
        or not np.isfinite(q).all()
        or np.any(q < 0)
        or np.any(q > 99)
        or not np.array_equal(q, np.rint(q))
        for q in strokes
    ):
        print("Recipe-only glyph (non-grid):", ch)
        return
    raw = "/".join(" ".join(f"{int(x):02}{int(y):02}" for x, y in q) for q in strokes)
    if used.setdefault(ch, raw) != raw:
        raise ValueError(
            f"Two shapes for {ch} on one page. Keep one as a freeform path."
        )


def require(text):
    missing = "".join(
        dict.fromkeys(ch for ch in text if ch not in glyphs and not ch.isspace())
    )
    if missing:
        raise ValueError(
            f"Missing glyphs: {missing}. Add a project strokes file or import local medians before rendering."
        )


def begin(source, *, seed=808, repair_seed=106, strokes=None, style=None, pen=None):
    global im, orig, rng, size, layers, layer, allowed, protected, source_path
    global clip_events, rand
    source_path = Path(source).resolve()
    with Image.open(source) as raw:
        src = ImageOps.exif_transpose(raw)
        if ("A" in src.getbands() or "transparency" in src.info) and src.convert(
            "RGBA"
        ).getchannel("A").getextrema()[0] < 255:
            raise ValueError(
                "Transparent source: prepare an approved opaque working copy explicitly"
            )
        im = np.array(src.convert("RGB")).copy()
    orig = im.copy()
    size = im.shape[1], im.shape[0]
    layers = []
    layer = None
    clip_events = []
    allowed = np.zeros(im.shape[:2], np.uint8)
    protected = np.zeros_like(allowed)
    rng = np.random.default_rng(repair_seed)
    rand = random.Random(repair_seed - 63)
    if seed is not None:
        R.bit_generator.state = np.random.default_rng(seed).bit_generator.state
    prepare(style, strokes, pen)


def region(poly):
    if (
        len(poly) == 4
        and all(np.isscalar(z) for z in poly)
        and not isinstance(poly, str)
    ):
        x, y, u, v = map(int, poly)
        if not (0 <= x < u <= size[0] and 0 <= y < v <= size[1]):
            raise ValueError(f"bad box {poly}")
        poly = [(x, y), (u - 1, y), (u - 1, v - 1), (x, v - 1)]
    points = pts(poly).astype("int32")
    if len(points) < 3 or np.any(points < 0) or np.any(points >= size):
        raise ValueError(f"bad polygon {points}")
    return points


def allow(*polys):
    for p in polys:
        cv.fillPoly(allowed, [region(p)], 1)


def protect(*polys):
    for p in polys:
        cv.fillPoly(protected, [region(p)], 1)


def heal(poly, *, bg=None, dark=True, delta=22, pad=2, radius=4):
    # Restrict writes to the polygon. For detailed art use a narrow hand mask.
    contour = region(poly)
    x, y, w, h = cv.boundingRect(contour)
    margin = 2 * radius + pad + 6
    x0, y0 = max(0, x - margin), max(0, y - margin)
    roi = im[y0 : y + h + margin, x0 : x + w + margin]
    mask = np.zeros(roi.shape[:2], np.uint8)
    cv.fillPoly(mask, [contour - np.int32([x0, y0])], 255)
    mask[protected[y0 : y0 + len(mask), x0 : x0 + mask.shape[1]] != 0] = 0
    if bg is not None:
        diff = (roi.astype(float) - rgb(bg)).mean(2)
        ink = np.uint8((-diff if dark else diff) >= delta) * 255
        ink = cv.bitwise_and(ink, mask)
        mask = cv.bitwise_and(mask, dist(ink, pad))
    if not np.any(mask):
        raise ValueError("Empty repair mask. Verify background and polarity.")
    roi[:] = cv.inpaint(roi, mask, radius, cv.INPAINT_TELEA)


def sample(x, y, r=2):
    if not (0 <= x < size[0] and 0 <= y < size[1]):
        raise ValueError((x, y))
    return bytes(
        np.median(
            orig[max(0, y - r) : y + r + 1, max(0, x - r) : x + r + 1], axis=(0, 1)
        ).astype("uint8")
    ).hex()


def transform(p, x, y, w, h, theta):
    a = np.deg2rad(theta)
    co = np.cos(a)
    si = np.sin(a)
    return ((p - 50) * [w / 100, h / 100]) @ np.array([[co, si], [-si, co]]) + [x, y]


def inkpaths(ch, x, y, w, h, theta=0, jit=1.15, *, record=True):
    if isinstance(ch, str):
        require(ch)
        if record:
            remember(ch)
    p = glyphs[ch] if type(ch) == str else ch
    out = []
    shear = R.uniform(-0.045, 0.045)
    for q in p:
        q = q.copy()
        q[:, 0] += (q[:, 1] - 50) * shear
        q += R.normal(0, jit * 0.58, q.shape) + R.uniform(-jit, jit, (1, 2))
        t = transform(q, x, y, w, h, theta)
        c = curve(t, 0.95 if ch in ["。", "～", "？"] else 0.67 if ch == "了" else 0.47)
        if len(c) > 3:
            for s, k in [(2.3, 0.14), (6.8, w * 0.0038)]:
                c += (
                    gaussian_filter1d(R.normal(size=c.shape), s, axis=0)
                    * k
                    * np.sqrt(s * 3)
                )
        out.append(c)
    return out


def pen(p, w, sc=4, wt=0.23, rough=0.18, cap=0.1):
    a = np.concatenate(p)
    pad = int(16 + w * 1.3)
    x, y = np.maximum(0, a.min(0).astype(int) - pad)
    u, v = np.minimum(size, a.max(0).astype(int) + pad)
    if u <= x or v <= y:
        raise ValueError("stroke outside canvas")
    if np.any(a - w / 2 < 0) or np.any(a + w / 2 >= size):
        clip_events.append("pen near page edge")
    m = np.zeros(((v - y) * sc, (u - x) * sc), np.uint8)
    for l in p:
        n = len(l)
        t = np.linspace(0, 1, n)
        r = 0.5 * w * sc * R.uniform(0.88, 1.09)
        taper = R.uniform(0.12, 0.6) if n > 11 else 0.15
        thick = (
            r
            * (
                1
                + wt * np.sin(t * R.uniform(2, 6) + R.uniform(-0.9, 2))
                + (R.normal(size=n) * rough * sc / (r * 1.5))
            )
            * (1 - (np.abs(t * 2 - 1) ** 3) * taper)
        )
        thick = np.maximum(thick, r * 0.28)
        vec = np.gradient(l, axis=0)
        vec /= np.maximum(np.linalg.norm(vec, axis=1, keepdims=True), 0.001)
        offsets = np.stack([-vec[:, 1], vec[:, 0]], axis=1) * thick[:, None]
        z = (l - [x, y] + 0.5) * sc
        cv.fillPoly(
            m,
            [np.int32(np.concatenate((z + offsets, (z - offsets)[::-1])))],
            255,
            cv.LINE_AA,
        )
        for i in [0, -1]:
            cv.circle(
                m,
                tuple(np.int32(z[i])),
                max(1, int(thick[i] * (1 + cap))),
                255,
                -1,
                cv.LINE_AA,
            )
        if n > 3:
            cv.polylines(
                m, [np.int32(z)], False, 255, max(1, int(r * 0.92)), cv.LINE_AA
            )
    m = cv.resize(m, (u - x, v - y), interpolation=cv.INTER_AREA).astype(float) / 255
    return (x, y, m)


def dist(m, sz):
    k = cv.getStructuringElement(cv.MORPH_ELLIPSE, (2 * abs(sz) + 1,) * 2)
    return (cv.dilate if sz > 0 else cv.erode)(m, k)


def paint(layer, g, c, a=1.0, sigma=0.46, grain=4, offset=(0, 0)):
    x, y, m = g
    x += offset[0]
    y += offset[1]
    h, w = m.shape
    if sigma:
        m = cv.GaussianBlur(m, (0, 0), sigma)
    m = np.clip(m * a, 0, 1)[..., None]
    if layer is None:
        raise ValueError("call add(name) first")
    col = np.clip(rgb(c) + R.normal(0, grain, (h, w, 1)), 0.0, 255.0)
    x0, y0 = max(0, x), max(0, y)
    u, v = min(x + w, size[0]), min(y + h, size[1])
    if u <= x0 or v <= y0:
        raise ValueError("lettering outside canvas")
    sl = np.s_[y0 - y : v - y, x0 - x : u - x]
    if np.count_nonzero(m[sl] > 0.002) < np.count_nonzero(m > 0.002):
        clip_events.append("ink clipped")
    m = m[sl]
    col = col[sl]
    ar = layer[y0:v, x0:u]
    old = ar[:, :, 3:] / 255 * (1 - m)
    total = old + m
    ar[:, :, :3] = np.clip(
        (ar[:, :, :3] * old + col * m) / np.maximum(total, 0.00001) + 0.5, 0, 255
    )
    ar[:, :, 3:] = np.uint8(total * 255 + 0.5)


def add(title, seed=None):
    global layer
    if seed is not None:
        R.bit_generator.state = np.random.default_rng(seed).bit_generator.state
    layer = np.zeros((*im.shape[:2], 4), "uint8")
    layers.append((title, layer))


def txt(
    s,
    x,
    y,
    w,
    h,
    dy,
    c,
    wt=0.085,
    t=0,
    dx=0,
    rot=3,
    *,
    jit=1.15,
    pressure=0.23,
    rough=None,
    retrace=None,
):
    require(s)
    if retrace is None:
        retrace = w > 65
    if rough is None:
        rough = 0.34 if c == "fffdfd" else 0.23
    for i, ch in enumerate(s):
        if ch.isspace():
            continue
        ww = w * R.uniform(0.93, 1.05)
        hh = h * R.uniform(0.93, 1.04)
        if ch in "。？…！":
            ww *= 0.81
            hh *= 0.9
        if ch in "嘛魔随碰戴":
            ww *= 1.05
        p = inkpaths(
            ch,
            x + dx * i + R.uniform(-0.04, 0.04) * w,
            y + i * dy + R.uniform(-0.023, 0.023) * h,
            ww,
            hh,
            t + R.uniform(-rot, rot) + (90 if ch in "…～" and abs(dx) > abs(dy) else 0),
            jit,
        )
        pw = wt * min(w, h) * (1.16 if len(p) < 4 else 0.85 if len(p) > 10 else 1.0)
        if ch == "。":
            pw *= 0.79
        if ch in "…？！":
            pw *= 1.05
        g = pen(p, pw, wt=pressure, rough=rough)
        if retrace:
            paint(layer, g, c, 0.49, 0.61, 11, (2, 1))
            paint(layer, pen(p, pw * 0.66, rough=0.42), c, 0.49, 0.55, 8, (-2, 0))
        paint(layer, g, c, 0.88 if retrace else 0.973, 0.395, 8)


def flood(m, sz):
    p = cv.copyMakeBorder(m, sz + 4, sz + 4, sz + 4, sz + 4, cv.BORDER_CONSTANT)
    return p


def halo(g, sz, alpha=1, extra=0, color="fffefe"):
    x, y, m = g
    k = sz + 4
    a = dist(flood((m > 0.31).astype(float), sz), sz)
    if extra:
        a = dist(dist(a, extra), -extra)
    if sz >= 6:
        z = np.uint8(a * 255)
        cv.floodFill(z, None, (0, 0), 255)
        a[z == 0] = 1.0
    a = cv.GaussianBlur(a, (0, 0), 0.42)
    h, w = a.shape
    dx = R.normal(0, 0.35, (h, w, 2)).astype("float32")
    yy, xx = np.mgrid[:h, :w]
    d = cv.GaussianBlur(dx, (0, 0), 3.5) * 9 + dx * 0.39
    a = cv.remap(
        a, (xx + d[:, :, 0]).astype("f"), (yy + d[:, :, 1]).astype("f"), cv.INTER_LINEAR
    )
    paint(layer, (x - k, y - k, a), color, alpha, 0.28, 1.15)


def effect(data, c="443e45", sz=7, heavy=False, outline="fffefe"):
    strokes = []
    for ch, x, y, w, h, t, ww in data:
        p = inkpaths(ch, x, y, w, h, t, 0.72) if isinstance(ch, str) else ch
        g = pen(p, ww, rough=0.4 if heavy else 0.31, wt=0.18)
        strokes.append((p, g, ww))
        if sz:
            halo(g, sz, extra=2, color=outline)
    for p, g, ww in strokes:
        if heavy:
            trans = [v + [R.uniform(-3, 3), R.uniform(-2.6, 2.6)] for v in p]
            paint(
                layer,
                pen(trans, ww * 1.11, rough=0.67),
                c,
                0.44,
                0.63,
                9,
                (int(ww * 0.18), 1),
            )
            paint(layer, g, c, 0.54, 0.32, 11)
            paint(
                layer,
                pen([v + [-0.7, 1] for v in p], ww * 0.56, rough=0.49),
                "383739",
                0.52,
                0.32,
                10,
            )
            paint(
                layer,
                pen([v + [-ww * 0.16, 0] for v in p], ww * 0.32, rough=0.32),
                "484448",
                0.39,
                0.23,
                9,
            )
            for k in range(4):
                q = []
                for v in p:
                    dv = np.gradient(v, axis=0)
                    norm = np.stack([-dv[:, 1], dv[:, 0]], axis=1) / np.maximum(
                        0.01, np.linalg.norm(dv, axis=1, keepdims=True)
                    )
                    q.append(
                        v
                        + norm * (ww * (k - 1.65) * 0.266)
                        + R.normal(0, 0.17, v.shape)
                    )
                paint(
                    layer,
                    pen(q, ww * R.uniform(0.09, 0.17), rough=0.31),
                    "38363b" if k % 2 else "b8b2b9",
                    0.34 if k % 2 else 0.26,
                    0.32,
                    17,
                )
        else:
            paint(layer, g, c, 0.91, 0.46, 10)
            paint(layer, pen(p, ww * 0.46, rough=0.23), c, 0.67, 0.4, 6, (0, 1))


def double(p, weight):
    sc = 3
    a = np.concatenate(p)
    pad = max(50, int(weight) + 10)
    x, y = np.int32(a.min(0)) - pad
    u, v = np.int32(a.max(0)) + pad
    m = np.zeros(((v - y) * sc, (u - x) * sc), "uint8")
    for l in p:
        t = np.linspace(0, 1, len(l))
        rad = weight * sc / 2 * R.uniform(0.95, 1.11)
        r = rad * (1 + 0.058 * np.sin(t * 5 + R.uniform(0, 5))) + R.normal(
            0, sc * 0.21, len(l)
        )
        vec = np.gradient(l, axis=0)
        vec /= np.maximum(np.linalg.norm(vec, axis=1, keepdims=True), 0.001)
        offsets = np.stack([-vec[:, 1], vec[:, 0]], axis=1) * r[:, None]
        z = (l - [x, y] + 0.5) * sc
        z[0] -= vec[0] * rad * 0.54
        z[-1] += vec[-1] * rad * 0.54
        cv.fillPoly(
            m,
            [np.int32(np.concatenate((z + offsets, (z - offsets)[::-1])))],
            255,
            cv.LINE_AA,
        )
        cv.polylines(
            m, [np.int32(z[1:-1])], False, 255, max(1, int(rad * 0.71)), cv.LINE_AA
        )
    m = cv.GaussianBlur(m, (0, 0), 1.5)
    m = cv.resize(m, (u - x, v - y), interpolation=cv.INTER_AREA).astype("f") / 255
    return (x, y, m)


def block(
    text,
    x,
    y,
    w,
    h,
    angle,
    weight,
    halo_size,
    *,
    paths=None,
    close=0,
    patch=None,
    fill="ffffff",
    edge="292729",
    outline="fffefe",
):
    if paths is None:
        p = inkpaths(text, x, y, w, h, angle, 0.30)
    else:
        # Preserve the original RNG sequence for replay, without recording a
        # substituted skeleton as the glyph actually drawn.
        if isinstance(text, str) and text in glyphs:
            inkpaths(text, x, y, w, h, angle, 0.30, record=False)
        p = paths
    g = double(p, weight)
    xx, yy, m = g
    if close:
        z = np.uint8(m > 0.45)
        cv.floodFill(z, None, (0, 0), 1)
        nlab, lab, stats, _ = cv.connectedComponentsWithStats(1 - z)
        for num in range(1, nlab):
            if stats[num, 4] < close:
                m[lab == num] = 1.0
        m[:] = dist(dist(m, 2), -2)
        if patch:
            cv.ellipse(
                m, (patch[0] - xx, patch[1] - yy), patch[2], patch[3], 0, 360, 1.0, -1
            )
    if halo_size:
        halo(g, halo_size, extra=5, color=outline)
    rough = R.normal(0, 1.0, (*m.shape, 2)).astype("f")
    a, b = np.indices(m.shape, dtype="f")
    for j, k, c, alpha, off in [
        (6, 0.38, "49474a", 0.61, (3, 4)),
        (3, 0.38, "474548", 0.76, (-2, -1)),
        (2, 0.195, edge, 0.96, (0, 0)),
    ]:
        offmap = cv.GaussianBlur(rough, (0, 0), 4) * 14 * k + rough * k
        v = cv.remap(m, b + offmap[:, :, 1], a + offmap[:, :, 0], cv.INTER_LINEAR)
        s = dist(v, j) - dist(v, -j)
        paint(layer, (xx, yy, s), c, alpha, 0.26, 9, off)
    paint(layer, (xx, yy, dist(m, -2)), fill, 1, 0.29, 1.4)


def fx(
    text,
    x,
    y,
    w,
    h,
    weight,
    slant=None,
    edge=0,
    white=False,
    angle=0,
    *,
    seed=None,
    title=None,
):
    """One tapered, outlined glyph or handwritten Latin run on a new layer.
    Caller defines the allowed region. The center and size refer to the full run.
    """
    if not text or any(c.isspace() for c in text) or min(w, h, weight) <= 0 or edge < 0:
        raise ValueError(
            "Specify a nonempty run, positive dimensions and nonnegative edge"
        )
    require(text)
    pen_style = active_pen
    shear = pen_style.get("slant", 0) if slant is None else slant
    seed = int(x) if seed is None else seed
    rand_local = np.random.default_rng(seed)
    t = np.deg2rad(angle)
    rot = np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
    widths = [
        0.35 if c in "il" else 0.52 if c in "jfrt" else 1.15 if c in "mw" else 1
        for c in text
    ]
    cursor = 0
    paths = []
    for ch, advance in zip(text, widths):
        remember(ch)
        for p in glyphs[ch]:
            q = (p - 50) * [w / 100, h / 100]
            if len(text) > 1:
                q[:, 0] = (
                    (p[:, 0] - 50) * min(advance * 1.12, 1.1) / 100
                    + cursor
                    + advance / 2
                ) * w / sum(widths) - w / 2
            q[:, 0] -= q[:, 1] * shear
            paths.append(
                q @ rot.T + rand_local.normal(0, pen_style.get("jitter", 0.32), q.shape)
            )
        cursor += advance
    # Tight mask with integer origin keeps the previous 4x sampling lattice.
    coords = np.concatenate(paths)
    pad = int(np.ceil(weight * 1.2 + edge + 3))
    origin = np.floor(coords.min(0)).astype(int) - pad
    width, height = np.ceil(coords.max(0)).astype(int) + pad - origin
    sc = 4
    if width > size[0] * 3 or height > size[1] * 3:
        raise ValueError("Oversized effect")
    m = np.zeros((height * sc, width * sc), np.uint8)
    for q in paths:
        q = q - origin
        for j, (a, b) in enumerate(itertools.pairwise(q)):
            v = b - a
            length = np.linalg.norm(v)
            if length < 1e-6:
                continue
            n = np.array([-v[1], v[0]]) / length * weight * 0.5
            k = pen_style.get("start", 0.56) if j == 0 else 1
            f = pen_style.get("end", 0.5) if j == len(q) - 2 else 1
            cv.fillConvexPoly(
                m,
                np.int32(
                    np.array(
                        [
                            a + n * k,
                            a + 0.23 * v + n * 1.08,
                            b + n * f,
                            b - n * f,
                            a + 0.23 * v - n,
                            a - n * k,
                        ]
                    )
                    * sc
                ),
                255,
            )
            if j:
                cv.circle(m, np.int32(a * sc), int(weight * sc * 0.51), 255, -1)
    outer = dist(m, round(edge * sc)) if edge else m

    def small(a):
        return cv.resize(a, (width, height), interpolation=cv.INTER_AREA)

    alpha = small(outer)
    gray = small(m) if white else small(outer - m)
    if white and not edge:
        gray[:] = 255
    X, Y, W, H = cv.boundingRect(alpha)
    xx, yy = round(x), round(y)
    xx += int(origin[0]) + X
    yy += int(origin[1]) + Y
    if not W or xx < 0 or yy < 0 or xx + W > size[0] or yy + H > size[1]:
        raise ValueError("Empty or clipped sound effect")
    add(title or text + str(x), seed=seed)
    area = layer[yy : yy + H, xx : xx + W]
    area[:, :, 3] = alpha[Y : Y + H, X : X + W]
    area[:, :, :3] = gray[Y : Y + H, X : X + W, None]
    return (xx, yy, xx + W, yy + H)
