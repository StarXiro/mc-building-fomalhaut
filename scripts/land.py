"""Height-grid studies. Coordinates are (x,z), grids are rows of z, then x."""

import math
from statistics import median

from scene import coord


def terrain(job):
    grid = job["heights"]
    h, w = len(grid), len(grid[0])
    if not w or any(len(row) != w for row in grid):
        raise ValueError("expected non-empty rectangular grid")
    if not all(math.isfinite(v) for row in grid for v in row):
        raise ValueError("non-finite height")
    surface = {(x, z): grid[z][x] for z in range(h) for x in range(w)}
    fixed = {coord(p, 2) for p in job.get("preserve", [])}
    if fixed - surface.keys():
        raise ValueError("protected coordinate out of bounds")
    water = job.get("water", min(surface.values()) - 1)
    locked = fixed.union(p for p in surface if surface[p] <= water)
    iters = job.get("iterations", 0)
    if type(iters) is not int or not 0 <= iters <= 100:
        raise ValueError("expected 0..100 iterations")

    def neighbors(p):
        x, z = p
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                q = (x + i, z + j)
                if q in surface and q != p:
                    yield q, math.hypot(i, j)

    # Move material only across unlocked edges. Limit flux to keep steep faces stable.
    for _ in range(iters):
        change = dict.fromkeys(surface, 0.0)
        for p, elevation in surface.items():
            if p in locked:
                continue
            for q, length in neighbors(p):
                if q in locked:
                    continue
                flux = max(0, elevation - surface[q] - length) / 16
                change[p] -= flux
                change[q] += flux
        for p in surface:
            surface[p] += change[p]

    flow = dict.fromkeys(surface, 1)
    slope = {}
    for p in sorted(surface, key=surface.get, reverse=True):
        downhill = [((surface[p] - surface[q]) / length, q) for q, length in neighbors(p)]
        drop, target = max(downhill, default=(0, p))
        slope[p] = max(0, drop)
        if drop > 0:
            flow[target] += flow[p]

    a, b = coord(job.get("footprint", [3, 3]), 2)
    if min(a, b) <= 0:
        raise ValueError("nonpositive footprint")
    options = []
    for x in range(w - a + 1):
        for z in range(h - b + 1):
            area = [(i, j) for i in range(x, x + a) for j in range(z, z + b)]
            if locked.intersection(area):
                continue
            levels = [surface[p] for p in area]
            pad = math.floor(median(levels) + 0.5)
            earth = sum(abs(v - pad) for v in levels)
            if max(abs(v - pad) for v in levels) > job.get("max_cut", 3) or pad <= water:
                continue
            drain = max(flow[p] for p in area)
            options.append((earth + math.log2(drain), x, z, pad, earth, drain))
    chosen = []
    for _, x, z, pad, earth, drain in sorted(options):
        if any(abs(x - i) < a and abs(z - j) < b for i, j in (s["corner"] for s in chosen)):
            continue
        chosen.append({"corner": [x, z], "y": pad, "earth": round(earth, 3), "max_flow": drain})
        if len(chosen) == 3:
            break

    def rows(field):
        return [[round(field[x, z], 8) for x in range(w)] for z in range(h)]

    return {"heights": rows(surface), "flow": rows(flow), "slope": rows(slope), "sites": chosen}
