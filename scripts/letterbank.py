"""Reviewed lettering profiles. Only plain data is shared between projects."""

import hashlib
import json
import math
import os
import re
import tempfile
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets"
PEN = {"slant": (-2, 2), "jitter": (0, 5), "start": (0.05, 2), "end": (0.05, 2)}
BASE = "original"


def home():
    return (
        Path(
            os.environ.get("MANGA_LETTERING_LIBRARY")
            or Path.home() / "Documents" / "Codex" / "manga-lettering-data"
        )
        .expanduser()
        .resolve()
    )


def slug(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"[a-z0-9][a-z0-9-]{0,62}", value
    ):
        raise ValueError("Use a short lowercase style ID, digits and hyphens allowed")
    return value


def parse(text):
    glyphs = {}
    for i, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        ch, raw = line.split(maxsplit=1)
        if len(ch) != 1 or ch in glyphs or not ch.isprintable():
            raise ValueError(f"Invalid or repeated glyph at line {i}: {ch!r}")
        segments = [s.split() for s in raw.split("/")]
        if any(
            len(s) < 2 or any(not re.fullmatch("[0-9]{4}", p) for p in s)
            for s in segments
        ):
            raise ValueError(f"Invalid stroke for {ch} at line {i}")
        glyphs[ch] = "/".join(" ".join(s) for s in segments)
    return glyphs


def pack(style, source, glyphs, pen=None):
    if (
        not isinstance(source, str)
        or not source.strip()
        or len(source) > 160
        or not source.isprintable()
    ):
        raise ValueError("Supply a short, non-sensitive source label")
    if not isinstance(glyphs, dict) or not all(
        isinstance(v, str) for v in glyphs.values()
    ):
        raise ValueError("Expected glyph dictionary")
    checked = parse("\n".join(f"{k} {v}" for k, v in glyphs.items()))
    if checked != glyphs:
        raise ValueError("Noncanonical glyph data")
    if pen is None:
        pen = {}
    if not isinstance(pen, dict):
        raise TypeError("Invalid pen")
    for k, v in pen.items():
        if (
            k not in PEN
            or type(v) not in (int, float)
            or not math.isfinite(v)
            or not PEN[k][0] <= v <= PEN[k][1]
        ):
            raise ValueError(f"Invalid pen parameter {k}")
    return {
        "version": 1,
        "style": slug(style),
        "source": source,
        "glyphs": glyphs,
        "pen": pen,
    }


