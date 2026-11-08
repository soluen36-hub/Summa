import tempfile
import unittest
from pathlib import Path

from leitor import atalho, winconsole


class FakeResult:
    def __init__(self, returncode=0, stderr=b""):
        self.returncode, self.stderr = returncode, stderr


class ShortcutTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.app = self.root / "Meu Leitor çã"          # espaço e acento de propósito
        (self.app / "assets").mkdir(parents=True)
        (self.app / "run.pyw").write_text("x")
        (self.app / "assets" / "summa.ico").write_bytes(b"ico")
        self.state = self.root / "state" / "atalho.json"
        self.calls = []

    def tearDown(self):
        self._tmp.cleanup()

    def runner(self, spec):
        self.calls.append(spec)
        Path(spec["lnk"]).write_bytes(b"lnk")
        return FakeResult()

    def ensure(self, **kw):
        args = dict(app_dir=self.app, executable=r"C:\Py\python.exe", platform="win32",
                    state_path=self.state, frozen=False, runner=self.runner)
        args.update(kw)
        return atalho.ensure_shortcut(**args)

    def test_pythonw_for(self):
        self.assertEqual(atalho.pythonw_for(r"C:\Py\python.exe"), str(Path(r"C:\Py\pythonw.exe")))
        self.assertEqual(atalho.pythonw_for(r"C:\Py\PYTHON.EXE"), str(Path(r"C:\Py\pythonw.exe")))
        self.assertEqual(atalho.pythonw_for(r"C:\Py\pythonw.exe"), r"C:\Py\pythonw.exe")

    def test_spec(self):
        spec = atalho.shortcut_spec(self.app, "python.exe")
        self.assertEqual(spec["lnk"], str(self.app / "Summa.lnk"))
        self.assertEqual(spec["args"], f'"{self.app / "run.pyw"}"')
        self.assertEqual(spec["icon"], str(self.app / "assets" / "summa.ico"))
        self.assertEqual(spec["dir"], str(self.app))
        self.assertTrue(spec["target"].endswith("pythonw.exe"))
        (self.app / "assets" / "summa.ico").unlink()
        self.assertIsNone(atalho.shortcut_spec(self.app))

    def test_create_then_ok_then_repair(self):
        self.assertEqual(self.ensure(), "created")
        self.assertEqual(len(self.calls), 1)
        self.assertTrue((self.app / "Summa.lnk").is_file())
        self.assertEqual(self.ensure(), "ok")
        self.assertEqual(len(self.calls), 1)                       # não refaz à toa
        (self.app / "Summa.lnk").unlink()
        self.assertEqual(self.ensure(), "created")                 # apagado pelo usuário: volta
        self.assertEqual(self.ensure(executable=r"D:\Outro\python.exe"), "created")  # Python mudou
        self.assertEqual(len(self.calls), 3)

    def test_moved_folder_is_rebuilt(self):
        self.assertEqual(self.ensure(), "created")
        moved = self.root / "Nova Pasta"
        self.app.rename(moved)
        self.assertEqual(self.ensure(app_dir=moved), "created")
        self.assertEqual(self.calls[-1]["dir"], str(moved))

    def test_desktop_copy(self):
        self.assertTrue(atalho.shortcut_spec(self.app)["desktop"])
        self.assertIn("GetFolderPath('Desktop')", atalho.PS_SCRIPT)   # a pasta real (OneDrive incluído)
        self.assertIn("catch{}", atalho.PS_SCRIPT)                    # falha na Área de Trabalho não derruba o resto

    def test_old_state_is_rebuilt_for_desktop(self):
        self.assertEqual(self.ensure(), "created")
        spec = atalho.shortcut_spec(self.app, r"C:\Py\python.exe")
        old = {k: v for k, v in spec.items() if k != "desktop"}       # estado gravado pela versão 0.19.1
        self.state.write_text(atalho._signature(old), encoding="utf-8")
        self.assertEqual(self.ensure(), "created")

    def test_env_script_has_no_paths_inline(self):
        self.assertNotIn("Meu Leitor", atalho.PS_SCRIPT)
        for var in ("SUMMA_LNK", "SUMMA_TARGET", "SUMMA_ARGS", "SUMMA_DIR", "SUMMA_ICON"):
            self.assertIn(var, atalho.PS_SCRIPT)

    def test_skips(self):
        self.assertEqual(self.ensure(platform="linux"), "skipped")
        self.assertEqual(self.ensure(frozen=True), "skipped")
        (self.app / "assets" / "summa.ico").unlink()
        self.assertEqual(self.ensure(), "skipped")
        self.assertEqual(self.calls, [])

    def test_failures_never_raise(self):
        self.assertEqual(self.ensure(runner=lambda spec: FakeResult(1, b"erro")), "failed")
        self.assertEqual(self.ensure(runner=lambda spec: FakeResult(0)), "failed")  # disse ok mas não criou
        def boom(spec):
            raise OSError("sem powershell")
        self.assertEqual(self.ensure(runner=boom), "failed")
        self.assertFalse(self.state.exists())                      # falha não grava estado: tenta de novo depois

    def test_corrupt_state_is_ignored(self):
        self.state.parent.mkdir(parents=True)
        self.state.write_text("{lixo")
        (self.app / "Summa.lnk").write_bytes(b"x")
        self.assertEqual(self.ensure(), "created")


class AppIdTests(unittest.TestCase):
    def test_not_windows(self):
        import sys
        if sys.platform != "win32":
            self.assertFalse(winconsole.set_app_id())
        self.assertEqual(winconsole.APP_ID, "Summa.Leitor")


class ProjectFilesTests(unittest.TestCase):
    ROOT = Path(__file__).resolve().parents[1]

    def test_single_launcher_with_icon_asset(self):
        self.assertTrue((self.ROOT / "run.pyw").is_file())
        self.assertFalse((self.ROOT / "run.py").exists())       # o que abria o terminal foi removido
        ico = (self.ROOT / "assets" / "summa.ico").read_bytes()
        self.assertEqual(ico[:4], b"\x00\x00\x01\x00")          # cabeçalho ICO válido


if __name__ == "__main__":
    unittest.main()
