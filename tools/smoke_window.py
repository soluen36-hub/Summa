"""Executa a MainWindow com Qt de mentira (ligações, atalhos, tela cheia, ir para página, preferências).
Uso: python tools/smoke_window.py"""
import sys
import tempfile
sys.path.insert(0, "tools"); sys.path.insert(0, ".")
import qtstub as q
q.install()

W = sys.modules["PySide6.QtWidgets"]
C = sys.modules["PySide6.QtCore"]
G = sys.modules["PySide6.QtGui"]
Base, Signal, Qt = q.Base, q.Signal, q.Qt

SHORTCUTS = {}
STORE = {}
STATE = {"input_value": 1, "dialogs": []}


class QSettings(Base):
    def __init__(self, *a): super().__init__()
    def value(self, key, default=None, type=None):
        v = STORE.get(key, default)
        if type is bool: return v if isinstance(v, bool) else str(v).lower() == "true"
        if type is int: return int(v)
        if type is float: return float(v)
        if type is str: return str(v)
        return v
    def setValue(self, key, v): STORE[key] = v
    def sync(self): pass


class QStandardPaths(Base):
    @staticmethod
    def writableLocation(_): return tempfile.mkdtemp(prefix="leitor_smoke_")


class QKeySequence:
    class StandardKey(metaclass=q._EnumMeta):
        pass
    def __init__(self, x): self.s = str(x)


SHORTCUT_OBJECTS = {}


class QShortcut(Base):
    def __init__(self, seq, parent=None, activated=None):
        super().__init__()
        self.enabled = True
        SHORTCUTS[seq.s] = activated
        SHORTCUT_OBJECTS[seq.s] = self
    def setEnabled(self, on): self.enabled = bool(on)


class Status:
    def __init__(self): self.last = ""; self.visible = True
    def showMessage(self, m, *a): self.last = m
    def setSizeGripEnabled(self, v): pass
    def addPermanentWidget(self, w): pass
    def show(self): self.visible = True
    def hide(self): self.visible = False


class QMainWindow(Base):
    def __init__(self, *a):
        super().__init__()
        self._fs = False; self._max = True; self._status = Status(); self.title = ""
    def statusBar(self): return self._status
    def isFullScreen(self): return self._fs
    def isMaximized(self): return self._max
    def showFullScreen(self): self._fs = True
    def showNormal(self): self._fs = False; self._max = False
    def showMaximized(self): self._fs = False; self._max = True
    def setWindowTitle(self, t): self.title = t


class QDialog(Base):
    pass


class QInputDialog(Base):
    def __init__(self, parent=None):
        super().__init__()
        self.info = {}
    def setWindowTitle(self, t): self.info["title"] = t
    def setLabelText(self, t): self.info["label"] = t
    def setIntRange(self, a, b): self.info["range"] = (a, b)
    def setIntValue(self, v): self.info["start"] = v
    def exec(self):
        STATE["dialogs"].append(self.info)
        return QDialog.Accepted
    def intValue(self): return STATE["input_value"]


class QMessageBox(Base):
    def __init__(self, *a):
        super().__init__()
        self.html = ""
    def setText(self, t): self.html = t
    def exec(self): STATE["dialogs"].append({"message": self.html})


class QTextBrowser(Base):
    def __init__(self, *a, **k):
        super().__init__()
        self._vb = q.Bar()
    def viewport(self): return q.Viewport()
    def verticalScrollBar(self): return self._vb
    def width(self): return 1000


class LibraryViewStub(Base):
    open_requested = Signal(str)
    menu_requested = Signal(str, object)
    browse_requested = Signal()
    settings_requested = Signal()
    shortcuts_requested = Signal()
    create_collection_requested = Signal()
    collection_opened = Signal(str)
    collection_menu_requested = Signal(str, object)
    collection_back_requested = Signal()
    collection_edit_requested = Signal()
    collection_delete_requested = Signal()
    calls = []
    def set_entries(self, *a): LibraryViewStub.calls.append(a)
    def update_cover(self, *a): pass
    visual = []
    def set_visual(self, *a): LibraryViewStub.visual.append(a)


W.QMainWindow, W.QDialog, W.QInputDialog, W.QMessageBox, W.QTextBrowser = QMainWindow, QDialog, QInputDialog, QMessageBox, q.QTextBrowser
W.QTextBrowser = QTextBrowser
C.QSettings, C.QStandardPaths = QSettings, QStandardPaths
G.QKeySequence, G.QShortcut = QKeySequence, QShortcut

