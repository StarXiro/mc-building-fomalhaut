"""Small, sparse block plans. All coordinates refer to the minimum corner of a cell."""

import gzip
import json
import re
import struct
from pathlib import Path


def load(path):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise TypeError("expected a JSON object")
    return data


def coord(values, length=3):
    if len(values) != length or any(type(i) is not int for i in values):
        raise ValueError(f"expected {length} integer coordinates")
    return tuple(values)


def state(value):
    """Only vanilla identifiers and properties. Never interpolate arbitrary command text."""
    match = re.fullmatch(r"(?:minecraft:)?([a-z0-9_]+)(?:\[([a-z0-9_=,]+)\])?", value)
    if not match or match[1] in ("air", "cave_air", "void_air"):
        raise ValueError("expected non-air block ID and optional [key=value,...]")
    props = {}
    if match[2]:
        for part in match[2].split(","):
            key, val = part.split("=")
            if key in props or not key or not val:
                raise ValueError("invalid or duplicate state property")
            props[key] = val
    suffix = "[" + ",".join(f"{k}={props[k]}" for k in sorted(props)) + "]" if props else ""
    return "minecraft:" + match[1] + suffix


def compile_scene(job):
    allowed = {
        "blocks",
        "edits",
        "protected",
        "openings",
        "colors",
        "models",
        "points",
        "camera",
        "pick",
        "route",
        "width",
        "height",
        "stride",
    }
    unknown = job.keys() - allowed
    if unknown:
        raise ValueError(f"unknown scene fields: {sorted(unknown)}")
    cells = {}
    for x, y, z, value in job["blocks"]:
        p = coord((x, y, z))
        if p in cells:
            raise ValueError(f"duplicate block {p}")
        cells[p] = state(value)

    guards = {key: {coord(p) for p in job.get(key, [])} for key in ("protected", "openings")}
    changed = set()
    for x, y, z, old, new in job.get("edits", []):
        p = coord((x, y, z))
        if p in changed:
            raise ValueError(f"overlapping edits {p}")
        if p in guards["protected"]:
            raise ValueError(f"protected cell {p}")
        if cells.get(p) != (state(old) if old is not None else None):
            raise ValueError(f"old state differs at {p}")
        if new is None:
            cells.pop(p, None)
        else:
            cells[p] = state(new)
        changed.add(p)
    blocked = guards["openings"].intersection(cells)
    if blocked:
        raise ValueError(f"openings obstructed at {min(blocked)}")
    return cells


def bounds(cells):
    if not cells:
        raise ValueError("empty build")
    axes = list(zip(*cells))
    origin = [min(a) for a in axes]
    size = [max(a) - min(a) + 1 for a in axes]
    return origin, size


def structure(cells, version):
    """Encode a sparse Java structure. Payloads use only ASCII strings, int, list and compound."""
    base, size = bounds(cells)
    if max(size) > 48 or not 0 < version < 2**31:
        raise ValueError("use a positive DataVersion and at most 48 cells per axis")

    def integer(n):
        return struct.pack(">i", n)

    def string(s):
        return struct.pack(">H", len(s)) + s.encode("ascii")

    def field(kind, name, payload):
        return bytes([kind]) + string(name) + payload

    def sequence(kind, items):
        return bytes([kind]) + integer(len(items)) + b"".join(items)

    def vector(key, xyz):
        return field(9, key, sequence(3, [integer(n) for n in xyz]))

    def entry(block):
        name, _, suffix = block.partition("[")
        item = field(8, "Name", string(name))
        if suffix:
            attrs = [pair.split("=") for pair in suffix[:-1].split(",")]
            data = b"".join(field(8, k, string(v)) for k, v in attrs)
            item += field(10, "Properties", data + b"\0")
        return item + b"\0"

    table = sorted(set(cells.values()))
    indices = {block: i for i, block in enumerate(table)}
    rows = []
    for p, value in sorted(cells.items()):
        position = vector("pos", [a - b for a, b in zip(p, base)])
        rows.append(position + field(3, "state", integer(indices[value])) + b"\0")
    data = b"".join(
        [
            field(3, "DataVersion", integer(version)),
            vector("size", size),
            field(9, "palette", sequence(10, [entry(s) for s in table])),
            field(9, "blocks", sequence(10, rows)),
            field(9, "entities", sequence(10, [])),
            b"\0",
        ]
    )
    return gzip.compress(field(10, "", data), mtime=0)


def validate_states(cells, report):
    """Check explicitly supplied properties together, without guessing omitted values."""
    for value in sorted(set(cells.values())):
        name, _, tail = value.partition("[")
        given = dict(pair.split("=") for pair in tail[:-1].split(",")) if tail else {}
        choices = report.get(name, {}).get("states", [])
        if not any(given.items() <= row.get("properties", {}).items() for row in choices):
            raise ValueError(f"state not found in registry: {value}")
    return len(set(cells.values()))


def export(job, folder, version, registry=None):
    from drawing import isometric

    cells = compile_scene(job)
    origin, size = bounds(cells)
    checked = validate_states(cells, load(registry)) if registry else None
    binary = structure(cells, version) if version is not None else None
    drawing = isometric(cells, job.get("colors", {}))
    commands = [
        f"setblock ~{x} ~{y} ~{z} {v} keep\n"
        for (x, y, z), v in sorted(
            cells.items(), key=lambda pair: (pair[0][1], pair[0][0], pair[0][2])
        )
    ]
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "preview.svg").write_text(drawing, encoding="utf-8", newline="\n")
    (folder / "build.mcfunction").write_text("".join(commands), encoding="ascii", newline="\n")
    if binary:
        (folder / "build.nbt").write_bytes(binary)
    (folder / "scene.json").write_text(
        json.dumps(job, ensure_ascii=False, allow_nan=False), encoding="utf-8"
    )
    return {
        "origin": origin,
        "size": size,
        "count": len(cells),
        "data_version": version,
        "checked_states": checked,
    }
