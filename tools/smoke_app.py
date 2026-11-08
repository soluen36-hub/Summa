"""Testa o app.py (log, gancho de erros, caixa de aviso) com Qt de mentira. Uso: python tools/smoke_app.py"""
import logging
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "tools"); sys.path.insert(0, ".")
import qtstub as q  # noqa: E402

q.install()
W, C, G = (sys.modules["PySide6." + n] for n in ("QtWidgets", "QtCore", "QtGui"))
BOXES, OPENED, HANDLERS = [], [], []


class QMessageBox(q.Base):
    next_click = None   # "log" para simular o clique em "Abrir log"

    def __init__(self, parent=None):
        super().__init__()
        self.info = {"title": "", "text": "", "informative": "", "buttons": []}

    def setWindowTitle(self, t): self.info["title"] = t
    def setText(self, t): self.info["text"] = t
    def setInformativeText(self, t): self.info["informative"] = t
    def addButton(self, text, role):
        b = type("Btn", (), {"text": text})()
        self.info["buttons"].append(b)
        return b
    def exec(self):
        BOXES.append(self.info)
        if self.on_exec:
            self.on_exec()
    def clickedButton(self):
        if QMessageBox.next_click == "log":
            return self.info["buttons"][1]
        return self.info["buttons"][0]
    on_exec = None


class QApplication(q.Base):
    @staticmethod
    def activeWindow(): return None
    def exec(self): return 0


class QDesktopServices(q.Base):
    @staticmethod
    def openUrl(url): OPENED.append(url)


class QUrl:
    @staticmethod
    def fromLocalFile(p): return "file:" + p


W.QMessageBox, W.QApplication = QMessageBox, QApplication
G.QDesktopServices, C.QUrl = QDesktopServices, QUrl
C.qInstallMessageHandler = lambda fn: HANDLERS.append(fn)

EVENTS = []
class FakeWin:
    fail = False
    def __init__(self):
        if FakeWin.fail:
            raise RuntimeError("montagem falhou")
        EVENTS.append("window built")
    def show(self): EVENTS.append("window shown")
sys.modules["leitor.window"] = type(sys)("leitor.window"); sys.modules["leitor.window"].MainWindow = FakeWin

from leitor import app, crashlog  # noqa: E402

fails = []
def check(name, cond, extra=""):
    print(("ok   " if cond else "FALHA"), name, extra)
    if not cond:
        fails.append(name)

tmp_dir = Path(tempfile.mkdtemp(prefix="leitor_smoke_"))
tmp = tmp_dir / "erro_log.txt"
crashlog.log_path = lambda *a, **k: tmp
log_text = lambda: tmp.read_text(encoding="utf-8") if tmp.exists() else ""

# --console mantém o terminal, remove o argumento e liga o log no terminal também
sys.argv = ["run.py", "--console"]
path = app._prepare_logging()
check("--console removido do argv", sys.argv == ["run.py"])
check("log em erro_log.txt", path == tmp)
check("fluxos de terminal intactos no --console", sys.stdout is sys.__stdout__)
crashlog.shutdown_logging()

# sem terminal (pythonw): print() e stderr não quebram, e o stderr vai para o log
old = sys.stdout, sys.stderr
sys.argv = ["run.pyw"]
sys.stdout = sys.stderr = None
try:
    app._prepare_logging()
    print("conversa solta")
    print("aviso de biblioteca", file=sys.stderr)
    sys.stderr.flush()
finally:
    sys.stdout, sys.stderr = old
check("sem terminal: stderr vai para o log", "aviso de biblioteca" in log_text())
check("sem terminal: stdout é descartado", "conversa solta" not in log_text())

# mensagens do Qt
app._install_qt_log_handler()
H = HANDLERS[-1]
H(C.QtMsgType.QtWarningMsg, None, "aviso inofensivo do Qt")
H(C.QtMsgType.QtCriticalMsg, None, "problema sério do Qt")
check("aviso do Qt não polui o log", "aviso inofensivo" not in log_text())
check("erro crítico do Qt vai para o log", "problema sério do Qt" in log_text() and "leitor.qt" in log_text())

# gancho de erros: log + caixa discreta
app._install_excepthook(tmp)
for i in range(5):
    try:
        raise RuntimeError(f"falha {i}")
    except RuntimeError:
        sys.excepthook(*sys.exc_info())
