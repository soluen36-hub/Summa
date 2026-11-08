import logging
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import warnings
from pathlib import Path
from unittest import mock

from leitor import crashlog, winconsole

ROOT = Path(__file__).resolve().parent.parent


class TempCase(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="leitor_test_"))
        self.log = self.dir / crashlog.LOG_NAME
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.addCleanup(crashlog.shutdown_logging)

    def setup_log(self, **kw):
        kw.setdefault("fatal_dump", False)
        return crashlog.setup_logging(self.log, **kw)

    def text(self) -> str:
        return self.log.read_text(encoding="utf-8") if self.log.exists() else ""


class LocationTest(TempCase):
    def test_not_frozen_is_the_folder_of_run_py(self):
        self.assertTrue((crashlog.app_dir() / "run.pyw").is_file())

    def test_frozen_is_the_folder_of_the_executable(self):
        d = crashlog.app_dir(frozen=True, executable=str(self.dir / "Leitor.exe"))
        self.assertEqual(d, self.dir.resolve())

    def test_log_file_name_and_location(self):
        self.assertEqual(crashlog.log_path(self.dir), self.dir / "erro_log.txt")

    def test_unwritable_folder_falls_back_to_the_user_folder(self):
        blocker = self.dir / "arquivo"
        blocker.write_text("x")
        fallback = self.dir / "dados"
        p = crashlog.log_path(blocker / "sub", fallback)
        self.assertEqual(p, fallback / "erro_log.txt")

    def test_writability_probe_leaves_no_trace(self):
        self.assertTrue(crashlog.dir_writable(self.dir))
        self.assertEqual(list(self.dir.iterdir()), [])

    def test_user_folder_per_system(self):
        p = crashlog.user_log_dir("win32", {"LOCALAPPDATA": "C:\\Users\\x\\AppData\\Local"}, "C:\\Users\\x")
        self.assertEqual(p.name, "LeitorDeLivros")
        self.assertTrue(str(p).startswith("C:\\Users\\x\\AppData\\Local"))
        self.assertEqual(crashlog.user_log_dir("win32", {}, "/home/x").parts[-3:], ("AppData", "Local", "LeitorDeLivros"))
        self.assertEqual(crashlog.user_log_dir("darwin", {}, "/Users/x"), Path("/Users/x/Library/Logs/LeitorDeLivros"))
        self.assertEqual(crashlog.user_log_dir("linux", {}, "/home/x"), Path("/home/x/.local/state/leitor"))
        self.assertEqual(crashlog.user_log_dir("linux", {"XDG_STATE_HOME": "/tmp/st"}, "/home/x"), Path("/tmp/st/leitor"))


class LoggingTest(TempCase):
    def test_errors_and_warnings_are_written_but_info_is_not(self):
        path = self.setup_log()
        self.assertEqual(path, self.log)
        log = logging.getLogger("leitor.teste")
        log.info("informação solta")
        log.warning("aviso importante")
        log.error("erro de verdade")
        text = self.text()
        self.assertIn("aviso importante", text)
        self.assertIn("erro de verdade", text)
        self.assertNotIn("informação solta", text)
        self.assertIn("ERROR", text)
        self.assertIn("leitor.teste", text)

    def test_file_is_not_created_until_something_is_logged(self):
        self.setup_log()
        self.assertFalse(self.log.exists())

    def test_exception_is_logged_with_traceback_and_versions(self):
        self.setup_log()
        try:
            raise ValueError("deu ruim")
        except ValueError:
            crashlog.log_exception(*sys.exc_info(), version="9.9.9")
        text = self.text()
        self.assertIn("ValueError: deu ruim", text)
        self.assertIn("Traceback (most recent call last)", text)
        self.assertIn("Summa 9.9.9", text)
        self.assertIn("Python", text)

    def test_setup_twice_does_not_duplicate_lines(self):
        self.setup_log()
        self.setup_log()
        logging.getLogger("leitor").error("uma vez só")
        self.assertEqual(self.text().count("uma vez só"), 1)

    def test_python_warnings_are_captured(self):
        self.setup_log()
        with warnings.catch_warnings():
            warnings.simplefilter("always")
            warnings.warn("cuidado com isto")
        self.assertIn("cuidado com isto", self.text())

    def test_old_log_is_rotated_instead_of_growing_forever(self):
        self.setup_log(max_bytes=2000)
        for i in range(200):
            logging.getLogger("leitor").error("linha de erro número %03d com algum texto para encher", i)
        backup = self.dir / "erro_log.txt.1"
        self.assertTrue(backup.exists())
        self.assertLess(self.log.stat().st_size, 4000)
        self.assertIn("número 199", self.text())             # o mais recente fica no arquivo principal
        self.assertFalse((self.dir / "erro_log.txt.2").exists())

    def test_unwritable_log_never_breaks_the_program(self):
        blocker = self.dir / "arquivo"
        blocker.write_text("x")
        crashlog.setup_logging(blocker / "sub" / crashlog.LOG_NAME, fatal_dump=False)
        logging.getLogger("leitor").error("sem onde gravar")     # não pode levantar erro

    def test_console_mode_also_prints_to_the_terminal(self):
        import io
        fake = io.StringIO()
        with mock.patch.object(sys, "stderr", fake):
            self.setup_log(console=True)
            logging.getLogger("leitor").info("só no terminal")
            logging.getLogger("leitor").error("nos dois")
        self.assertIn("só no terminal", fake.getvalue())
        self.assertNotIn("só no terminal", self.text())          # o arquivo só guarda aviso/erro
        self.assertIn("nos dois", self.text())

    def test_shutdown_restores_the_logger_and_warnings(self):
        root = logging.getLogger()
        before_handlers, before_level = list(root.handlers), root.level
        self.setup_log()
        crashlog.shutdown_logging()
        self.assertEqual(root.handlers, before_handlers)
        self.assertEqual(root.level, before_level)