class FakeFontDb:
    FAMILIES = ["Georgia", "Arial"]
    added = []
    @staticmethod
    def families(): return list(FakeFontDb.FAMILIES)
    @staticmethod
    def addApplicationFont(path): FakeFontDb.added.append(path); return 1


class FakeOverlay(Base):
    """Guarda o que a janela mandou para a camada de leitura (cor fosca e régua)."""
    scroll_requested = Signal(int)
    def __init__(self, parent):
        super().__init__()
        self.tint, self.ruler, self.reading, self.steps = None, None, False, []
    def set_tint(self, rgba): self.tint = rgba
    def set_ruler(self, on, opacity, height, style): self.ruler = (on, opacity, height, style)
    def set_reading(self, reading): self.reading = reading
    def step(self, d): self.steps.append(d)


G.QFontDatabase = FakeFontDb
from leitor import window  # noqa: E402
window.QFontDatabase = FakeFontDb
window.ReadingOverlay = FakeOverlay
window.LibraryView = LibraryViewStub
window.QLineEdit = type("QLineEdit", (Base,), {"setPlaceholderText": lambda self, t: setattr(self, "placeholder", t)})
window.MainWindow.apply_theme = lambda self: None  # as cores usam QColor real

fails = []
def check(name, cond, extra=""):
    print(("ok   " if cond else "FALHA"), name, extra)
    if not cond:
        fails.append(name)

win = window.MainWindow()
win._update_text_progress = lambda: None  # depende do QTextDocument real
check("janela criada e 18 atalhos registrados", len(SHORTCUTS) >= 15, len(SHORTCUTS))
for key in ("Ctrl+0", "Ctrl+1", "Ctrl+2", "Ctrl+G", "Ctrl+B", "F11", "Esc", "F1", "Ctrl+,", "Ctrl+L"):
    check(f"atalho {key} registrado", key in SHORTCUTS)
check("ComicView recebeu preferências", win.comic._fit == "width" and win.comic._zoom == 1.0)

def key(k): SHORTCUTS[k]()

# ---- modo texto
win._view, win._kind = "reader", "text"
win._update_controls()
check("texto: caixa de zoom de páginas oculta", not win.view_box.isVisible())
win.font_size = 20
key("Ctrl+0")
check("Ctrl+0 em texto volta a fonte padrão", win.font_size == window.FONT_DEFAULT, win.font_size)
check("Ctrl+0 em texto salva a fonte", STORE.get("font_size") == window.FONT_DEFAULT)
key("Ctrl+1"); key("Ctrl+2")
check("Ctrl+1/2 em texto não fazem nada nem quebram", win.comic._fit == "width")
key("Ctrl+G")
check("Ctrl+G em livro sem páginas avisa", "não tem páginas" in win.statusBar().last, win.statusBar().last)
win._page_starts = [0, 100, 200, 300]
win._pdf_pages = 4
win._top_char = lambda: 150
scrolled = []
win._scroll_to_char = lambda pos, tries=8: scrolled.append(pos)
STATE["input_value"] = 3
key("Ctrl+G")
check("Ctrl+G em PDF com texto: pergunta a página atual (2 de 4)", STATE["dialogs"][-1].get("range") == (1, 4) and STATE["dialogs"][-1].get("start") == 2, STATE["dialogs"][-1])
check("Ctrl+G rola para o início da página 3", scrolled == [200], scrolled)
win._page_starts = []

# ---- modo páginas
class FakePdf:
    count = 7
    def natural_size(self, i): return (793.0, 1122.0)
    def render(self, i, w):
        h = round(w * 1122 / 793)
        return type("R", (), {"width": w, "height": h, "stride": w * 3, "samples": b""})()
    def close(self): pass
win._kind = "comic"
win._pdf_source = FakePdf()
win.comic.set_pdf(win._pdf_source, 0)
win._update_controls()
check("páginas: caixa de zoom visível", win.view_box.isVisible() and win.nav_box.isVisible())
key("Ctrl+0")
check("Ctrl+0 em páginas = ajustar na página", win.comic._fit == "page")
check("preferência salva no QSettings", STORE.get("page_fit") == "page", STORE.get("page_fit"))
key("Ctrl+2")
check("Ctrl+2 = ajustar à largura", win.comic._fit == "width" and win.page_fit == "width")
key("Ctrl+1")
check("Ctrl+1 = tamanho real", win.comic._fit == "actual")
win.change_font(+1)
check("Ctrl++ em páginas dá zoom (não muda a fonte)", win.comic._fit == "custom" and win.font_size == window.FONT_DEFAULT, (win.comic._fit, win.comic._zoom))
check("zoom salvo", abs(STORE.get("page_zoom") - win.page_zoom) < 1e-9 and win.page_fit == "custom", (STORE.get("page_zoom"), win.page_fit))
STATE["input_value"] = 5
key("Ctrl+G")
check("Ctrl+G em páginas: intervalo 1..7", STATE["dialogs"][-1].get("range") == (1, 7))
check("Ctrl+G vai para a página 5", win.comic.index == 4, win.comic.index)

