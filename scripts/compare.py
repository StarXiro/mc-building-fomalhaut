"""Compare two occupancy plans with identical first-person rays. No client required."""

from html import escape
from math import floor, hypot, inf, radians, tan

from materials import rgb
from reports import embed
from scene import compile_scene, coord, state
from survey import camera


def trace(eye, direction, cells, limit):
    """Traverse cells in ray order. The eye cell has already been checked for clearance."""
    # Camera rays are not unit vectors. Limit Euclidean length even at the frame edges.
    limit = min(limit, 64 / hypot(*direction))
    position = list(map(floor, eye))
    step, spacing, crossing = [], [], []
    for axis, d in enumerate(direction):
        sign = 1 if d > 0 else -1
        boundary = position[axis] + (sign > 0)
        step.append(sign)
        spacing.append(abs(1 / d) if abs(d) > 1e-12 else inf)
        crossing.append((boundary - eye[axis]) / d if abs(d) > 1e-12 else inf)
    while True:
        depth = min(crossing)
        if depth > limit:
            return
        # Crossing an edge or corner must not include blocks only grazed by the ray.
        face = crossing.index(depth)
        for i in range(3):
            if crossing[i] <= depth + 1e-10:
                position[i] += step[i]
                crossing[i] += spacing[i]
        point = tuple(position)
        if point in cells:
            yield point, face, depth


def render(plans, view, colors):
    from PIL import Image

    eye, right, down, forward = camera(view)
    w, h = coord(view.get("size", [320, 180]), 2)
    if not (1 <= w <= 640 and 1 <= h <= 480):
        raise ValueError("use 1..640 by 1..480 pixels")
    if any(tuple(map(floor, eye)) in plan for plan in plans):
        raise ValueError("eye inside occupied cell")
    focal = h / (2 * tan(radians(view["fov"]) / 2))
    union = plans[0].keys() | plans[1].keys()
    # Only trace as far as the scene extends in the viewing direction.
    limit = min(
        64,
        max(
            (sum((p[i] + (a > 0) - eye[i]) * a for i, a in enumerate(forward)) for p in union),
            default=0,
        )
        + 0.01,
    )
    frames = [Image.new("RGB", (w, h)) for _ in plans]
    pixels = [im.load() for im in frames]
    changes = 0
    sky = (203, 225, 232)
    for y in range(h):
        v = (y + 0.5 - h / 2) / focal
        base = [a + v * b for a, b in zip(forward, down)]
        for x in range(w):
            u = (x + 0.5 - w / 2) / focal
            ray = [a + u * b for a, b in zip(base, right)]
            hits = [None, None]
            for point, face, depth in trace(eye, ray, union, limit):
                for index, plan in enumerate(plans):
                    if hits[index] is None and point in plan:
                        hits[index] = (point, plan[point], face, depth)
                if all(hits):
                    break
            if hits[0] != hits[1]:
                changes += 1
            for index, hit in enumerate(hits):
                if hit is None:
                    pixels[index][x, y] = sky
                    continue
                _, block, face, distance = hit
                tint = colors.get(block, colors.get(block.split("[")[0], (153, 160, 168)))
                shade = (0.84, 0.64 if ray[1] > 0 else 1.08, 0.94)[face]
                haze = min(0.38, distance / 130)
                pixels[index][x, y] = tuple(
                    min(255, round(c * shade * (1 - haze) + s * haze)) for c, s in zip(tint, sky)
                )
    return frames, {"name": view["name"], "changed_pixels": changes, "pixels": w * h}


def compare(scene, study, output):
    if output.suffix.lower() != ".html" or output.exists():
        raise ValueError("choose a new .html report")
    if study.keys() - {"edits", "views", "colors"}:
        raise ValueError("unknown comparison fields")
    views = study["views"]
    names = [v["name"] for v in views]
    if not 1 <= len(names) <= 12 or len(set(names)) != len(names) or not all(names):
        raise ValueError("provide 1..12 distinct named views")
    before = compile_scene(scene)
    after = compile_scene(
        {**scene, "blocks": [[*p, s] for p, s in before.items()], "edits": study["edits"]}
    )
    changed = sum(before.get(p) != after.get(p) for p in before.keys() | after.keys())
    if not changed:
        raise ValueError("no effective change")
    colors = {
        state(k): rgb(v) for k, v in {**scene.get("colors", {}), **study.get("colors", {})}.items()
    }
    stats = {"changed_cells": changed, "views": []}
    sections = []
    for view in views:
        frames, data = render((before, after), view, colors)
        stats["views"].append(data)
        ratio = data["changed_pixels"] / data["pixels"]
        pair = "".join(
            f'<figure><img src="{embed(im)}" alt="{title}"><figcaption>{title}</figcaption></figure>'
            for im, title in zip(frames, ("原方案", "试改"))
        )
        sections.append(
            f"<article><h2>{escape(view['name'])} <small>首个可见方块变化 {ratio:.2%}</small></h2>"
            f"<section>{pair}</section><p>{escape(view.get('note', ''))}</p></article>"
        )
    head = """<!doctype html><html lang="zh"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>北落师门 · 细节试改</title><style>
    body{background:#f2f0e7;color:#1b4543;font:16px/1.6 system-ui;max-width:1360px;padding:3%;margin:auto}
    header{color:#80531d;font:600 15px monospace;letter-spacing:3px}h1{margin:.4em 0}
    article{background:white;border-radius:16px;padding:1.5% 2%;margin:24px 0}
    small,figcaption{font:500 14px system-ui;color:#58625e}small{margin-left:10px}
    section{display:flex;gap:14px}figure{flex:1;margin:0;min-width:0}img{width:100%;image-rendering:pixelated}
    @media(max-width:720px){section{display:block}figure{margin-bottom:14px}}</style>
    <header>✦ FOMALHAUT</header><h1>同机位细节试改</h1>"""
    with output.open("x", encoding="utf-8") as f:
        f.write(
            head
            + f"试改 {changed} 格。按完整方块投影，每条视线最远 64 格。未模拟透明、薄件和游戏光照。"
            + "".join(sections)
            + "</html>"
        )
    return stats
