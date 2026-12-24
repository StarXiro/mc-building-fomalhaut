"""Offline Minecraft workshop. All files are local. No world or server access."""

import argparse
import json
import sys
from pathlib import Path

import land
import materials
import reports
import scene
import survey

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    analysis = {
        "terrain": land.terrain,
        "view": survey.view,
        "route": survey.route,
        "select": materials.select,
    }
    for name in ("demo", "build"):
        p = sub.add_parser(
            name, help="generate a bridge" if name == "demo" else "export a sparse scene"
        )
        if name == "build":
            p.add_argument("job", type=Path)
        p.add_argument("output", type=Path)
        p.add_argument(
            "--registry", type=Path, help="validate names and properties against blocks.json"
        )
        p.add_argument(
            "--data-version", type=int, help="also write a Java structure with this DataVersion"
        )
    for name, help_text in [
        ("catalog", "measure local face crops"),
        ("terrain", "estimate runoff and rank sites"),
        ("select", "rank shape and color candidates"),
        ("view", "project points and locate blockers"),
        ("route", "sample a specified walking route"),
        ("review", "compare screenshots in a local HTML page"),
        ("record", "fingerprint a project"),
        ("status", "list steps affected by changed files"),
    ]:
        p = sub.add_parser(name, help=help_text)
        p.add_argument("job", type=Path)
        if name in ("review", "record", "catalog"):
            p.add_argument("output", type=Path)
    p = sub.add_parser("compare", help="preview a proposed edit from matching viewpoints")
    p.add_argument("scene", type=Path)
    p.add_argument("study", type=Path)
    p.add_argument("output", type=Path)
    p = sub.add_parser("find", help="search building notes")
    p.add_argument("phrase")
    p.add_argument("--book", type=Path, default=ROOT / "examples/lessons.json")
    args = parser.parse_args()
    name = args.command
    if name in ("demo", "build"):
        if name == "demo":
            from bridge import bridge

            job = bridge()
        else:
            job = scene.load(args.job)
        return scene.export(job, args.output, args.data_version, args.registry)
    if name == "compare":
        from compare import compare

        return compare(scene.load(args.scene), scene.load(args.study), args.output)
    if name == "catalog":
        return reports.catalog(args.job, args.output)
    if name in analysis:
        return analysis[name](scene.load(args.job))
    if name == "find":
        return reports.search(args.phrase, args.book)
    if name == "status":
        return reports.status(args.job)
    if name == "record":
        return reports.record(args.job, args.output)
    return reports.review(args.job, args.output)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        print(json.dumps(main(), ensure_ascii=False, indent=2, allow_nan=False))
    except ModuleNotFoundError as exc:
        if exc.name == "PIL":
            sys.exit(
                "mcbuild: install Pillow with python -m pip install -r requirements-images.txt"
            )
        sys.exit(f"mcbuild: {exc}")
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        AttributeError,
        ImportError,
        ArithmeticError,
    ) as exc:
        sys.exit(f"mcbuild: {exc}")