class ThreadHookTest(TempCase):
    def test_exception_in_a_thread_is_logged(self):
        self.setup_log()
        original = threading.excepthook
        crashlog.install_thread_hook("1.2.3")

        def boom():
            raise ValueError("erro na thread")

        t = threading.Thread(target=boom)
        t.start()
        t.join()
        crashlog.shutdown_logging()
        self.assertIn("ValueError: erro na thread", self.text())
        self.assertIs(threading.excepthook, original)            # o gancho original volta ao lugar


class StreamTest(TempCase):
    def test_stream_writes_whole_lines_to_the_logger(self):
        self.setup_log()
        stream = crashlog._LogStream(logging.getLogger("leitor.stdio"), logging.WARNING)
        stream.write("meia ")
        stream.write("linha\nsegunda\n\n")
        stream.write("sem quebra no fim")
        stream.flush()
        text = self.text()
        self.assertIn("meia linha", text)
        self.assertIn("segunda", text)
        self.assertIn("sem quebra no fim", text)
        self.assertEqual(text.count("meia linha"), 1)

    def test_stream_looks_like_a_file_without_being_one(self):
        stream = crashlog._LogStream(logging.getLogger("x"), logging.INFO)
        self.assertFalse(stream.isatty())
        self.assertTrue(stream.writable())
        self.assertEqual(stream.write(""), 0)
        with self.assertRaises(OSError):
            stream.fileno()

    def test_without_a_terminal_print_goes_to_the_log_and_never_fails(self):
        old_out, old_err = sys.stdout, sys.stderr
        self.setup_log()
        try:
            sys.stdout = sys.stderr = None                       # como no pythonw
            crashlog.route_streams_to_log()
            print("conversa solta")                              # stdout: descartado (INFO)
            print("aviso de biblioteca", file=sys.stderr)        # stderr: vai para o log
            sys.stderr.flush()
        finally:
            sys.stdout, sys.stderr = old_out, old_err
        text = self.text()
        self.assertIn("aviso de biblioteca", text)
        self.assertNotIn("conversa solta", text)


class StartupFailureTest(TempCase):
    def test_logs_and_tells_the_user(self):
        import io
        fake_err = io.StringIO()
        with mock.patch.object(sys, "platform", "linux"), mock.patch.object(sys, "stderr", fake_err):
            try:
                import modulo_que_nao_existe  # noqa: F401
            except ImportError:
                crashlog.report_startup_failure("1.0", path=self.log)
        self.assertIn("ModuleNotFoundError", self.text())
        self.assertIn("não conseguiu iniciar", fake_err.getvalue())
        self.assertIn(str(self.log), fake_err.getvalue())

    def test_without_an_active_exception_does_nothing(self):
        crashlog.report_startup_failure(path=self.log)
        self.assertFalse(self.log.exists())


@unittest.skipIf(sys.platform == "win32", "o teste derruba um processo de propósito")
class NativeCrashTest(TempCase):
    def run_py(self, code: str) -> subprocess.CompletedProcess:
        env = dict(os.environ, PYTHONPATH=str(ROOT))
        return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=str(self.dir),
                              env=env, timeout=60)

    def setup_code(self) -> str:
        return (f"from pathlib import Path; from leitor import crashlog; "
                f"crashlog.setup_logging(Path({str(self.log)!r}));")

    def test_clean_exit_leaves_no_fatal_file(self):
        r = self.run_py(self.setup_code())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((self.dir / crashlog.FATAL_NAME).exists())

    def test_native_crash_is_recorded_and_reported_on_the_next_start(self):
        crash = self.run_py(self.setup_code() + "import faulthandler; faulthandler._sigsegv()")
        self.assertNotEqual(crash.returncode, 0)
        fatal = self.dir / crashlog.FATAL_NAME
        self.assertTrue(fatal.exists() and "Segmentation fault" in fatal.read_text(encoding="utf-8"))

        nxt = self.run_py(self.setup_code() + "print(crashlog.previous_crash())")
        self.assertEqual(nxt.returncode, 0, nxt.stderr)
        self.assertEqual(nxt.stdout.strip(), "True")
        self.assertIn("terminou de repente", self.text())
        self.assertIn("Segmentation fault", self.text())
        self.assertFalse(fatal.exists())                         # absorvido pelo log; não avisa de novo

        again = self.run_py(self.setup_code() + "print(crashlog.previous_crash())")
        self.assertEqual(again.stdout.strip(), "False")


class WinConsoleTest(unittest.TestCase):
    def test_only_a_console_owned_by_this_program_is_closed(self):
        self.assertTrue(winconsole.should_detach(1))
        self.assertFalse(winconsole.should_detach(0))   # sem terminal
        self.assertFalse(winconsole.should_detach(2))   # PowerShell/cmd + python
        self.assertFalse(winconsole.should_detach(3))   # py.exe + python + shell

    def test_other_systems_are_untouched(self):
        with mock.patch.object(sys, "platform", "linux"):
            self.assertFalse(winconsole.detach_if_alone())
        with mock.patch.object(sys, "platform", "darwin"):
            self.assertFalse(winconsole.detach_if_alone())


if __name__ == "__main__":
    unittest.main()
