"""A small covered bridge with three spans, a dry mosaic stream and two pines."""

import math
from random import Random

from materials import ramp

# Illustrative swatches, not game textures.
COLORS = {
    "deepslate_tiles": "#354455",
    "polished_deepslate": "#4b5964",
    "tuff": "#666e6b",
    "stone_bricks": "#99978a",
    "andesite": "#7b8281",
    "smooth_sandstone": "#ead4a0",
    "dark_oak_planks": "#59352b",
    "stripped_spruce_log": "#754433",
    "spruce_planks": "#a26540",
    "spruce_log": "#4c3930",
    "mangrove_planks": "#a3402f",
    "red_terracotta": "#a94c36",
    "yellow_terracotta": "#dea24c",
    "ochre_froglight": "#ffe395",
    "warped_planks": "#25696c",
    "dark_prismarine": "#235256",
    "prismarine": "#42948d",
    "light_blue_terracotta": "#598790",
    "cyan_terracotta": "#42616b",
    "blue_terracotta": "#394c65",
    "moss_block": "#79945b",
    "grass_block": "#93aa61",
    "green_terracotta": "#697541",
    "spruce_leaves": "#28594a",
    "oak_leaves": "#497652",
    "azalea_leaves": "#648d52",
}


def bridge():
    cells = {}
    rng = Random(37)

    def place(x, y, z, value):
        if (x, y, z) in cells:
            raise ValueError(f"joint occupied at {x, y, z}")
        cells[x, y, z] = value

    stone = ramp(
        {s: COLORS[s] for s in ("polished_deepslate", "tuff", "andesite", "stone_bricks")},
        "#4b5964",
        "#99978a",
    )

    # A continuous world-space stain darkens several piers along the same high-water mark.
    def pier_color(x, y, z):
        tide = 0.38 * math.sin(0.37 * x + 0.6 * z) + 0.16 * math.sin(1.4 * x - 0.3 * z)
        return stone(0.29 * y - 0.06 + tide)

    def bank(x, z):
        if abs(x) >= 10:
            return 4 if abs(z) <= 2 else 4 + int(abs(z) >= 5 and abs(x) >= 12)
        return (
            max(0, abs(x) - 6 + round(0.55 * math.sin(z * 0.73 + x * 0.23))) if abs(x) >= 6 else 0
        )

    for x in range(-14, 15):
        for z in range(-8, 9):
            top = bank(x, z)
            for y in range(top):
                place(x, y, z, pier_color(x, y, z))
            if top == 0:
                lane = math.sin(0.7 * x + 0.48 * math.sin(z * 0.68)) + 0.3 * math.sin(z * 0.69)
                value = (
                    "light_blue_terracotta"
                    if lane > 0.52
                    else "cyan_terracotta"
                    if lane > -0.5
                    else "blue_terracotta"
                )
            elif abs(x) >= 10 and abs(z) <= 2:
                value = "smooth_sandstone" if abs(z) <= 1 else "stone_bricks"
            else:
                value = rng.choice(["moss_block", "grass_block", "green_terracotta"])
            place(x, top, z, value)

    # Only bridge into dry air above the river bed. Shoulder depth varies with distance to piers.
    posts = (-9, -3, 3, 9)
    for x in range(-9, 10):
        d = min(abs(x - i) for i in posts)
        for z in range(-2, 3):
            for y in range(max(bank(x, z) + 1, [1, 2, 3, 4][d]), 4):
                place(x, y, z, pier_color(x, y, z))
            cells[x, 4, z] = "spruce_planks" if abs(z) < 2 else "dark_oak_planks"
        for z in (-2, 2):
            if d == 0:
                for y, part in enumerate(
                    (
                        "stone_bricks",
                        "stripped_spruce_log",
                        "stripped_spruce_log",
                        "mangrove_planks",
                    ),
                    5,
                ):
                    place(x, y, z, part)
            else:
                place(x, 5, z, "mangrove_planks")
                if d == 1:
                    place(x, 8, z, "red_terracotta")
            place(x, 9, z, "dark_oak_planks")

    for x in posts:
        for z in range(-1, 2):
            place(x, 9, z, "spruce_planks")
        place(x, 8, 0, "ochre_froglight")

    for x in range(-10, 11):
        for z in range(-3, 4):
            y = 13 - abs(z)
            edge = abs(x) == 10
            roof = "prismarine" if edge else "dark_prismarine" if abs(z) == 3 else "warped_planks"
            place(x, y, z, roof)
            if z == 0:
                place(x, 14, z, "yellow_terracotta" if edge else "dark_prismarine")
            if abs(x) == 9 and abs(z) <= 2:
                for level in range(10, y):
                    place(x, level, z, "red_terracotta" if z else "yellow_terracotta")
            if edge and abs(z) == 3:
                place(x, 9, z, "ochre_froglight")

    def pine(x, z, height):
        ground = bank(x, z)
        for dy in range(1, height):
            place(x, ground + dy, z, "spruce_log")
        for dy in range(3, height + 1):
            radius = min(2, (height - dy + 1) // 2)
            if dy % 3 == 1:
                radius = max(0, radius - 1)
            for u in range(-radius, radius + 1):
                for v in range(-radius, radius + 1):
                    pos = (x + u, ground + dy, z + v)
                    if pos in cells or math.hypot(u, v) > radius + 0.28 * rng.random():
                        continue
                    leaf = (
                        "spruce_leaves"
                        if dy < height - 3
                        else "oak_leaves"
                        if dy < height - 1
                        else "azalea_leaves"
                    )
                    place(*pos, leaf + "[persistent=true]")

    pine(-12, -6, 9)
    pine(12, -5, 7)
    pine(-12, 6, 6)
    return {
        "blocks": [[*p, v] for p, v in sorted(cells.items())],
        "colors": COLORS,
        "openings": [[x, y, z] for x in range(-14, 15) for z in (-1, 0, 1) for y in (5, 6, 7)],
    }
