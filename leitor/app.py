"""Ponto de entrada da aplicação.
"""
from __future__ import annotations

import logging
import sys
import threading
import traceback
from pathlib import Path

from PySide6.QtCore import QLocale, QSettings, QTimer, QUrl, QtMsgType, qInstallMessageHandler
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from . import __version__, atalho, crashlog, i18n, paths, winconsole
from .constants import APP_NAME
from .i18n import tr
from .window import MainWindow

MAX_ERROR_DIALOGS = 3   # depois disso os erros só vão para o arquivo de log (evita uma enxurrada de janelas)
MAX_SUMMARY_CHARS = 240


def _prepare_logging() -> Path:
    """Liga o log em erro_log.txt e, sem terminal, manda print()/stderr para ele.

    `--console` mantém o terminal aberto e mostra o log também nele (para depurar).
    """
    console_mode = "--console" in sys.argv
    if console_mode:
        sys.argv.remove("--console")
    detached = False if console_mode else winconsole.detach_if_alone()
    path = crashlog.setup_logging(console=console_mode)
    if detached or sys.stdout is None or sys.stderr is None:  # sem terminal: print() daria erro
        crashlog.route_streams_to_log()
    crashlog.install_thread_hook(__version__)
    return path


def _install_qt_log_handler() -> None:
    """Mensagens do próprio Qt: críticas e fatais vão para o log como erro; avisos (quase sempre
    inofensivos) só aparecem no modo --console."""
    qt_log = logging.getLogger("leitor.qt")
    levels = {
        QtMsgType.QtDebugMsg: logging.DEBUG,
        QtMsgType.QtInfoMsg: logging.INFO,
        QtMsgType.QtWarningMsg: logging.INFO,
        QtMsgType.QtCriticalMsg: logging.ERROR,
        QtMsgType.QtFatalMsg: logging.CRITICAL,
    }

    def handler(mode, _context, message):
        qt_log.log(levels.get(mode, logging.INFO), message)

    qInstallMessageHandler(handler)


def _summary(exc_type, exc) -> str:
    text = f"{exc_type.__name__}: {exc}".strip()
    return text if len(text) <= MAX_SUMMARY_CHARS else text[:MAX_SUMMARY_CHARS - 1] + "…"


def _show_error_box(summary: str, path: Path, headline: str | None = None) -> None:
    """Caixa discreta: ícone de aviso, uma linha com o erro, onde está o log e um botão para abri-lo."""
    box = QMessageBox(QApplication.activeWindow())
    box.setIcon(QMessageBox.Warning)
    box.setWindowTitle(APP_NAME)
    box.setText(headline or tr("app.error_default"))
    box.setInformativeText(f"{summary}\n\n{tr('app.error_details')}\n{path}")
    ok = box.addButton(tr("common.ok"), QMessageBox.AcceptRole)
    open_log = box.addButton(tr("app.open_log"), QMessageBox.ActionRole)
    box.setDefaultButton(ok)
    box.exec()
    if box.clickedButton() is open_log:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


def _install_excepthook(path: Path) -> None:
    """Erros inesperados: gravam no log e avisam numa caixa de mensagem (sem terminal não há outro aviso)."""
    state = {"count": 0, "busy": False}

    def hook(exc_type, exc, tb):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc, tb)
            return
        crashlog.log_exception(exc_type, exc, tb, __version__)
        if sys.stderr is not None and sys.stderr is sys.__stderr__:  # terminal de verdade (modo --console)
            traceback.print_exception(exc_type, exc, tb)
        if state["busy"] or state["count"] >= MAX_ERROR_DIALOGS:
            return  # já há uma caixa aberta, ou já avisou demais: o resto só vai para o arquivo
        state["busy"] = True
        state["count"] += 1
        try:
            _show_error_box(_summary(exc_type, exc), path)
        except Exception:  # noqa: BLE001 - o aviso nunca pode causar outro erro
            pass
        finally:
            state["busy"] = False

    sys.excepthook = hook


def _set_app_icon(app) -> None:
    """Ícone do Summa na barra de título e na barra de tarefas (assets/summa.ico). Sem o arquivo, fica o padrão."""
    try:
        icon = paths.find_icon()
        if icon is not None:
            app.setWindowIcon(QIcon(str(icon)))
    except Exception:  # noqa: BLE001 - o ícone é enfeite: nunca pode impedir a abertura
        logging.getLogger(__name__).exception("Falha ao carregar o ícone")


def _init_language() -> None:
    """Idioma salvo (ou o do sistema) já antes da janela, para os avisos de erro."""
    try:
        saved = QSettings("LeitorDeLivros", "Leitor").value("language", "", type=str)
        i18n.set_language(i18n.normalize(saved) or i18n.detect(QLocale.system().name()))
    except Exception:  # noqa: BLE001 - sem idioma salvo, fica o padrão
        logging.getLogger(__name__).exception("Falha ao ler o idioma salvo")


def main():
    path = _prepare_logging()
    winconsole.set_app_id()  # ícone do Summa (e não o do Python) na barra de tarefas
    app = QApplication(sys.argv)
    app.setOrganizationName("LeitorDeLivros")  # nomes antigos mantidos: definem onde ficam as preferências e o cache
    app.setApplicationName("Leitor")
    app.setStyle("Fusion")  # aparência consistente no Windows e no Linux
    _set_app_icon(app)
    _init_language()
    _install_qt_log_handler()
    _install_excepthook(path)

    win = MainWindow()
    win.show()  # abre direto, sem tela de abertura

    threading.Thread(target=atalho.ensure_shortcut, daemon=True).start()  # Summa.lnk com o ícone (Windows)
    if crashlog.previous_crash():  # a última execução fechou de repente: avisa uma vez
        QTimer.singleShot(600, lambda: _show_error_box(
            tr("app.crash_summary"), path, headline=tr("app.crash_headline", app=APP_NAME)))

    sys.exit(app.exec())
