"""The architecture guide must name every source file, source folder, and settings file, and nothing that is gone."""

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

    def test_guide_lists_every_folder_and_settings_file(self) -> None:
        guide = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
        folders = {f"{path.relative_to(PACKAGE).as_posix()}/" for path in PACKAGE.rglob("*")
                   if path.is_dir() and "__pycache__" not in path.parts and any(path.glob("*.*"))}
        settings = {f"configs/{path.name}" for path in (ROOT / "configs").iterdir()}
        missing = sorted(name for name in folders | settings if f"`{name}" not in guide)
        self.assertEqual(missing, [], "Update docs/architecture.md after adding or renaming a folder or settings file.")

    def test_every_path_in_the_guide_exists(self) -> None:
        guide = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
        for path in set(re.findall(r"`([\w/]+\.(?:py|yaml))`", guide)):
            with self.subTest(path=path):
                self.assertTrue((PACKAGE / path).is_file() or (ROOT / path).is_file())