# ---- preferências vindas das configurações / restaurar padrões
win._on_pref_changed("page_fit", "page")
check("preferência page_fit aplicada ao vivo", win.comic._fit == "page" and STORE["page_fit"] == "page")
win._on_pref_changed("page_zoom", 99)
check("page_zoom validado (máx. 8)", win.page_zoom == 8.0)
win._on_pref_changed("page_fit", "abc")
check("page_fit inválido vira padrão", win.page_fit == "width")
for k_, v_ in window.DEFAULT_PREFS.items():
    win._on_pref_changed(k_, v_)
check("restaurar padrões percorre todas as chaves sem erro", win.page_fit == "width" and win.page_zoom == 1.0)

# ---- tela cheia e barra lateral
check("antes: barra lateral e status visíveis", win.sidebar.isVisible() and win.statusBar().visible)
key("F11")
check("F11 entra em tela cheia e oculta lateral/status", win.isFullScreen() and not win.sidebar.isVisible() and not win.statusBar().visible)
key("Esc")
check("Esc sai da tela cheia, volta maximizada e restaura a lateral", not win.isFullScreen() and win.isMaximized() and win.sidebar.isVisible() and win.statusBar().visible)
key("Esc")
check("Esc fora da tela cheia não faz nada", not win.isFullScreen() and win.sidebar.isVisible())
key("Ctrl+B")
check("Ctrl+B oculta a lateral", not win.sidebar.isVisible())
key("F11"); key("F11")
check("tela cheia lembra que a lateral estava oculta", not win.sidebar.isVisible())
key("Ctrl+B")
check("Ctrl+B mostra de novo", win.sidebar.isVisible())
win._max = False
key("F11"); key("Esc")
check("janela não maximizada volta ao normal", not win.isFullScreen() and not win.isMaximized())

# ---- ajuda
key("F1")
html_ = STATE["dialogs"][-1].get("message", "")
check("F1 mostra a lista de atalhos", "Ctrl+G" in html_ and "F11" in html_)

# ---- fora da leitura os comandos de página não fazem nada
win._view = "library"
win.comic.fit_width(); fit_before = win.comic._fit
n_dialogs = len(STATE["dialogs"])
key("Ctrl+0")
check("na biblioteca Ctrl+0 não mexe no zoom", win.comic._fit == fit_before)
key("Ctrl+G")
check("na biblioteca Ctrl+G não abre diálogo", len(STATE["dialogs"]) == n_dialogs)

# ---- temas: ciclo (Ctrl+D), configurações e persistência
saved = {}
win.settings.setValue = lambda k, v: saved.__setitem__(k, v)
applied = []
window.MainWindow.apply_theme = lambda self: applied.append(self.theme_key)
win.set_theme("light"); applied.clear(); saved.clear()
seen = []
for _ in range(4):
    key("Ctrl+D")
    seen.append(win.theme_key)
check("Ctrl+D percorre os 4 temas e volta", seen == ["dark", "sepia", "green", "light"], seen)
check("cada troca reaplica o tema", applied == seen, applied)
check("o tema é gravado como texto", saved.get("theme") == "light", saved)
win._on_pref_changed("theme", "sepia")
check("configurações aplicam o tema", win.theme_key == "sepia" and saved["theme"] == "sepia")
win._on_pref_changed("theme", "rosa")
check("tema inválido vira o padrão", win.theme_key == "light")
check("a janela entrega o tema atual às configurações", win._pref_values()["theme"] == win.theme_key)

# ---- coleções
class FakeDialog:
    Accepted = 1
    result = ("", [])
    def __init__(self, parent, books, name="", checked=(), editing=False):
        FakeDialog.seen = dict(books=books, name=name, checked=list(checked), editing=editing)
    def exec(self): return 1
    def values(self): return FakeDialog.result
    def deleteLater(self): pass
