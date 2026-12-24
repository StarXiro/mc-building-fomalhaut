"""Evidence tracking and local, self-contained screenshot comparisons."""

import io
import json
import math
import re
from base64 import b64encode
from graphlib import TopologicalSorter
from hashlib import sha256
from html import escape
from pathlib import Path
from statistics import fmean

from materials import lab
from scene import coord, load
from survey import camera


def local(root, name):
    path = (root / name).resolve()
    if Path(name).is_absolute() or not path.is_relative_to(root):
        raise ValueError(f"expected relative path inside project: {name}")
    return path


def fingerprint(path):
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 256), b""):
            digest.update(chunk)
    return digest.hexdigest()


def order(steps):
    if not steps:
        raise ValueError("no work recorded")
    edges = {k: step.get("needs", []) for k, step in steps.items()}
    for key, needs in edges.items():
        if not isinstance(needs, list) or set(needs) - steps.keys():
            raise ValueError(f"invalid dependencies in {key}")
    return TopologicalSorter(edges).static_order()


def record(path, dest):
    root = path.resolve().parent
    if dest.resolve().parent != root:
        raise ValueError("keep the record beside the manifest")
    steps = load(path)["steps"]
    report = {}
    for key in order(steps):
        files = steps[key]["files"]
        if not files or not isinstance(files, list):
            raise ValueError(f"list the evidence files for {key}")
        report[key] = {
            "needs": steps[key].get("needs", []),
            "hashes": {f: fingerprint(local(root, f)) for f in files},
        }
    with dest.open("x", encoding="utf-8") as f:
        json.dump({"steps": report}, f, indent=2, ensure_ascii=False)
    return {"steps": list(report)}


def status(path):
    steps = load(path)["steps"]
    root = path.resolve().parent
    stale = {}
    for key in order(steps):
        changed = []
        for name, expected in steps[key]["hashes"].items():
            p = local(root, name)
            if not p.is_file() or fingerprint(p) != expected:
                changed.append(name)
        upstream = [s for s in steps[key]["needs"] if s in stale]
        if changed or upstream:
            stale[key] = {"files": changed, "upstream": upstream}
    return {"stale": list(stale), "reasons": stale}


def search(text, path):
    # Keep single-character lookups, but don't match longer words on one incidental glyph.
    single = set(re.findall(r"(?<![一-鿿])[一-鿿](?![一-鿿])", text))

    def terms(value):
        words = set(re.findall(r"[a-z0-9]+", value.lower()))
        words.update(re.findall(r"(?=([一-鿿]{2}))", value))
        return words | single.intersection(value)

    keys = terms(text)
    matches = []
    for item in load(path)["lessons"]:
        score = len(terms(item["problem"]) & keys) * 3 + len(
            keys & terms(item["check"] + " " + item["exception"])
        )
        if score:
            matches.append((score, item))
    return [item for _, item in sorted(matches, key=lambda pair: -pair[0])[:5]]


def picture(path):
    from PIL import Image

    with Image.open(path, formats=["PNG", "JPEG", "WEBP"]) as im:
        if im.width * im.height > 20000000:
            raise ValueError("crop large screenshots first")
        return im.convert("RGB")


def catalog(manifest, dest):
    """Reduce user-selected face swatches to summary colors. Keep the pixels local."""
    from PIL import Image

    from materials import SIDES
    from scene import state

    root = manifest.resolve().parent
    data = load(manifest)
    for part in data["parts"]:
        part["state"] = state(part["state"])
        for face, name in part.pop("textures").items():
            if face not in SIDES:
                raise ValueError("unknown face")
            with Image.open(local(root, name), formats=["PNG"]) as image:
                if image.width * image.height > 4096**2:
                    raise ValueError("use a single face crop")
                red, green, blue, alpha = image.convert("RGBA").split()
                mass = sum(n * i for i, n in enumerate(alpha.histogram()))
                if not mass:
                    raise ValueError("empty face")
                # Weight RGB by alpha without exposing fully transparent RGB values.
                weights = alpha.tobytes()
                avg = []
                for band in (red, green, blue):
                    total = sum(pixel * w for pixel, w in zip(band.tobytes(), weights))
                    avg.append(round(total / mass))
                part.setdefault("faces", {})[face] = "#" + bytes(avg).hex()
                part.setdefault("coverage", {})[face] = round(
                    mass / (255 * image.width * image.height), 6
                )
    with dest.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
    return data


