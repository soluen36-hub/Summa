import tempfile
import unittest
from pathlib import Path

from leitor import paths
from leitor.constants import APP_NAME


class PathsTests(unittest.TestCase):
    def test_app_name(self):
        self.assertEqual(APP_NAME, "Summa")

    def test_candidate_dirs(self):
        dirs = paths.candidate_dirs(frozen=False, module_file="/app/leitor/paths.py", meipass="/tmp/_MEI1")
        self.assertEqual(dirs, [Path("/app")])
        dirs = paths.candidate_dirs(frozen=True, executable="/prog/Summa.exe", meipass="/tmp/_MEI1")
        self.assertEqual(dirs, [Path("/prog"), Path("/tmp/_MEI1")])

    def test_find_icon(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            self.assertIsNone(paths.find_icon([a, b]))
            (Path(b) / "assets").mkdir()
            (Path(b) / "assets" / "summa.ico").write_bytes(b"x")
            self.assertEqual(paths.find_icon([a, b]), Path(b) / "assets" / "summa.ico")
            self.assertIsNone(paths.find_icon([Path(a) / "nao_existe"]))

    def test_project_icon_exists(self):
        icon = paths.find_icon([Path(__file__).resolve().parents[1]])
        self.assertIsNotNone(icon)


if __name__ == "__main__":
    unittest.main()
