"""Release checks on a clean checkout."""

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Distribution(unittest.TestCase):
    def test_portable_skill(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("optional PyYAML")
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        header = yaml.safe_load(skill.split("---", 2)[1])
        profile = yaml.safe_load((ROOT / "agents/openai.yaml").read_text(encoding="utf-8"))
        self.assertRegex(header["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertLessEqual(len(header["name"]), 64)
        self.assertTrue(0 < len(header["description"]) <= 1024)
        self.assertIn("$" + header["name"], profile["interface"]["default_prompt"])

    def test_local_links(self):
        for source in [*ROOT.glob("*.md"), *(ROOT / "references").glob("*.md")]:
            for url in re.findall(r"\]\(([^)]+)\)", source.read_text(encoding="utf-8")):
                if url.startswith("https://"):
                    continue
                name, _, anchor = url.partition("#")
                path = (source.parent / name).resolve() if name else source
                with self.subTest(page=source.name, link=url):
                    self.assertTrue(path.is_relative_to(ROOT))
                    self.assertTrue(path.is_file())
                    if anchor:
                        headings = re.findall(r"^#+ (.+)$", path.read_text(encoding="utf-8"), re.M)
                        self.assertIn(anchor, [h.lower().replace(" ", "-") for h in headings])

    def test_demo_documentation_is_current_without_site_packages(self):
        with tempfile.TemporaryDirectory() as name:
            subprocess.run(
                [sys.executable, "-B", "-S", str(ROOT / "scripts/mcbuild.py"), "demo", "bridge"],
                cwd=name,
                check=True,
                capture_output=True,
            )
            self.assertEqual(
                (Path(name) / "bridge/preview.svg").read_bytes(),
                (ROOT / "examples/bridge.svg").read_bytes(),
            )
