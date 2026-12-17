# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.5.5","pillow==13.0.0","scipy==1.18.1","opencv-python-headless==5.1.0.95","psd-tools==1.28.0","aggdraw==1.5.0","attrs==26.1.0"]
# ///
"""Run local, reviewed page recipes. Never execute code embedded in input art."""

import argparse
import json
import runpy
import sys
from pathlib import Path


sys.dont_write_bytecode = True
import letterbank as bank

ROOT = Path(__file__).resolve().parents[1]


def measure(args):
    """Estimate a starting ink color and weight on an isolated, contrasting glyph."""
    import cv2 as cv
    import numpy as np
    from PIL import Image, ImageOps
    with Image.open(args.source) as src:
        im = ImageOps.exif_transpose(src).convert("RGB")
        x, y, u, v = args.crop
        if not (0 <= x < u <= im.width and 0 <= y < v <= im.height):
            raise ValueError("bad crop")
        pixels = np.asarray(im.crop(args.crop))
    gray = cv.cvtColor(pixels, cv.COLOR_RGB2GRAY)
    mode = cv.THRESH_BINARY if args.light else cv.THRESH_BINARY_INV
    _, mask = cv.threshold(gray, 0, 255, mode | cv.THRESH_OTSU)
    fraction = round(float((mask > 0).mean()), 3)
    if not 0.002 < fraction < 0.7:
        raise ValueError(
            "Check crop and polarity. Include a narrow margin of blank paper."
        )
    dist = cv.distanceTransform(mask, cv.DIST_L2, 5)
    ridges = (dist > 0) & (dist >= cv.dilate(dist, np.ones((3, 3), np.uint8)))
    width = max(1.0, float(2 * np.median(dist[ridges])) - 0.65)

    def color(select):
        return bytes(np.median(pixels[select], axis=0).astype("uint8")).hex()

    print(
        json.dumps(
            {
                "ink": color(ridges),
                "paper": color(mask == 0),
                "fraction": fraction,
                "approx_width_px": round(width, 2),
                "initial_wt": round(width / min(u - x, v - y), 3),
            }
        )
    )


def median_rows(path, chars):
    if path.is_dir():
        for ch in list(chars):
            if ch in r'\/:*?"<>|.':
                continue
            f = path / (ch + ".json")
            if f.is_file():
                yield ch, json.loads(f.read_text(encoding="utf-8-sig"))["medians"]
    else:
        with path.open(encoding="utf-8-sig") as f:
            for line in f:
                if not chars:
                    break
                if not line.strip():
                    continue
                obj = json.loads(line)
                if obj.get("character") in chars:
                    yield obj["character"], obj["medians"]


def compact(medians):
    import numpy as np
    result = []
    for raw in medians:
        p = np.array(raw, dtype=float)
        if p.ndim != 2 or p.shape[1] != 2 or len(p) < 2 or not np.isfinite(p).all():
            raise ValueError("invalid median stroke")
        # Conventional 1024-unit Chinese stroke space, baseline -124 and top 900.
        q = np.rint((p * [1, -1] + [0, 900]) * 96 / 1024 + 2).clip(0, 99).astype(int)
        words = [f"{x:02d}{y:02d}" for x, y in q]
        result.append(" ".join(words))
    if not result:
        raise ValueError("no medians")
    return "/".join(result)


def preflight(opts):
    import atelier as A
    A.prepare(getattr(opts, "style", None), opts.extra)
    missing = dict.fromkeys(
        ch for ch in opts.text if not ch.isspace() and ch not in A.glyphs
    )
    new = {}
    if opts.data:
        if not opts.save:
            raise ValueError("--data needs --save NEW.txt")
        for ch, medians in median_rows(opts.data, missing):
            if ch not in missing:
                continue
            new[ch] = compact(medians)
            del missing[ch]
        if new:
            with opts.save.open("x", encoding="utf8") as out:
                for ch, st in new.items():
                    out.write(ch + " " + st + "\n")
            A.load_strokes(opts.save)
    print("Imported:", "".join(new) or "none", " Missing:", "".join(missing) or "none")
    if missing:
        raise SystemExit(2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="cmd", required=True)
    p = commands.add_parser(
        "demo", help="create and localize a synthetic panel in an empty directory"
    )
    p.add_argument("out", type=Path)
    p = commands.add_parser("preview", help="produce a labelled crop or small proof")
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--crop", nargs=4, type=int)
    p.add_argument("--grid", type=int)
    p.add_argument("--limit", type=int, default=960)
    p = commands.add_parser(
        "measure", help="estimate ink color and width for one isolated glyph"
    )
    p.add_argument("source", type=Path)
    p.add_argument("--crop", nargs=4, type=int, required=True)
    p.add_argument("--light", action="store_true")
    p = commands.add_parser(
        "glyphs",
        help="check text and optionally prepare missing glyphs from local stroke data",
    )
    p.add_argument("text")
    p.add_argument("--extra", type=Path)
    p.add_argument("--data", type=Path)
    p.add_argument("--save", type=Path)
    p.add_argument("--style")
    p = commands.add_parser(
        "library", help="list local styles, sources, variants and pen settings"
    )
    p.add_argument("--full", action="store_true", help="include glyphs, pen and sources")
    p.add_argument(
        "--seed",
        action="store_true",
        help="also back up the bundled profiles in the shared library",
    )
    p = commands.add_parser(
        "archive", help="archive reviewed glyphs from one or more final QA reports"
    )
    p.add_argument("reports", nargs="+", type=Path)
    p.add_argument("--style", required=True)
    p.add_argument("--source", required=True)
    p.add_argument(
        "--chars",
        help="limit to selected rendered glyphs, including existing shapes for a new pen",
    )
    p.add_argument("--reviewed", action="store_true", required=True)
    p = commands.add_parser(
        "run", help="run a trusted local Python recipe with render(source, out)"
    )
    p.add_argument("recipe", type=Path)
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    args = parser.parse_args()
    if args.cmd == "demo":
        runpy.run_path(str(ROOT / "references/demo.py"))["demo"](args.out)
    elif args.cmd == "measure":
        measure(args)
    elif args.cmd == "preview":
        from PIL import Image
        from deliver import preview
        if args.output.resolve() == args.source.resolve():
            raise ValueError("keep original separate")
        with Image.open(args.source) as src:
            print(
                "Input",
                src.size,
                "preview",
                preview(src, args.output, args.crop, args.grid, args.limit),
            )
    elif args.cmd == "glyphs":
        preflight(args)
    elif args.cmd == "library":
        bank.inspect_library(args.seed, args.full)
    elif args.cmd == "archive":
        bank.archive(args)
    elif args.cmd == "run":
        runpy.run_path(str(args.recipe.resolve()))["render"](
            args.source.resolve(), args.out.resolve()
        )
if __name__ == "__main__":
    main()