def encoded(profile):
    return (
        json.dumps(profile, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    ).encode("utf-8")


def decode(raw):
    data = json.loads(raw)
    if data.pop("version") != 1:
        raise ValueError("Unknown lettering profile version")
    return pack(**data)


def builtins():
    yield pack(
        BASE,
        "双页手稿",
        parse((ASSETS / "strokes.txt").read_text(encoding="utf-8-sig")),
    )
    yield decode((ASSETS / "sharp.json").read_bytes())
    yield pack(
        "latin",
        "手绘拼音与字母",
        parse((ASSETS / "latin.txt").read_text(encoding="utf-8-sig")),
    )


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def profiles():
    groups = {}

    def merge(p):
        style = p["style"]
        group = groups.setdefault(style, {"glyphs": {}, "pen": p["pen"], "sources": []})
        if group["pen"] != p["pen"]:
            raise ValueError(f"Conflicting pens in {style}, use a new style ID")
        for ch, path in p["glyphs"].items():
            if group["glyphs"].setdefault(ch, path) != path:
                raise ValueError(
                    f"Conflicting shape for {ch} in {style}, use a new style ID"
                )
        if p["source"] not in group["sources"]:
            group["sources"].append(p["source"])

    for p in builtins():
        merge(p)
    for path in sorted(home().glob("profile-*.json")):
        raw = path.read_bytes()
        if not re.fullmatch(
            r"profile-(?:[0-9]{10}-)?" + digest(raw) + r"\.json", path.name
        ):
            raise ValueError(
                f"Modified profile, restore its backup or isolate it: {path}"
            )
        merge(decode(raw))
    return groups


def lookup(style=None):
    groups = profiles()
    if style is not None and style not in groups:
        raise ValueError(f"Unknown style {style}. Check 'library'.")
    data = {}
    for group in groups.values():
        for ch, path in group["glyphs"].items():
            data.setdefault(ch, path)
    if style:
        data.update(groups[style]["glyphs"])
    return data, dict(groups[style]["pen"]) if style else {}


def publish(p, *, ordered=False):
    raw = encoded(p)
    folder = home()
    folder.mkdir(parents=True, exist_ok=True)
    prefix = "profile-"
    if ordered:
        # Preserve the first reviewed default even when later variants sort earlier by hash.
        nums = [
            int(m[1])
            for path in folder.glob("profile-*.json")
            if (m := re.match(r"profile-([0-9]{10})-", path.name))
        ]
        prefix += f"{max(nums, default=0) + 1:010d}-"
    final = folder / (prefix + digest(raw) + ".json")
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as f:
        tmp = Path(f.name)
        f.write(raw)
    try:
        try:
            os.link(tmp, final)
        except FileExistsError:
            if final.read_bytes() != raw:
                raise
    finally:
        tmp.unlink(missing_ok=True)
    return final


def inspect_library(seed=False, full=True):
    if seed:
        for p in builtins():
            publish(p)
    groups = profiles()
    print("Library:", home())
    for name, g in groups.items():
        if not full:
            print(name, len(g["glyphs"]))
            continue
        print(
            name,
            len(g["glyphs"]),
            "".join(sorted(g["glyphs"])),
            g["pen"],
            ", ".join(g["sources"]),
        )
    print("Unique:", len(lookup()[0]))


def snapshot(folder, stem, glyphs, pen, report):
    raw = encoded(pack("page", "page", glyphs, pen))
    (folder / f"{stem}_字形.json").write_bytes(raw)
    report["glyph_sha256"] = digest(raw)
    report["png_sha256"] = digest((folder / f"{stem}_汉化.png").read_bytes())


def reviewed_page(report):
    if not report.name.endswith("_检查.json"):
        raise ValueError("Provide a page QA report")
    qa = json.loads(report.read_bytes())
    if (
        qa["outside_pixels"]
        or qa["protected_pixels"]
        or qa["edge_events"]
        or not qa.get("psd_layers_match")
        or qa.get("psd_preview_max_delta") != 0
    ):
        raise ValueError(
            "Archive requires final PSD, clean bounds and matching preview"
        )
    stem = report.name.removesuffix("_检查.json")
    raw = report.with_name(stem + "_字形.json").read_bytes()
    if (
        digest(raw) != qa["glyph_sha256"]
        or digest(report.with_name(stem + "_汉化.png").read_bytes()) != qa["png_sha256"]
    ):
        raise ValueError("Changed snapshot or PNG. Review a fresh export.")
    return decode(raw)


def archive(args):
    if not args.reviewed:
        raise ValueError("Review final artwork before --reviewed")
    style = slug(args.style)
    if style in {p["style"] for p in builtins()} or style == "page":
        raise ValueError("Use a project-specific style ID")
    pages = [reviewed_page(x) for x in args.reports]
    groups = profiles()
    previous = groups.get(style, {"glyphs": {}, "pen": pages[0]["pen"]})
    selected = set(args.chars or "")
    seen = set()
    new = {}
    for page in pages:
        if page["pen"] != previous["pen"]:
            raise ValueError("Group by pen or use another style ID")
        for ch, path in page["glyphs"].items():
            seen.add(ch)
            if selected and ch not in selected:
                continue
            if previous["glyphs"].get(ch) == path:
                continue
            if not selected and any(
                g["glyphs"].get(ch) == path for g in groups.values()
            ):
                continue
            if ch in previous["glyphs"] or new.setdefault(ch, path) != path:
                raise ValueError(f"Use another style ID for a different {ch}")
    if selected - seen:
        raise ValueError(
            "Requested glyphs were not drawn: " + "".join(sorted(selected - seen))
        )
    if not new:
        print("No new glyphs.")
        return
    candidate = pack(style, args.source, new, previous["pen"])
    folder = home()
    folder.mkdir(parents=True, exist_ok=True)
    # Serialize writers. Recheck the merge under the lock before publishing.
    lock = folder / "archive.lock"
    lock.touch(exist_ok=False)
    try:
        if profiles() != groups:
            raise ValueError(
                "Library changed during archive. Retry the reviewed reports."
            )
        path = publish(candidate, ordered=True)
    finally:
        lock.unlink()
    print("Archived", style, "".join(sorted(new)), path)