def embed(image):
    buf = io.BytesIO()
    copy = image.copy()
    copy.info.clear()
    copy.save(buf, format="PNG")
    return "data:image/png;base64," + b64encode(buf.getvalue()).decode("ascii")


def measure(image, region):
    x, y, r, b = coord(region, 4)
    if not (0 <= x < r <= image.width and 0 <= y < b <= image.height):
        raise ValueError("region outside screenshot")
    sample = image.crop((x, y, r, b))
    sample.thumbnail((256, 256))
    pixels = sample.load()
    values = [lab(pixels[i, j]) for i in range(sample.width) for j in range(sample.height)]
    light = sorted(100 * v[0] for v in values)
    n = len(light) - 1
    return {
        "L": round(fmean(light), 2),
        "C": round(100 * fmean(math.hypot(a, b) for _, a, b in values), 2),
        "span": round(light[round(n * 0.9)] - light[round(n * 0.1)], 2),
    }


def review(manifest, dest):
    root = manifest.resolve().parent
    data = load(manifest)
    if dest.suffix.lower() != ".html" or not data["views"]:
        raise ValueError("provide views and an unused .html output")
    cards, results, names = [], [], set()
    for entry in data["views"]:
        name = entry["name"]
        if not name or name in names:
            raise ValueError("give each view a unique name")
        names.add(name)
        after = picture(local(root, entry["after"]))
        before = picture(local(root, entry["before"])) if entry.get("before") else None
        cam, prev = entry.get("camera"), entry.get("previous")
        for c in (cam, prev):
            if c is not None:
                camera(c)
        aligned = bool(
            before and before.size == after.size and cam and cam.get("conditions") and cam == prev
        )
        metrics = {}
        text = []
        for label, area in (entry.get("regions") or {"全图": [0, 0, *after.size]}).items():
            m = measure(after, area)
            line = f"{escape(label)} · L {m['L']} · C {m['C']} · 明度跨度 {m['span']}"
            if aligned:
                old = measure(before, area)
                m["delta_L"] = round(m["L"] - old["L"], 2)
                m["delta_C"] = round(m["C"] - old["C"], 2)
                line += f" · ΔL {m['delta_L']:+} · ΔC {m['delta_C']:+}"
            metrics[label] = m
            text.append(line)
        results.append({"name": name, "aligned": aligned, "regions": metrics})
        images = ""
        for source, label in ((before, "修改前"), (after, "当前")):
            if source:
                images += f'<figure><img alt="{label}" src="{embed(source)}"><figcaption>{label}</figcaption></figure>'
        note = "同机位对照" if aligned else "独立观察，未计算差值"
        cards.append(
            f"<article><h2>{escape(name)} <small>{note}</small></h2><section>{images}</section>"
            + "<br>".join(text)
            + f"<p>{escape(entry.get('note', ''))}</p></article>"
        )
    missing = sorted(set(data.get("expected", [])) - names)
    html = """<!doctype html><html lang="zh"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>建筑视角复查</title><style>
    body{background:#f3f1e9;color:#183830;font:16px/1.65 system-ui;max-width:1420px;margin:auto;padding:3%}
    section{display:flex;gap:14px}article{background:white;border-radius:16px;padding:2%;margin:24px 0}
    small,figcaption{font-size:14px;color:#666}figure{margin:0 0 14px;flex:1}img{width:100%}
    @media(max-width:720px){section{display:block}}</style>
    <h1>建筑视角复查</h1>OKLab × 100 · 区域缩略采样 · 对齐依据为所填机位、环境和图片尺寸"""
    if missing:
        html += "<p>缺少视角　" + escape("、".join(missing)) + "</p>"
    with dest.open("x", encoding="utf-8") as f:
        f.write(html + "".join(cards) + "</html>")
    return {"views": results, "missing": missing}
