"""Exercise public commands, including malformed input and fresh-output guarantees."""

import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts/mcbuild.py"


class Workshop(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)
        self.assertTrue(CLI.is_file(), "No portable workshop entry point")

    def call(self, *args, ok=True):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(CLI), *map(str, args)],
            cwd=self.work,
            check=False,
            capture_output=True,
            encoding="utf8",
        )
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Traceback", result.stderr)
        return result.stderr

    def put(self, data, name="job.json"):
        path = self.work / name
        path.write_text(json.dumps(data), encoding="utf8")
        return path

    def test_demo_can_be_replayed(self):
        a = self.call("demo", "a")
        b = self.call("build", "a/scene.json", "b")
        self.assertEqual(a, b)
        for name in ("preview.svg", "build.mcfunction"):
            self.assertEqual(
                (self.work / "a" / name).read_bytes(), (self.work / "b" / name).read_bytes()
            )
        self.assertGreater(a["count"], 500)
        self.assertEqual(
            len((self.work / "a/build.mcfunction").read_text().splitlines()), a["count"]
        )
        ET.parse(self.work / "a/preview.svg")
        original = self.work / "a/scene.json"
        original.write_text("preserve")
        self.call("demo", "a", ok=False)
        self.assertEqual(original.read_text(), "preserve")
        self.assertFalse((self.work / "a/build.nbt").exists())

    def test_patch_requires_its_actual_old_state(self):
        job = {"blocks": [[0, 0, 0, "stone"]], "edits": [[0, 0, 0, "dirt", "sandstone"]]}
        self.assertIn("old", self.call("build", self.put(job), "bad", ok=False))
        self.assertFalse((self.work / "bad").exists())
        job["edits"][0][3] = "minecraft:stone"
        self.call("build", self.put(job), "valid")
        self.assertEqual(
            (self.work / "valid/build.mcfunction").read_text().strip(),
            "setblock ~0 ~0 ~0 minecraft:sandstone keep",
        )

    def test_locks_and_clearance(self):
        for rule in ["protected", "openings"]:
            job = {
                "blocks": [[1, 2, 3, "stone"]],
                rule: [[0, 0, 0]],
                "edits": [[0, 0, 0, None, "glass"]],
            }
            self.assertIn(rule, self.call("build", self.put(job), "bad", ok=False))
        self.call(
            "build",
            self.put({"blocks": [[1, 2, 3, "stone"]], "openings": [[1, 2, 3]]}),
            "bad",
            ok=False,
        )

    def test_rejects_duplicate_coordinates_and_unsafe_states(self):
        for blocks in [
            [[1, 2, 3, "dirt"], [1, 2, 3, "stone"]],
            [[1, True, 0, "stone"]],
            [[0, 1, 2, "stone\nsay no"]],
            [[0, 1, 2, "oak_log[axis=y,axis=z]"]],
            [[0, 0, 0, "air"]],
        ]:
            self.call("build", self.put({"blocks": blocks}), "bad", ok=False)
        self.assertFalse((self.work / "bad").exists())

    def test_structure_roundtrip(self):
        try:
            import nbtlib
        except ImportError:
            self.skipTest("optional nbtlib")
        job = {"blocks": [[-2, 4, 3, "oak_log[axis=x]"], [0, 6, 3, "stone"]]}
        result = self.call("build", self.put(job), "nbt", "--data-version", 4903)
        root = nbtlib.load(self.work / "nbt/build.nbt")
        self.assertEqual(root["DataVersion"], 4903)
        self.assertEqual(result["origin"], [-2, 4, 3])
        self.assertEqual(list(root["size"]), [3, 3, 1])
        positions = {tuple(b["pos"]): root["palette"][b["state"]] for b in root["blocks"]}
        self.assertEqual(positions[0, 0, 0]["Properties"]["axis"], "x")
        self.assertEqual(positions[2, 2, 0]["Name"], "minecraft:stone")
        self.assertEqual(len(positions), 2)
        self.call(
            "build",
            self.put({"blocks": [[0, 0, 0, "stone"], [48, 0, 0, "stone"]]}),
            "bad",
            "--data-version",
            4903,
            ok=False,
        )

    def test_select_uses_real_face_and_size(self):
        data = {
            "parts": [
                {"state": "oak_log[axis=y]", "color": "#663300", "faces": {"up": "#ffffff"}},
                {"state": "stone", "color": "#868686"},
                {"state": "iron_bars", "color": "#aaaaaa", "boxes": [[7, 0, 7, 9, 16, 9]]},
            ],
            "target": {"up": "#ffffff", "south": "#663300"},
        }
        self.assertEqual(
            self.call("select", self.put(data))[0]["state"], "minecraft:oak_log[axis=y]"
        )
        data.update(max_size=[3, 16, 3], touch=["up", "down"], distance=20)
        hits = self.call("select", self.put(data))
        self.assertEqual([r["state"] for r in hits], ["minecraft:iron_bars"])
        self.assertGreater(hits[0]["pixels"][0], 0)
        data["touch"] = ["north"]
        self.assertEqual(self.call("select", self.put(data)), [])

    def test_terrain_water_protection_and_runoff(self):
        data = {
            "heights": [[4, 3, 2], [3, 2, 1], [2, 1, 0]],
            "water": 0,
            "preserve": [[0, 0]],
            "footprint": [1, 1],
            "iterations": 0,
        }
        report = self.call("terrain", self.put(data))
        self.assertEqual(report["flow"][2][2], 9)
        self.assertNotIn(report["sites"][0]["corner"], [[0, 0], [2, 2]])
        data.update(iterations=3)
        after = self.call("terrain", self.put(data))["heights"]
        self.assertEqual(after[0][0], 4)
        self.assertAlmostEqual(sum(map(sum, after)), 18, places=4)
        data.update(footprint=[3, 3])
        self.assertEqual(self.call("terrain", self.put(data))["sites"], [])

    def test_camera_and_first_blocker(self):
        camera = {"eye": [0.5, 1.5, 0.5], "yaw": 0, "pitch": 0, "fov": 90, "size": [800, 600]}
        job = {
            "camera": camera,
            "points": [[0.5, 1.5, 5.5], [0.5, 1.5, -1]],
            "blocks": [[0, 1, 4, "stone"], [0, 1, 2, "stone"]],
            "models": {"stone": {"solid": True}},
            "pick": {"pixel": [400, 300], "axis": "z", "value": 5.5},
        }
        data = self.call("view", self.put(job))
        self.assertEqual(data["points"][0]["pixel"], [400, 300])
        self.assertEqual(data["points"][0]["first"], [0, 1, 2])
        self.assertEqual(data["points"][1]["status"], "behind")
        self.assertEqual(data["pick"], [0.5, 1.5, 5.5])
        job["models"] = {}
        self.assertEqual(self.call("view", self.put(job))["points"][0]["status"], "unknown")

    def test_route_samples_between_waypoints(self):
        job = {
            "route": [[0.5, 1, 0.5], [2.5, 1, 0.5]],
            "blocks": [[x, 0, 0, "stone"] for x in range(3)],
            "models": {"stone": {"solid": True}},
        }
        self.assertEqual(self.call("route", self.put(job))["flagged"], 0)
        job["blocks"].append([1, 2, 0, "stone"])
        self.assertGreater(self.call("route", self.put(job))["flagged"], 0)

    def test_records_and_propagates_changed_inputs(self):
        job = {
            "steps": {
                "site": {"files": ["site.txt"]},
                "frame": {"needs": ["site"], "files": ["frame.txt"]},
                "other": {"files": ["other.txt"]},
            }
        }
        for name in ("site", "frame", "other"):
            (self.work / (name + ".txt")).write_text("1")
        self.call("record", self.put(job), "record.json")
        self.assertEqual(self.call("status", "record.json")["stale"], [])
        (self.work / "site.txt").write_text("2")
        self.assertEqual(set(self.call("status", "record.json")["stale"]), {"site", "frame"})
        job["steps"]["site"]["needs"] = ["frame"]
        self.call("record", self.put(job), "cycle.json", ok=False)
        self.call(
            "record", self.put({"steps": {"bad": {"files": ["../outside"]}}}), "bad.json", ok=False
        )

    def test_reviews_only_matched_images(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("optional Pillow")
        for name, color in [("a", "black"), ("b", "white")]:
            Image.new("RGB", (10, 10), color).save(self.work / (name + ".png"))
        cam = {"eye": [1, 2, 3], "yaw": 20, "pitch": 0, "fov": 70, "conditions": "day"}
        view = {
            "name": "<door>",
            "before": "a.png",
            "after": "b.png",
            "camera": cam,
            "previous": cam,
            "regions": {"trim": [1, 1, 4, 4]},
        }
        job = {"expected": ["<door>", "side"], "views": [view]}
        report = self.call("review", self.put(job), "first.html")
        self.assertEqual(report["missing"], ["side"])
        self.assertEqual(report["views"][0]["regions"]["trim"]["delta_L"], 100)
        html = (self.work / "first.html").read_text(encoding="utf8")
        self.assertIn("&lt;door&gt;", html)
        self.assertNotIn("<door>", html)
        view["previous"] = dict(cam, fov=65)
        region = self.call("review", self.put(job), "second.html")["views"][0]["regions"]["trim"]
        self.assertNotIn("delta_L", region)
        view["previous"] = dict(cam, conditions="night")
        self.assertFalse(self.call("review", self.put(job), "third.html")["views"][0]["aligned"])

    def test_demo_walk_connectivity_and_nbt(self):
        summary = self.call("demo", "a", "--data-version", 4903)
        data = json.loads((self.work / "a/scene.json").read_text(encoding="utf8"))
        blocks = {(x, y, z): s for x, y, z, s in data["blocks"]}
        remaining = set(blocks)
        stack = [remaining.pop()]
        while stack:
            x, y, z = stack.pop()
            for p in (
                (x + 1, y, z),
                (x - 1, y, z),
                (x, y + 1, z),
                (x, y - 1, z),
                (x, y, z + 1),
                (x, y, z - 1),
            ):
                if p in remaining:
                    remaining.remove(p)
                    stack.append(p)
        self.assertFalse(remaining, "disconnected voxels")
        data["models"] = {s: {"solid": True} for s in blocks.values()}
        for z in (-0.5, 0.5, 1.5):
            data["route"] = [[-13.5, 5, z], [14.5, 5, z], [-13.5, 5, z]]
            self.assertEqual(self.call("route", self.put(data))["flagged"], 0)
        try:
            import nbtlib
        except ImportError:
            return
        nbt = nbtlib.load(self.work / "a/build.nbt")
        self.assertEqual(len(nbt["blocks"]), len(blocks))
        for row in nbt["blocks"]:
            p = tuple(int(i) + j for i, j in zip(row["pos"], summary["origin"]))
            item = nbt["palette"][row["state"]]
            k = str(item["Name"]).removeprefix("minecraft:")
            props = item.get("Properties")
            if props:
                k += "[" + ",".join(f"{a}={b}" for a, b in sorted(props.items())) + "]"
            self.assertEqual(blocks.pop(p), k)
        self.assertFalse(blocks)

    def test_scene_rejects_misspelled_guards(self):
        job = {"blocks": [[1, 0, 0, "stone"]], "opennings": [[1, 0, 0]]}
        self.call("build", self.put(job), "unsafe", ok=False)

    def test_erosion_softens_edges_without_draining_protected_cells(self):
        job = {"heights": [[9, 1, 4], [9, 1, 4]], "iterations": 3, "preserve": [[0, 0]], "water": 0}
        heights = self.call("terrain", self.put(job))["heights"]
        self.assertEqual(heights[0][0], 9)
        self.assertLess(heights[1][0], 9)
        self.assertAlmostEqual(sum(map(sum, heights)), 28, places=5)

    def test_unmodeled_collision_is_not_clear(self):
        job = {
            "route": [[0.5, 1, 0.5]],
            "blocks": [[0, 0, 0, "stone"], [0, 1, 0, "glass"]],
            "models": {"stone": {"solid": True}, "glass": {"boxes": []}},
        }
        self.assertTrue(self.call("route", self.put(job))["examples"][0]["unknown"])

    def test_projection_with_pitch_and_yaw(self):
        cam = {"eye": [4, 5, 6], "yaw": 90, "pitch": 45, "fov": 60, "size": [800, 600]}
        job = {
            "camera": cam,
            "models": {},
            "blocks": [],
            "points": [[0, 1, 6], [0, 2, 6]],
            "pick": {"pixel": [400, 300], "axis": "x", "value": 0},
        }
        report = self.call("view", self.put(job))
        self.assertEqual(report["pick"], [0, 1, 6])
        self.assertEqual(report["points"][0]["pixel"], [400, 300])
        self.assertLess(report["points"][1]["pixel"][1], 300)

    def test_registry_validates_names_and_combinations(self):
        report = {
            "minecraft:oak_log": {
                "states": [
                    {"properties": {"axis": "y"}, "default": True},
                    {"properties": {"axis": "x"}},
                ]
            }
        }
        registry = self.put(report, "blocks.json")
        job = self.put({"blocks": [[0, 0, 0, "oak_log[axis=x]"]]})
        ok = self.call("build", job, "valid", "--registry", registry)
        self.assertEqual(ok["checked_states"], 1)
        self.call(
            "build",
            self.put({"blocks": [[0, 0, 0, "oak_log[axis=q]"]]}),
            "bad",
            "--registry",
            registry,
            ok=False,
        )
        self.assertFalse((self.work / "bad").exists())
        self.call(
            "build",
            self.put({"blocks": [[0, 0, 0, "unknown"]]}),
            "bad",
            "--registry",
            registry,
            ok=False,
        )

    def test_catalog_keeps_coverage_and_ignores_invisible_pixels(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("optional Pillow")
        texture = Image.new("RGBA", (2, 1), (0, 0, 255, 0))
        texture.putpixel((1, 0), (255, 0, 0, 255))
        texture.save(self.work / "sample.png")
        job = {
            "parts": [{"state": "red_stained_glass", "textures": {"south": "sample.png"}}],
            "target": {"south": "#800000"},
            "back": {"south": "#000000"},
        }
        table = self.call("catalog", self.put(job), "parts.json")
        self.assertEqual(table["parts"][0]["faces"]["south"], "#ff0000")
        self.assertEqual(table["parts"][0]["coverage"]["south"], 0.5)
        self.assertLess(self.call("select", "parts.json")[0]["error"], 1)
        self.call("catalog", self.put(job), "parts.json", ok=False)
        job["parts"][0]["textures"]["south"] = "../outside.png"
        self.call("catalog", self.put(job), "outside.json", ok=False)

    def require_pillow(self):
        from importlib.util import find_spec

        if find_spec("PIL") is None:
            self.skipTest("optional Pillow")

    def comparison_fixture(self):
        self.require_pillow()
        scene = {
            "blocks": [[0, 0, 2, "stone"], [0, 0, 4, "stone"]],
            "colors": {"stone": "#a79585", "dirt": "#885537"},
        }
        study = {
            "edits": [[0, 0, 4, "stone", "dirt"]],
            "views": [
                {
                    "name": "<front>",
                    "eye": [0.5, 0.5, 0.5],
                    "yaw": 0,
                    "pitch": 0,
                    "fov": 60,
                    "size": [64, 40],
                },
                {
                    "name": "back",
                    "eye": [0.5, 0.5, 6.5],
                    "yaw": 180,
                    "pitch": 0,
                    "fov": 60,
                    "size": [64, 40],
                },
            ],
        }
        return scene, study

    def compare(self, scene, study, name="pair.html", ok=True):
        return self.call("compare", self.put(scene, "scene.json"), self.put(study), name, ok=ok)

    def test_compare_distinguishes_hidden_edits_and_exports_html(self):
        scene, study = self.comparison_fixture()
        result = self.compare(scene, study)
        self.assertEqual(result["changed_cells"], 1)
        front, back = result["views"]
        self.assertEqual(front["changed_pixels"], 0)
        self.assertEqual(back["changed_pixels"], 24 * 24)
        page = (self.work / "pair.html").read_text(encoding="utf8")
        self.assertIn("&lt;front&gt;", page)
        self.assertNotIn("<front>", page)
        self.assertGreaterEqual(page.count("data:image/png;base64,"), 4)
        self.compare(scene, study, ok=False)
        self.assertEqual((self.work / "pair.html").read_text(encoding="utf8"), page)

    def test_compare_starts_from_existing_edits_and_enforces_guards(self):
        scene, study = self.comparison_fixture()
        scene["edits"] = [[0, 0, 4, "stone", "dirt"]]
        self.compare(scene, study, ok=False)
        study["edits"] = [[0, 0, 4, "dirt", None]]
        scene["protected"] = [[0, 0, 4]]
        self.compare(scene, study, ok=False)
        scene["protected"] = []
        scene["openings"] = [[0, 0, 3]]
        study["edits"].append([0, 0, 3, None, "stone"])
        self.compare(scene, study, ok=False)
        study["edits"].pop()
        result = self.compare(scene, study)
        self.assertEqual(result["views"][0]["changed_pixels"], 0)
        self.assertGreater(result["views"][1]["changed_pixels"], 0)

    def test_compare_stops_at_64_blocks_even_on_oblique_rays(self):
        scene, study = self.comparison_fixture()
        scene["blocks"] = [[70, 0, 35, "stone"]]
        study["edits"] = [[70, 0, 35, "stone", None]]
        study["views"] = [dict(study["views"][0], fov=90, size=[3, 1])]
        result = self.compare(scene, study)
        self.assertEqual(result["views"][0]["changed_pixels"], 0)

    def test_compare_requires_valid_views(self):
        scene, study = self.comparison_fixture()
        first = study["views"][0]
        for views in (
            [],
            [first, first],
            [dict(first, size=[-1, 32])],
            [dict(first, fov=180)],
            [dict(first, size=[999999, 999999])],
            [dict(first, eye=[0.5, 0.5, 4.5])],
        ):
            self.compare(scene, dict(study, views=views), ok=False)
            self.assertFalse((self.work / "pair.html").exists())

    def test_search_prefers_phrases_to_scattered_characters(self):
        book = self.put(
            {
                "lessons": [
                    {"problem": "窗前的风景", "check": "看开口", "exception": "门厅"},
                    {"problem": "窗景", "check": "看开口", "exception": "门厅"},
                ]
            }
        )
        hits = self.call("find", "窗景", "--book", book)
        self.assertEqual(hits[0]["problem"], "窗景")
        self.assertEqual(self.call("find", "窗台", "--book", book), [])
        self.assertEqual(len(self.call("find", "窗", "--book", book)), 2)

    def test_compare_bridge_keeps_entrance_but_interrupts_view(self):
        self.require_pillow()
        self.call("demo", "bridge")
        study = json.loads((ROOT / "examples/bridge-study.json").read_text(encoding="utf8"))
        for v in study["views"]:
            v["size"] = [80, 45]
        result = self.call("compare", "bridge/scene.json", self.put(study), "pair.html")
        self.assertEqual(result["changed_cells"], 9)
        entrance, middle, bank = result["views"]
        self.assertLess(entrance["changed_pixels"], bank["changed_pixels"])
        self.assertLess(bank["changed_pixels"], middle["changed_pixels"])

    def test_example_jobs(self):
        for cmd in ("terrain", "view", "select", "route"):
            self.call(cmd, ROOT / "examples" / (cmd + ".json"))
        self.assertTrue(self.call("find", "屋檐"))


if __name__ == "__main__":
    unittest.main()
