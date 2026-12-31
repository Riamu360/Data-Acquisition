"""Pruebas iniciales de estructura y estado base del repositorio."""

from pathlib import Path
import unittest

import src


REPO_ROOT = Path(__file__).resolve().parent.parent


class SmokeTests(unittest.TestCase):
    def test_package_version(self) -> None:
        self.assertEqual(src.__version__, "0.1.0")

    def test_expected_directories_exist(self) -> None:
        expected_dirs = [
            "src",
            "tests/fixtures",
            "docs/specifications",
            "data/raw",
            "data/processed",
            "data/gold_standard",
            "notebooks",
            ".github/workflows",
        ]
        for rel_path in expected_dirs:
            with self.subTest(directory=rel_path):
                self.assertTrue((REPO_ROOT / rel_path).is_dir(), f"Falta el directorio {rel_path}")


if __name__ == "__main__":
    unittest.main()
