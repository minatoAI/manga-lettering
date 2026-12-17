"""Local review proofs and repeatable PNG / PSD export."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import atelier as A
import letterbank as bank
import numpy as np
from PIL import Image, ImageDraw, ImageOps
from psd_tools import PSDImage
from psd_tools.api.layers import PixelLayer


def preview(image, path, box=None, step=None, limit=960):
    im = ImageOps.exif_transpose(image).convert("RGB")
    x, y, u, v = box or (0, 0, *im.size)
    if not (0 <= x < u <= im.width and 0 <= y < v <= im.height):
        raise ValueError("bad crop")
    im = im.crop((x, y, u, v))
    if limit:
        im.thumbnail((limit, limit), Image.Resampling.LANCZOS)
    if step:
        if step < 1:
            raise ValueError("step must be positive")
        draw = ImageDraw.Draw(im, "RGBA")
        for axis, origin, end, length in [(0, x, u, im.width), (1, y, v, im.height)]:
            for n in range(origin, end, step):
                k = round((n - origin) * length / (end - origin))
                draw.line(
                    (k, 0, k, im.height) if not axis else (0, k, im.width, k),
                    (0, 116, 220, 65),
                )
                draw.text(
                    (k + 1, 1) if not axis else (1, k + 13),
                    str(n),
                    fill="#154277",
                    stroke_width=1,
                    stroke_fill="#ffffff",
                )
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, quality=88)
    return im.size


def compare(images, boxes, path, width=340):
    # One row per region, in reading order. Avoid resampling tiny writing.
    rows = []
    for box in boxes:
        crops = [img.crop(box) for img in images]
        for crop in crops:
            crop.thumbnail((width, width), Image.Resampling.LANCZOS)
        rows.append(crops)
    sheet = Image.new(
        "RGB",
        (len(images) * (width + 4) + 4, 4 + sum(row[0].height + 4 for row in rows)),
        "#ded9df",
    )
    y = 4
    for row in rows:
        for i, c in enumerate(row):
            sheet.paste(c, (4 + i * (width + 4) + (width - c.width) // 2, y))
        y += row[0].height + 4
    sheet.save(path, quality=88)


def write_psd(path, base, out, items):
    psd = PSDImage.frompil(out.convert("RGBA"))
    PixelLayer.frompil(base, psd, name="Base").name = "去字底图"
    for j, (name, crop, box) in enumerate(items):
        PixelLayer.frompil(
            crop, psd, name=f"Layer {j}", top=box[1], left=box[0]
        ).name = name
    psd.save(path)
    doc = PSDImage.open(path)
    if doc.size != out.size or [k.name for k in doc] != ["去字底图"] + [
        k[0] for k in items
    ]:
        raise ValueError("PSD geometry or layer list mismatch")
    image = Image.new("RGBA", doc.size)
    for item in doc:
        image.alpha_composite(item.topil().convert("RGBA"), (item.left, item.top))
    if not np.array_equal(np.asarray(image.convert("RGB")), np.asarray(out)):
        raise ValueError("PSD layer composite differs from final PNG")
    return int(
        np.abs(
            np.asarray(doc.topil().convert("RGB"), dtype=int) - np.asarray(out)
        ).max()
    )


def export(folder, stem, *, boxes=None, psd=True, allow_edge=False):
    if not stem or Path(stem).name != stem:
        raise ValueError("invalid stem")
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / f"{stem}_差异.png").resolve() == A.source_path:
        raise ValueError("source collision")
    base = Image.fromarray(A.im)
    out = base.convert("RGBA")
    touched = np.any(A.im != A.orig, axis=2)
    items = []
    for name, layer in A.layers:
        temp = Image.fromarray(layer)
        box = temp.getbbox()
        if not box:
            raise ValueError("empty lettering layer: " + name)
        crop = temp.crop(box)
        out.alpha_composite(crop, (box[0], box[1]))
        touched |= layer[:, :, 3] > 0
        items.append((name, crop, box))
    out = out.convert("RGB")
    if not items:
        raise ValueError(
            "No lettering. Save a separate bottom-layer proof before lettering."
        )
    outside = touched & (A.allowed == 0)
    protected = touched & (A.protected != 0)
    bad = outside | protected
    changed = np.any(np.asarray(out) != A.orig, axis=2)
    diff = np.zeros_like(A.orig)
    diff[touched] = [63, 114, 149]
    diff[changed] = [255, 218, 101]
    diff[bad] = [255, 0, 58]
    Image.fromarray(diff).save(folder / f"{stem}_差异.png")
    report = {
        "size": A.size,
        "layers": ["去字底图"] + [i[0] for i in items],
        "bounds": [i[2] for i in items],
        "outside_pixels": int(outside.sum()),
        "protected_pixels": int(protected.sum()),
        "changed_pixels": int(changed.sum()),
        "unchanged_percent": round(100 * (1 - changed.mean()), 3),
        "edge_events": A.clip_events,
    }
    if bad.any() or (A.clip_events and not allow_edge):
        raise ValueError(
            f"Check mask/edge; red bounds {Image.fromarray(bad).getbbox()}: {report}"
        )
    with TemporaryDirectory(dir=folder) as stage:
        p = Path(stage)
        base.save(p / f"{stem}_去字底图.png")
        out.save(p / f"{stem}_汉化.png")
        if psd:
            report["psd_preview_max_delta"] = write_psd(
                p / f"{stem}_分层.psd", base, out, items
            )
            report["psd_layers_match"] = True
        preview(out, p / f"{stem}_预览.jpg")
        if boxes:
            compare([Image.fromarray(A.orig), base, out], boxes, p / f"{stem}_局部.jpg")
        bank.snapshot(p, stem, A.used, A.active_pen, report)
        (p / f"{stem}_检查.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
        )
        files = list(p.iterdir())
        if any((folder / f.name).resolve() == A.source_path for f in files):
            raise ValueError("source collision")
        for f in files:
            f.replace(folder / f.name)
    print(stem, "size", A.size, "layers", len(items)+1, "outside/protected", 0, 0,
          "edge events", len(A.clip_events), "PSD delta", report.get("psd_preview_max_delta", "skipped"),
          folder / f"{stem}_检查.json")
    return report