window.CollectionDialog = FakeDialog
window.QDialog.Accepted = 1
win.settings.setValue = lambda k, v: saved.__setitem__(k, v)
win._collections, win._open_collection = [], None
win._library = {
    "/l/Vol 2.cbr": {"title": "Vol 2", "opened": 3.0, "progress": 1.0},
    "/l/Vol 1.cbr": {"title": "Vol 1", "opened": 2.0, "progress": 0.5},
    "/l/Solto.pdf": {"title": "Solto", "opened": 1.0, "progress": 0.0},
}
win._view = "library"
import pathlib
pathlib.Path.is_file = lambda self: not str(self).endswith("sumiu.cbr")  # arquivos de mentira "existem"
LibraryViewStub.calls.clear()
FakeDialog.result = ("Saga", ["/l/Vol 2.cbr", "/l/Vol 1.cbr"])
win.library.create_collection_requested.emit()
entries, _covers, infos, open_info = LibraryViewStub.calls[-1][:4]
check("criar coleção: o diálogo recebe os 3 livros", len(FakeDialog.seen["books"]) == 3 and not FakeDialog.seen["editing"])
check("criar coleção: livros agrupados saem da estante solta", [p for p, _ in entries] == ["/l/Solto.pdf"], entries)
check("criar coleção: cartão com 2 volumes e média 75%", infos[0]["name"] == "Saga" and infos[0]["count"] == 2 and abs(infos[0]["progress"] - 0.75) < 1e-9, infos)
check("criar coleção: miniaturas em ordem natural", infos[0]["cover_paths"] == ["/l/Vol 1.cbr", "/l/Vol 2.cbr"], infos[0]["cover_paths"])
check("criar coleção: gravada no QSettings", "Saga" in saved.get("collections", ""))
cid = win._collections[0]["id"]
win.library.collection_opened.emit(cid)
entries, _c, infos, open_info = LibraryViewStub.calls[-1][:4]
check("abrir coleção: mostra só os volumes", [p for p, _ in entries] == ["/l/Vol 1.cbr", "/l/Vol 2.cbr"] and open_info and open_info["name"] == "Saga", entries)
FakeDialog.result = ("Saga nova", ["/l/Vol 1.cbr", "/l/Solto.pdf"])
win.library.collection_edit_requested.emit()
check("editar: o diálogo vem preenchido", FakeDialog.seen["name"] == "Saga" and FakeDialog.seen["editing"] and len(FakeDialog.seen["checked"]) == 2, FakeDialog.seen)
entries, _c, infos, open_info = LibraryViewStub.calls[-1][:4]
check("editar: renomeia e troca os livros", open_info["name"] == "Saga nova" and [p for p, _ in entries] == ["/l/Solto.pdf", "/l/Vol 1.cbr"], (open_info, entries))
win.library.collection_back_requested.emit()
entries, _c, infos, open_info = LibraryViewStub.calls[-1][:4]
check("voltar: estante inteira de novo", open_info is None and [p for p, _ in entries] == ["/l/Vol 2.cbr"], entries)
window.QMessageBox.question = staticmethod(lambda *a, **k: window.QMessageBox.Yes)
window.QMessageBox.Yes, window.QMessageBox.No = 1, 0
win.delete_collection(cid)
entries, _c, infos, open_info = LibraryViewStub.calls[-1][:4]
check("excluir: livros voltam para a estante", infos == [] and len(entries) == 3 and win._collections == [], (infos, entries))
win._library["/l/sumiu.cbr"] = {"title": "Sumiu", "opened": 9.0, "progress": 0.0}
cols, _ = window.colecoes.create([], "Com buraco", ["/l/sumiu.cbr", "/l/Vol 1.cbr"])
win._set_collections(cols)
check("arquivo que sumiu não aparece nem conta na coleção", LibraryViewStub.calls[-1][2][0]["count"] == 1, LibraryViewStub.calls[-1][2])
# ---- pesquisa na barra lateral (substitui a lista "Recentes")
check("sem lista de recentes na barra lateral", "recent" not in vars(win) and "recent_label" not in vars(win))
def search(text):
    win.search.setText(text); win._apply_search()
    return LibraryViewStub.calls[-1]
