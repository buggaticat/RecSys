"""The architecture guide must name every source file and no file that is gone."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
PACKAGE = ROOT / "src" / "recsys"


class ArchitectureGuideTest(unittest.TestCase):
    def test_guide_lists_every_source_file(self) -> None:
        guide = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
        described = set(re.findall(r"^\| `([\w/]+\.py)` \|", guide, re.MULTILINE))
        actual = {path.relative_to(PACKAGE).as_posix() for path in PACKAGE.rglob("*.py") if path.name != "__init__.py"}
        self.assertEqual(described, actual, "Update docs/architecture.md after adding, renaming, or removing a file.")

    def test_every_path_in_the_guide_exists(self) -> None:
        guide = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
        for path in set(re.findall(r"`([\w/]+\.(?:py|yaml))`", guide)):
            with self.subTest(path=path):
                self.assertTrue((PACKAGE / path).is_file() or (ROOT / path).is_file())
