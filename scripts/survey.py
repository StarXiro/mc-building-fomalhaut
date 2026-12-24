"""Geometric checks against explicit local models. A missing model is not air."""

import math
from itertools import pairwise, product

from materials import boxes
from scene import compile_scene, state


def vec(v):
    if len(v) != 3 or not all(math.isfinite(q) for q in v):
        raise ValueError("invalid 3D point")
    return tuple(v)


def dot(a, b):
    return sum(i * j for i, j in zip(a, b))


def sub(a, b):
    return tuple(i - j for i, j in zip(a, b))


def geometry(job, key):
    models = {state(name): boxes(spec, key) for name, spec in job["models"].items()}
    return {p: models.get(value) for p, value in compile_scene(job).items()}


def intersect(eye, delta, pos, box):
    near, far = 0.0, 1.0
    for i in range(3):
        offset = pos[i] - eye[i]
        lo, hi = offset + box[i] / 16, offset + box[i + 3] / 16
        d = delta[i]
        if abs(d) < 1e-12:
            if not lo < 0 < hi:
                return None
        else:
            a, b = sorted((lo / d, hi / d))
            near, far = max(near, a), min(far, b)
    return near if near + 1e-9 < far else None


def camera(cam):
    eye = vec(cam["eye"])
    y, p = math.radians(cam["yaw"]), math.radians(cam["pitch"])
    fov = cam["fov"]
    if not all(math.isfinite(q) for q in (y, p)) or not 0 < fov < 180:
        raise ValueError("invalid camera angles")
    forward = (-math.sin(y) * math.cos(p), -math.sin(p), math.cos(y) * math.cos(p))
    right = (-math.cos(y), 0, -math.sin(y))
    down = (math.sin(y) * math.sin(p), -math.cos(p), -math.cos(y) * math.sin(p))
    return eye, right, down, forward


def view(job):
    cam = job["camera"]
    eye, right, down, forward = camera(cam)
    w, h = cam["size"]
    if not (0 < w < math.inf and 0 < h < math.inf):
        raise ValueError("invalid image size")
    focal = 0.5 * h / math.tan(math.radians(cam["fov"]) / 2)
    shapes = geometry(job, "boxes")
    result = {"points": []}
    for point in job.get("points", []):
        d = sub(vec(point), eye)
        depth = dot(d, forward)
        if depth <= 1e-9:
            result["points"].append({"status": "behind"})
            continue
        u = w / 2 + focal * dot(d, right) / depth
        v = h / 2 + focal * dot(d, down) / depth
        row = {
            "pixel": [round(u, 4), round(v, 4)],
            "in_frame": 0 <= u < w and 0 <= v < h,
            "status": "clear",
        }
        nearest = 1
        for pos, model in shapes.items():
            if pos == tuple(map(math.floor, point)):  # Target points belong inside target cells.
                continue
            for box in [[0, 0, 0, 16, 16, 16]] if model is None else model:
                hit = intersect(eye, d, pos, box)
                if hit is not None and hit < nearest:
                    nearest = hit
                    row.update(first=pos, status="unknown" if model is None else "blocked")
        result["points"].append(row)
    if "pick" in job:
        request = job["pick"]
        u, v = request["pixel"]
        ray = [
            f + r * (u - w / 2) / focal + t * (v - h / 2) / focal
            for f, r, t in zip(forward, right, down)
        ]
        i = ["x", "y", "z"].index(request["axis"])
        if abs(ray[i]) < 1e-10:
            raise ValueError("ray parallel to plane")
        scale = (request["value"] - eye[i]) / ray[i]
        if scale <= 0:
            raise ValueError("plane behind camera")
        result["pick"] = [round(a + b * scale, 6) for a, b in zip(eye, ray)]
    return result


def route(job):
    shapes = geometry(job, "collision")
    steps = [vec(p) for p in job["route"]]
    if not steps:
        raise ValueError("empty route")
    width, height, stride = (job.get("width", 0.6), job.get("height", 1.8), job.get("stride", 0.2))
    if not (0 < width <= 4 and 0 < height <= 5 and 0.02 <= stride <= 0.5):
        raise ValueError("invalid body or sampling stride")

    def walk():
        yield steps[0]
        for a, b in pairwise(steps):
            n = math.ceil(math.dist(a, b) / stride)
            if n > 100000:
                raise ValueError("split long segments")
            for j in range(1, n + 1):
                yield tuple(v + (w - v) * j / n for v, w in zip(a, b))

    report = {"flagged": 0, "examples": [], "samples": 0}
    for x, y, z in walk():
        report["samples"] += 1
        radius = width / 2
        ranges = [
            range(math.floor(axis - radius), math.floor(axis + radius) + 1) for axis in (x, z)
        ]
        supported, collisions, unknown = False, [], []
        for pos in product(ranges[0], range(math.floor(y) - 2, math.ceil(y + height)), ranges[1]):
            if pos not in shapes:
                continue
            model = shapes[pos]
            if model is None:
                unknown.append(pos)
                continue
            for box in model:
                if any(
                    pos[i] + box[i] / 16 >= center + radius - 1e-8
                    or pos[i] + box[i + 3] / 16 <= center - radius + 1e-8
                    for i, center in [(0, x), (2, z)]
                ):
                    continue
                top = pos[1] + box[4] / 16
                if abs(top - y) < 1e-8:
                    supported = True
                if pos[1] + box[1] / 16 < y + height - 1e-8 and top > y + 1e-8:
                    collisions.append(pos)
                    break
        if not supported or collisions or unknown:
            report["flagged"] += 1
            if len(report["examples"]) < 10:
                report["examples"].append(
                    {
                        "at": [x, y, z],
                        "support": supported,
                        "obstacles": collisions,
                        "unknown": unknown,
                    }
                )
    return report
