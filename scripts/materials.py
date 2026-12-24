"""Multi-face matching in OKLab. Colors and 1/16-cell boxes come from the caller."""

import math
import re

from scene import state

SIDES = {
    "west": (0, 0),
    "east": (0, 16),
    "down": (1, 0),
    "up": (1, 16),
    "north": (2, 0),
    "south": (2, 16),
}


def rgb(color):
    if not re.fullmatch("#[0-9a-fA-F]{6}", color):
        raise ValueError("expected #RRGGBB")
    return bytes.fromhex(color[1:])


def lab(triple):
    """sRGB bytes -> OKLab, L in [0,1]."""
    r, g, b = (v / 3294.6 if v <= 10 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in triple)
    lms = (
        (0.4122214708, 0.5363325363, 0.0514459929),
        (0.2119034982, 0.6806995451, 0.1073969566),
        (0.0883024619, 0.2817188376, 0.6299787005),
    )
    long, m, s = (math.pow(x * r + y * g + z * b, 1 / 3) for x, y, z in lms)
    return (
        0.2104542553 * long + 0.793617785 * m - 0.0040720468 * s,
        1.9779984951 * long - 2.428592205 * m + 0.4505937099 * s,
        0.0259040371 * long + 0.7827717662 * m - 0.808675766 * s,
    )


def boxes(spec, key="boxes"):
    rows = spec.get(key)
    if rows is None and spec.get("solid") is True:
        rows = [[0, 0, 0, 16, 16, 16]]
    if rows is None:
        return None
    for box in rows:
        if len(box) != 6 or not all(math.isfinite(n) for n in box):
            raise ValueError("invalid box")
        for i in range(3):
            limit = 32 if key == "collision" and i == 1 else 16
            if not 0 <= box[i] < box[i + 3] <= limit:
                raise ValueError("invalid extent")
    return rows


def select(job):
    targets = job["target"]
    if not targets or not set(targets).issubset(SIDES):
        raise ValueError("select at least one known face")
    distance, fov, height = (job.get("distance", 16), job.get("fov", 70), job.get("height", 900))
    if not (0 < distance < math.inf and 0 < fov < 180 and 0 < height < math.inf):
        raise ValueError("invalid camera")
    per_unit = height / (32 * distance * math.tan(math.radians(fov / 2)))
    caps = job.get("max_size", [16, 16, 16])
    if len(caps) != 3:
        raise ValueError("max_size needs x, y, z")
    hits = []
    for part in job["parts"]:
        shapes = boxes(part)
        if shapes is None:
            shapes = [[0, 0, 0, 16, 16, 16]]
        if not shapes:
            continue
        span = [max(b[i + 3] for b in shapes) - min(b[i] for b in shapes) for i in range(3)]
        if any(n > cap for n, cap in zip(span, caps)):
            continue
        contact = {
            side
            for side, (i, end) in SIDES.items()
            if any(b[i + (3 if end else 0)] == end for b in shapes)
        }
        if not set(job.get("touch", [])).issubset(contact):
            continue
        errors = {}
        for face, color in targets.items():
            actual = part.get("faces", {}).get(face, part.get("color"))
            if actual is None:
                break
            tint = rgb(actual)
            coverage = part.get("coverage", {}).get(face, 1)
            if not 0 <= coverage <= 1:
                raise ValueError("coverage must be between 0 and 1")
            if coverage < 1:
                bg = rgb(job["back"][face])
                tint = [a * coverage + b * (1 - coverage) for a, b in zip(tint, bg)]
            errors[face] = 100 * math.dist(lab(rgb(color)), lab(tint))
        if len(errors) == len(targets):
            # Penalize a bad return face even when the front is a perfect match.
            score = 0.6 * sum(errors.values()) / len(errors) + 0.4 * max(errors.values())
            hits.append(
                {
                    "state": state(part["state"]),
                    "error": round(score, 3),
                    "size": span,
                    "pixels": [round(n * per_unit, 2) for n in span],
                    "by_face": {k: round(v, 3) for k, v in errors.items()},
                }
            )
    return sorted(hits, key=lambda r: (r["error"], r["state"]))


def ramp(swatches, start, end):
    """Interpolate a target. Returns a callable choosing a block from a compatible family."""
    a, b = lab(rgb(start)), lab(rgb(end))
    samples = {k: lab(rgb(v)) for k, v in swatches.items()}

    def choose(t):
        t = min(1, max(0, t))
        target = [i + (j - i) * t for i, j in zip(a, b)]
        return min(samples, key=lambda k: math.dist(samples[k], target))

    return choose
