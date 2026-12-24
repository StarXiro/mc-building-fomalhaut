"""A compact axonometric occupancy diagram using flat, user-supplied swatches."""

from materials import rgb
from scene import bounds, state


def isometric(cells, colors):
    palette = {state(k): v for k, v in colors.items()}
    _, size = bounds(cells)
    defs, marks, symbols = [], [], {}
    left, right, top, bottom = float("inf"), -float("inf"), float("inf"), -float("inf")
    for x, y, z in sorted(cells, key=lambda pos: (sum(pos), pos)):
        sides = ((x + 1, y, z) not in cells, (x, y, z + 1) not in cells, (x, y + 1, z) not in cells)
        if not any(sides):
            continue
        block = cells[x, y, z]
        tint = rgb(palette.get(block, palette.get(block.split("[")[0], "#9ba8ab")))
        key = tint, sides
        if key not in symbols:
            symbols[key] = f"s{len(symbols)}"
            paths = [
                ("M8 -7l-5 5v10l5 -5Z", 0.70),
                ("M-5 -5l8 3v10l-8 -3Z", 0.87),
                ("M0 -10l8 3 -5 5 -8 -3Z", 1.08),
            ]
            defs.append(f'<g id="{symbols[key]}">')
            for visible, (path, shade) in zip(sides, paths):
                if visible:
                    fill = bytes(min(255, round(v * shade)) for v in tint).hex()
                    defs.append(
                        f'<path d="{path}" fill="#{fill}" stroke="#{fill}" stroke-width=".16"/>'
                    )
            defs.append("</g>")
        u, v = 8 * x - 5 * z, 3 * x + 5 * z - 10 * y
        left, right, top, bottom = (
            min(left, u - 5),
            max(right, u + 8),
            min(top, v - 10),
            max(bottom, v + 8),
        )
        marks.append(f'<use xlink:href="#{symbols[key]}" x="{u}" y="{v}"/>')
    width, height = right - left, bottom - top
    scale = min(1000 / width, 598 / height)
    tx, ty = 600 - (left + right) * scale / 2, 347 - (top + bottom) * scale / 2
    dims = " × ".join(map(str, size))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 1200 728" width="1200" height="728">
<title>Fomalhaut · {dims} · {len(cells)} cells</title>
<defs>{"".join(defs)}</defs>
<rect width="1200" height="728" rx="18" fill="#f2f0e7"/>
<g transform="translate({tx:.3f} {ty:.3f}) scale({scale:.5f})">{"".join(marks)}</g>
<path d="M38 664H1162" stroke="#c8c8bc"/>
<g fill="#1b4543" font-family="monospace" font-size="16">
<path fill="#c78728" d="M55 676L59 689L72 693L59 697L55 710L51 697L38 693L51 689Z"/>
<text x="86" y="700" letter-spacing="3" font-weight="bold">FOMALHAUT</text>
<text x="232" y="700" fill="#657570">/ MINECRAFT BUILDING</text>
<text x="1160" y="702" text-anchor="end">{dims}   /   {len(cells)} BLOCKS   /   OCCUPANCY</text>
</g></svg>
"""