log = log_text()
check("5 erros gravados no log com pilha", all(f"RuntimeError: falha {i}" in log for i in range(5)) and "Traceback" in log)
check("só 3 caixas de aviso (sem enxurrada)", len(BOXES) == app.MAX_ERROR_DIALOGS, len(BOXES))
box = BOXES[0]
check("caixa: título, resumo e caminho do log", box["title"] == "Summa" and "RuntimeError: falha 0" in box["informative"] and str(tmp) in box["informative"])
check("caixa: botões OK e Abrir log", [b.text for b in box["buttons"]] == ["OK", "Abrir log"])
check("caixa discreta: sem pilha de chamadas na tela", "Traceback" not in box["informative"] and "File " not in box["informative"])

# resumo longo é cortado
long = app._summary(ValueError, ValueError("x" * 1000))
check("resumo longo é cortado", len(long) <= app.MAX_SUMMARY_CHARS and long.endswith("…"), len(long))

# erro durante a caixa não gera outra caixa (sem recursão)
app._install_excepthook(tmp)
BOXES.clear()
def nested():
    try:
        raise KeyError("erro dentro da caixa")
    except KeyError:
        sys.excepthook(*sys.exc_info())
QMessageBox.on_exec = staticmethod(nested)
try:
    raise OSError("erro de fora")
except OSError:
    sys.excepthook(*sys.exc_info())
QMessageBox.on_exec = None
check("erro dentro da caixa: 1 caixa só, mas os dois no log", len(BOXES) == 1 and "erro dentro da caixa" in log_text() and "erro de fora" in log_text(), len(BOXES))

# botão "Abrir log"
app._install_excepthook(tmp)
BOXES.clear()
QMessageBox.next_click = "log"
try:
    raise ValueError("abrir")
except ValueError:
    sys.excepthook(*sys.exc_info())
QMessageBox.next_click = None
check("'Abrir log' abre o erro_log.txt", OPENED == ["file:" + str(tmp)], OPENED)

# Ctrl+C passa direto
ki, orig = [], sys.__excepthook__
sys.__excepthook__ = lambda *a: ki.append(a[0])
n_boxes = len(BOXES)
sys.excepthook(KeyboardInterrupt, KeyboardInterrupt(), None)
sys.__excepthook__ = orig
check("Ctrl+C passa direto, sem log nem caixa", ki == [KeyboardInterrupt] and len(BOXES) == n_boxes)

# main(): aviso de queda anterior
crashlog.shutdown_logging()
(tmp_dir / "erro_fatal.txt").write_text("Fatal Python error: Segmentation fault\n  File \"x.py\", line 1\n", encoding="utf-8")
BOXES.clear()
sys.argv = ["run.py", "--console"]
try:
    app.main()
except SystemExit:
    pass
crashlog.shutdown_logging()
check("main(): queda anterior vira aviso único", len(BOXES) == 1 and "não fechou normalmente" in BOXES[0]["text"], BOXES)
check("main(): a pilha da queda foi para o log", "Segmentation fault" in log_text())

# ---- abertura direta: sem splash, a janela principal é mostrada na hora
class FakeTimer:
    @staticmethod
    def singleShot(ms, fn): TIMERS.append((ms, fn))
TIMERS = []
app.QTimer = FakeTimer

def run_main():
    EVENTS.clear(); TIMERS.clear()
    try:
        app.main()
    except SystemExit:
        pass
    crashlog.shutdown_logging()

(tmp_dir / "erro_fatal.txt").unlink(missing_ok=True)
run_main()
check("abertura direta: monta e mostra a janela, nessa ordem", EVENTS == ["window built", "window shown"], EVENTS)
check("abertura direta: nenhum timer de espera", not TIMERS, TIMERS)
ICONS = []
app.QIcon = lambda path: ("icon", path)
app.paths.find_icon = lambda dirs=None: Path("/x/assets/summa.ico")
class IconApp: 
    def setWindowIcon(self, i): ICONS.append(i)
app._set_app_icon(IconApp())
check("ícone do Summa vai para a janela", ICONS == [("icon", str(Path("/x/assets/summa.ico")))], ICONS)
app.paths.find_icon = lambda dirs=None: None
ICONS.clear(); app._set_app_icon(IconApp())
check("sem o .ico: segue sem ícone, sem erro", ICONS == [])
check("sem restos do splash no app.py", not any(hasattr(app, n) for n in ("_SPLASH", "_start_splash", "_reveal", "_close_splash", "splash_screen")))

FakeWin.fail = True
EVENTS.clear()
try:
    app.main()
except RuntimeError:
    pass
FakeWin.fail = False
check("janela principal falha: o erro sobe para o gancho (vira aviso e log)", EVENTS == [])

app._show_error_box("x", tmp)
check("caixa de erro abre normalmente", BOXES and BOXES[-1]["informative"].startswith("x"))

print("\n%d falha(s)" % len(fails))
sys.exit(1 if fails else 0)