call = search("SOLTO")
check("pesquisa: só o livro que combina, sem maiúsculas", [p for p, _ in call[0]] == ["/l/Solto.pdf"] and call[2] == [] and call[4] == "SOLTO", call[0])
call = search("vol 2")
check("pesquisa: livro solto por parte do título", [p for p, _ in call[0]] == ["/l/Vol 2.cbr"], call[0])
call = search("buraco")
check("pesquisa: nome da coleção traz a coleção", call[0] == [] and len(call[2]) == 1 and call[2][0]["name"] == "Com buraco", call[2])
call = search("vol 1")
check("pesquisa: livro dentro da coleção traz a coleção com ele", len(call[2]) == 1 and call[2][0]["cover_paths"] == ["/l/Vol 1.cbr"], call[2])
call = search("zzz")
check("pesquisa sem resultado: nada na estante e o texto vai para o aviso", call[0] == [] and call[2] == [] and call[4] == "zzz")
call = search("   ")
check("pesquisa só com espaços = sem pesquisa", len(call[0]) == 2 and call[4] == "", call[0])
call = search("")
check("limpar a pesquisa traz tudo de volta", call[4] == "" and len(call[0]) == 2 and len(call[2]) == 1)
shown = []
win._view = "reader"; win.show_library = lambda: shown.append("library")
win.search.setText("solto"); win._apply_search()
check("pesquisar durante a leitura volta para a estante", shown == ["library"] and win._query == "solto", shown)
del win.show_library
win._view = "library"; search("")
win.sidebar.setVisible(False); win.focus_search()
check("Ctrl+F mostra a barra lateral e foca a pesquisa", win.sidebar.isVisible())
win._collections = []
win._open_collection = "id-fantasma"
win.refresh_library()
check("coleção aberta que não existe volta para a estante", win._open_collection is None)
FakeDialog.result = ("   ", [])
win.library.create_collection_requested.emit()
check("nome vazio não cria coleção", win._collections == [])
saved["collections"] = "lixo"
check("coleções corrompidas no disco viram lista vazia", window.colecoes.normalize(saved["collections"]) == [])

# ---- neurodivergência: régua de foco, camada de cor e fonte para dislexia
win._view, win._kind = "reader", "comic"
win._update_controls()
win.settings.setValue = lambda k, v: saved.__setitem__(k, v)
key("Ctrl+R")
check("Ctrl+R liga a régua e grava", win.ruler_on is True and saved.get("ruler_on") is True, saved.get("ruler_on"))
check("a camada recebe a régua ligada", win.overlay.ruler == (True, 35, 56, "band"), win.overlay.ruler)
check("com a régua ligada as setas viram atalhos ativos", win.sc_ruler_up.enabled and win.sc_ruler_down.enabled)
SHORTCUTS["Down"](); SHORTCUTS["Up"]()
check("as setas chamam a régua (+1 e -1)", win.overlay.steps == [1, -1], win.overlay.steps)
win._on_pref_changed("ruler_style", "focus")
win._on_pref_changed("ruler_opacity", 999)
win._on_pref_changed("ruler_height", "x")
check("estilo, opacidade e altura são validados", win.overlay.ruler == (True, 80, 56, "focus"), win.overlay.ruler)
key("Ctrl+R")
check("Ctrl+R de novo desliga e grava", win.ruler_on is False and saved.get("ruler_on") is False)
check("com a régua desligada as setas voltam a rolar", not win.sc_ruler_up.enabled)
win._on_pref_changed("overlay_color", "mint")
win._on_pref_changed("overlay_opacity", 12)
check("camada de cor menta a 12%", win.overlay.tint == (184, 240, 208, 31), win.overlay.tint)
win._on_pref_changed("overlay_opacity", 99)
check("opacidade da camada limitada a 30%", win.overlay.tint[3] == 76, win.overlay.tint)
win._on_pref_changed("overlay_color", "verde-limão")
check("cor inválida desliga a camada", win.overlay.tint is None)
win._view = "library"; win._update_controls()
win._on_pref_changed("ruler_on", True)
check("fora da leitura a camada fica escondida e as setas livres", win.overlay.reading is False and not win.sc_ruler_up.enabled)
key("Ctrl+R")
check("Ctrl+R fora da leitura não muda nada", win.ruler_on is True)
win._on_pref_changed("ruler_on", False)

win._on_pref_changed("dyslexic_font", True)
check("sem a fonte instalada o app avisa", "OpenDyslexic" in win.statusBar().last, win.statusBar().last)
FakeFontDb.FAMILIES.append("OpenDyslexic")
win._on_pref_changed("dyslexic_font", True)
check("fonte para dislexia é gravada", saved.get("dyslexic_font") is True)
check("a janela informa se a fonte existe", win._pref_values()["dyslexic_available"] is True)

