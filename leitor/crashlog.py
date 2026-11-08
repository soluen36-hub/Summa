"""Registro de erros com o módulo `logging` do Python (sem Qt, testável).

Sem janela de terminal (.pyw, pythonw, atalho ou executável --noconsole) um erro não aparece em lugar nenhum.
Por isso tudo o que dá errado é gravado em **erro_log.txt**, na pasta do programa (a mesma de run.pyw; se
essa pasta não aceitar gravação, na pasta de dados do usuário). O arquivo é rotacionado em ~200 KB
(a parte antiga fica em erro_log.txt.1).

O que é registrado:
  * exceções não tratadas (com a pilha completa);
  * `logging.warning/error/...` de qualquer parte do programa ou das bibliotecas;
  * `warnings.warn(...)` do Python;
  * texto escrito em sys.stderr quando não há terminal;
  * travamentos nativos (Qt/MuPDF) — via faulthandler, anotados no início da execução seguinte.
"""
from __future__ import annotations

import atexit
import faulthandler
import logging
import logging.handlers
import os
import platform as _platform
import sys
import tempfile
import threading
from pathlib import Path

LOG_NAME = "erro_log.txt"
FATAL_NAME = "erro_fatal.txt"        # só existe se o programa morrer de forma nativa; é absorvido no log
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
MAX_LOG_BYTES = 200_000
BACKUP_COUNT = 1

_STATE: dict = {
    "path": None,            # caminho do erro_log.txt em uso
    "handlers": [],          # handlers que ESTE módulo colocou no logger raiz
    "old_level": None,
    "old_thread_hook": None,
    "fatal_file": None,      # arquivo aberto do faulthandler
    "fatal_path": None,
    "previous_fatal": False,
}


# --------------------------------------------------------------------------
# Onde fica o arquivo
# --------------------------------------------------------------------------
def app_dir(frozen: bool | None = None, executable: str | None = None, module_file: str | None = None) -> Path:
    """Pasta do programa: a de run.pyw (ou a do .exe, quando compilado com PyInstaller)."""
    frozen = getattr(sys, "frozen", False) if frozen is None else frozen
    if frozen:
        return Path(executable or sys.executable).resolve().parent
    return Path(module_file or __file__).resolve().parent.parent


def user_log_dir(platform: str | None = None, environ=None, home=None) -> Path:
    """Pasta de reserva (dados do usuário) para quando a pasta do programa não aceita gravação."""
    platform = platform or sys.platform
    environ = os.environ if environ is None else environ
    home = Path(home) if home else Path.home()
    if platform.startswith("win"):
        base = environ.get("LOCALAPPDATA") or str(home / "AppData" / "Local")
        return Path(base) / "LeitorDeLivros"
    if platform == "darwin":
        return home / "Library" / "Logs" / "LeitorDeLivros"
    base = environ.get("XDG_STATE_HOME") or str(home / ".local" / "state")
    return Path(base) / "leitor"


def dir_writable(directory: Path) -> bool:
    """Testa gravar na pasta sem deixar rastro (cria e apaga um arquivo temporário)."""
    try:
        directory.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=directory, prefix=".leitor_", delete=True):
            pass
        return True
    except OSError:
        return False


def log_path(base: Path | None = None, fallback: Path | None = None) -> Path:
    """erro_log.txt ao lado do programa; se não der para gravar lá (ex.: Program Files), na pasta do usuário."""
    base = Path(base) if base else app_dir()
    if dir_writable(base):
        return base / LOG_NAME
    return (Path(fallback) if fallback else user_log_dir()) / LOG_NAME


# --------------------------------------------------------------------------
# Configuração do logging
# --------------------------------------------------------------------------
class _LogStream:
    """Parece um arquivo para print()/sys.stderr, mas escreve linhas no logger (sem terminal não há onde escrever)."""
    encoding = "utf-8"
    errors = "replace"

    def __init__(self, logger: logging.Logger, level: int):
        self._logger, self._level, self._buffer = logger, level, ""

    def write(self, text) -> int:
        if not text:
            return 0
        self._buffer += str(text)
        while "\n" in self._buffer:
            line, self._buffer = self._buffer.split("\n", 1)
            if line.strip():
                self._logger.log(self._level, line.rstrip())
        return len(text)

    def flush(self) -> None:
        if self._buffer.strip():
            self._logger.log(self._level, self._buffer.rstrip())
        self._buffer = ""

    def isatty(self) -> bool:
        return False

    def writable(self) -> bool:
        return True

    def fileno(self) -> int:
        raise OSError("sem arquivo associado")


def collect_previous_fatal(directory: Path) -> str:
    """Se a execução anterior morreu de forma nativa, o faulthandler deixou a pilha em erro_fatal.txt.
    Copia esse texto para o log, apaga o arquivo e devolve o texto ("" se não houve nada)."""
    path = Path(directory) / FATAL_NAME
    try:
        text = path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""
    try:
        path.unlink()
    except OSError:
        pass
    if text:
        logging.getLogger("leitor").error(
            "A execução anterior terminou de repente (falha fatal do Python/Qt/biblioteca nativa):\n%s", text)
    return text


def _enable_fatal_dump(directory: Path) -> None:
    """faulthandler: se o processo morrer sem chance de tratar a exceção, o Python escreve a pilha aqui."""
    path = Path(directory) / FATAL_NAME
    try:
        handle = open(path, "a", encoding="utf-8")
        faulthandler.enable(file=handle, all_threads=True)
    except (OSError, ValueError, RuntimeError):
        return
    _STATE["fatal_file"], _STATE["fatal_path"] = handle, path
    atexit.register(_close_fatal_dump)