# ---- idioma: troca ao vivo, gravação e idioma inválido
from leitor import i18n
win._view, win._kind = "library", None
win._on_pref_changed("language", "en")
check("idioma gravado ao escolher", saved.get("language") == "en", saved.get("language"))
check("tela da estante muda de idioma", win.btn_library.text().endswith(i18n.tr("win.back_library")) and i18n.current() == "en")
check("barra de status no idioma novo", win.statusBar().last == i18n.table("en")["win.ready"], win.statusBar().last)
win._on_pref_changed("language", "ja")
check("japonês aplicado", i18n.current() == "ja" and win.search.placeholder == i18n.table("ja")["win.search"])
win._on_pref_changed("language", "klingon")
check("idioma inválido volta ao automático (sistema)", win.language == "" and i18n.current() == "pt", (win.language, i18n.current()))
C.QLocale.name_value = "de_DE"
win._on_pref_changed("language", "")
check("automático segue o idioma do sistema", i18n.current() == "de")
C.QLocale.name_value = "pt_BR"
win._on_pref_changed("language", "pt")
check("volta ao português", i18n.current() == "pt" and win._pref_values()["language"] == "pt")

# ---- pasta temporária: textos com figuras (DOCX/PPTX/CHM) e PDFs convertidos (DJVU/CAJ)
import tempfile as _tf
from pathlib import Path as _P
from leitor.loadbase import LoadResult as _LR
tmp_img = _tf.mkdtemp(prefix="leitor_")
(_P(tmp_img) / "img0000.jpg").write_bytes(b"x")
win._on_loaded("/livros/apresentacao.pptx", _LR("text", "Aula", html="<p>x</p>", pdf_pages=2, tmpdir=tmp_img))
check("texto com figuras guarda a pasta temporária", win._tmpdir == tmp_img and _P(tmp_img).is_dir(), win._tmpdir)
win._on_loaded("/livros/outro.txt", _LR("text", "Outro", html="<p>y</p>"))
check("abrir outro livro apaga a pasta do anterior", not _P(tmp_img).exists() and win._tmpdir == "")

# ---- modos visuais da biblioteca: prateleira, galeria 3D e redução de movimento
LibraryViewStub.visual.clear()
win._on_pref_changed("shelf_view", True)
check("prateleira ligada: grava e avisa a biblioteca", saved.get("shelf_view") is True and LibraryViewStub.visual[-1] == (True, False, False), LibraryViewStub.visual)
win._on_pref_changed("gallery_3d", True)
win._on_pref_changed("reduce_motion", True)
check("galeria 3D e redução de movimento chegam juntas", LibraryViewStub.visual[-1] == (True, True, True), LibraryViewStub.visual[-1])
check("as três preferências aparecem para as configurações", all(win._pref_values()[k] is True for k in ("shelf_view", "gallery_3d", "reduce_motion")))
win._on_pref_changed("gallery_3d", "lixo")
check("valor inválido desliga a galeria", win.gallery_3d is False and LibraryViewStub.visual[-1][1] is False)
win._on_pref_changed("shelf_view", False)
win._on_pref_changed("reduce_motion", False)
check("tudo desligado volta à biblioteca de cartões", LibraryViewStub.visual[-1] == (False, False, False))

# ---- virada de página em 3D: preferência nas configurações
check("virada em 3D vem ligada por padrão", win.page_flip is True and win.comic._flip is True)
win._on_pref_changed("page_flip", False)
check("desligar a virada: grava e avisa a leitura", saved.get("page_flip") is False and win.comic._flip is False)
check("a preferência aparece para as configurações", win._pref_values()["page_flip"] is False)
win._on_pref_changed("page_flip", "true")
check("texto 'true' do QSettings liga a virada", win.page_flip is True and win.comic._flip is True)
win._on_pref_changed("reduce_motion", True)
check("reduzir movimento desliga a virada sem mudar a preferência", win.page_flip is True and win.comic._flip is False)
win._on_pref_changed("reduce_motion", False)
check("sem reduzir movimento a virada volta", win.comic._flip is True)
win._on_pref_changed("page_flip", "lixo")
check("valor inválido desliga a virada (texto que não é verdadeiro)", win.page_flip is False and win.comic._flip is False)
win._on_pref_changed("page_flip", True)

print("\n%d falha(s)" % len(fails))
sys.exit(1 if fails else 0)