def _close_fatal_dump() -> None:
    """Saída normal: desliga o faulthandler e apaga o arquivo vazio (assim só sobra rastro se houve falha)."""
    handle, path = _STATE["fatal_file"], _STATE["fatal_path"]
    if handle is None:
        return
    _STATE["fatal_file"] = _STATE["fatal_path"] = None
    try:
        faulthandler.disable()
        handle.close()
        if path is not None and path.stat().st_size == 0:
            path.unlink()
    except OSError:
        pass


def setup_logging(path: Path | None = None, console: bool = False, max_bytes: int = MAX_LOG_BYTES,
                  fatal_dump: bool = True) -> Path:
    """Liga o registro em arquivo (pode ser chamado de novo: troca a configuração anterior).

    console=True (modo --console) também mostra tudo, inclusive avisos, no terminal.
    Devolve o caminho do erro_log.txt.
    """
    shutdown_logging()
    path = Path(path) if path else log_path()
    root = logging.getLogger()
    _STATE["old_level"] = root.level
    formatter = logging.Formatter(LOG_FORMAT, DATE_FORMAT)
    handlers: list[logging.Handler] = []
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.handlers.RotatingFileHandler(
            path, maxBytes=max_bytes, backupCount=BACKUP_COUNT, encoding="utf-8", delay=True)
        file_handler.setLevel(logging.WARNING)
        file_handler.setFormatter(formatter)
        handlers.append(file_handler)
    except OSError:
        pass
    if console and sys.stderr is not None:
        console_handler = logging.StreamHandler(sys.stderr)
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(formatter)
        handlers.append(console_handler)
    if not handlers:
        handlers.append(logging.NullHandler())  # sem lugar para gravar: o programa segue funcionando
    for handler in handlers:
        root.addHandler(handler)
    root.setLevel(logging.INFO if console else logging.WARNING)
    _STATE["handlers"] = handlers
    _STATE["path"] = path
    logging.captureWarnings(True)  # warnings.warn(...) também vai para o log

    _STATE["previous_fatal"] = False
    if fatal_dump:
        _STATE["previous_fatal"] = bool(collect_previous_fatal(path.parent))
        _enable_fatal_dump(path.parent)
    return path


def shutdown_logging() -> None:
    """Desfaz o que setup_logging fez (usado ao reconfigurar e nos testes)."""
    root = logging.getLogger()
    for handler in _STATE["handlers"]:
        root.removeHandler(handler)
        handler.close()
    _STATE["handlers"] = []
    if _STATE["old_level"] is not None:
        root.setLevel(_STATE["old_level"])
        _STATE["old_level"] = None
    if _STATE["path"] is not None:
        logging.captureWarnings(False)
    if _STATE["old_thread_hook"] is not None:
        threading.excepthook = _STATE["old_thread_hook"]
        _STATE["old_thread_hook"] = None
    _close_fatal_dump()
    _STATE["path"] = None


def current_log_path() -> Path:
    """Caminho do log em uso (ou o que seria usado, se o log ainda não foi ligado)."""
    return _STATE["path"] or log_path()


def previous_crash() -> bool:
    """True se a execução anterior terminou de repente (falha nativa) — o app pode avisar o usuário."""
    return bool(_STATE["previous_fatal"])


def route_streams_to_log() -> None:
    """Sem terminal, sys.stdout/sys.stderr são None ou apontam para um console fechado:
    o que for escrito em stderr vai para o log como aviso; o que for escrito em stdout é descartado
    (nível INFO) — assim print() e bibliotecas barulhentas nunca derrubam o programa."""
    logger = logging.getLogger("leitor.stdio")
    sys.stdout = _LogStream(logger, logging.INFO)
    sys.stderr = _LogStream(logger, logging.WARNING)


# --------------------------------------------------------------------------
# Exceções
# --------------------------------------------------------------------------
def log_exception(exc_type, exc, tb, version: str = "") -> None:
    """Grava uma exceção (com pilha completa, versão do app e do Python) como ERROR."""
    logging.getLogger("leitor").error(
        "Erro não tratado (Summa %s · Python %s · %s)", version or "?", _platform.python_version(), sys.platform,
        exc_info=(exc_type, exc, tb))


def install_thread_hook(version: str = "") -> None:
    """Exceções em threads do Python (threading.Thread) também vão para o log."""
    if _STATE["old_thread_hook"] is None:
        _STATE["old_thread_hook"] = threading.excepthook

    def hook(args):
        if args.exc_type is SystemExit:
            return
        log_exception(args.exc_type, args.exc_value, args.exc_traceback, version)

    threading.excepthook = hook


def report_startup_failure(version: str = "", path: Path | None = None) -> None:
    """Falha ao iniciar (por exemplo, PySide6 não instalado): grava no log e avisa o usuário,
    mesmo sem terminal e antes de existir qualquer janela do Qt."""
    exc_type, exc, tb = sys.exc_info()
    if exc_type is None:
        return
    if not version:
        try:
            from . import __version__ as version
        except Exception:  # noqa: BLE001
            version = ""
    if not _STATE["handlers"]:
        path = setup_logging(path, fatal_dump=False)
    log_exception(exc_type, exc, tb, version)
    shown_path = current_log_path()
    message = (f"O Summa não conseguiu iniciar.\n\n{exc_type.__name__}: {exc}\n\n"
               f"Detalhes gravados em:\n{shown_path}")
    shown = False
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, message, "Summa", 0x10)  # 0x10 = ícone de erro
            shown = True
        except Exception:  # noqa: BLE001 - nada pode falhar aqui
            pass
    if not shown and sys.stderr is not None:
        try:
            print(message, file=sys.stderr)
        except Exception:  # noqa: BLE001
            pass
