"""Janela principal: estado, navegação entre telas, progresso e persistência.
"""
from __future__ import annotations

import bisect
import json
import logging
import shutil
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import QLocale, QPoint, QSettings, QStandardPaths, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QFont, QFontDatabase, QKeySequence, QPixmap, QShortcut, QTextCursor
from PySide6.QtWidgets import (
    QApplication, QDialog, QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
    QMainWindow, QMenu, QMessageBox, QProgressBar, QStackedWidget, QVBoxLayout, QWidget,
)

from .constants import (
    APP_NAME, COVER_EXTS, FONT_DEFAULT, FONT_MAX, FONT_MIN, MAX_LIBRARY, MAX_SAVED_POSITIONS,
    PAGE_RE, supported_filter,
)
from . import busca, colecoes, formats, i18n, neuro, paths, shelf
from .i18n import tr
from .collection_dialog import CollectionDialog
from .covers import cover_key, prune_cover_cache
from .library import BookCard, LibraryView
from .loaders import LoadResult
from .pdfpages import PdfPageSource
from .prefs import DEFAULT_PREFS, font_stack, normalize_pref
from .reading import ComicView, Reader
from .reading_overlay import ReadingOverlay
from .settings_dialog import TAB_ACCESSIBILITY, TAB_GENERAL, SettingsDialog
from .shortcuts import shortcuts_html
from .icons import ICON, with_icon
from .backdrop import BackdropWidget
from .colors import solid
from .palettes import migrate_legacy_theme, next_theme, resolve
from .theme import THEME, build_qss, reader_css
from .widgets import AnimatedButton, ask_yes_no, notify
from .workers import CoverThread, LoaderThread


log = logging.getLogger(__name__)

# preferências de aparência e acessibilidade que só pedem para refazer o tema (ver _on_pref_changed)
APPEARANCE_KEYS = (
    "custom_bg", "custom_text", "custom_accent", "panel_opacity", "bg_image", "bg_dim",
    "colorblind", "colorblind_strength",
)


# preferências de neurodivergência: fonte para dislexia, régua de foco e camada de cor
NEURO_KEYS = (
    "dyslexic_font", "ruler_on", "ruler_style", "ruler_opacity", "ruler_height", "overlay_color", "overlay_opacity",
)


# modos visuais da biblioteca: prateleira de coleções, galeria 3D e redução de movimento
VISUAL_KEYS = ("shelf_view", "gallery_3d", "reduce_motion", "page_flip")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1150, 740)

        # --- preferências e histórico salvos (registro no Windows, ~/.config no Linux)
        self.settings = QSettings("LeitorDeLivros", "Leitor")
        self.language = normalize_pref("language", self.settings.value("language", "", type=str))
        i18n.set_language(self.language or i18n.detect(QLocale.system().name()))   # "" = idioma do sistema
        if self.settings.contains("theme"):
            saved_theme = self.settings.value("theme", "", type=str)
        else:  # até a 0.11 só existia "dark"; converte uma vez
            saved_theme = migrate_legacy_theme(self.settings.value("dark", False, type=bool))
        self.theme_key = normalize_pref("theme", saved_theme)
        for key in APPEARANCE_KEYS:  # cores personalizadas, foto de fundo, opacidade e filtro de daltonismo
            default = DEFAULT_PREFS[key]
            setattr(self, key, normalize_pref(key, self.settings.value(key, default, type=type(default))))
        for key in NEURO_KEYS + VISUAL_KEYS:
            default = DEFAULT_PREFS[key]
            setattr(self, key, normalize_pref(key, self.settings.value(key, default, type=type(default))))
        self._dyslexic_warned = False
        self._load_dyslexic_fonts()
        self.font_size = normalize_pref("font_size", self.settings.value("font_size", FONT_DEFAULT, type=int))
        self.font_family = normalize_pref("font_family", self.settings.value("font_family", "", type=str))
        self.line_spacing = normalize_pref("line_spacing", self.settings.value("line_spacing", DEFAULT_PREFS["line_spacing"], type=int))
        self.text_width = normalize_pref("text_width", self.settings.value("text_width", DEFAULT_PREFS["text_width"], type=int))
        self.justify = normalize_pref("justify", self.settings.value("justify", False, type=bool))
        self.pdf_mode = normalize_pref("pdf_mode", self.settings.value("pdf_mode", "auto", type=str))
        self.page_fit = normalize_pref("page_fit", self.settings.value("page_fit", "width", type=str))
        self.page_zoom = normalize_pref("page_zoom", self.settings.value("page_zoom", 1.0, type=float))
        self._positions: dict = self._load_positions()
        self._library: dict = self._load_library()
        self._collections: list = colecoes.normalize(self.settings.value("collections", "[]", type=str))
        self._open_collection = None       # id da coleção aberta na estante (None = estante inteira)

        # --- pasta das miniaturas (cache)
        base = QStandardPaths.writableLocation(QStandardPaths.CacheLocation)
        if not base:
            base = str(Path(tempfile.gettempdir()) / "leitor_cache")
        self.cover_dir = Path(base) / "covers"

        # --- estado atual
        self._view = "library"             # "library" ou "reader"
        self._html = tr("win.welcome")
        self._current: str | None = None   # caminho do arquivo aberto
        self._title = ""
        self._kind: str | None = None      # "text" ou "comic"
        self._page_starts: list[int] = []  # início de cada página do PDF (posição no texto)
        self._pdf_pages = 0
        self._tmpdir = ""
        self._pdf_source: PdfPageSource | None = None  # PDF aberto como páginas (fechado ao trocar de livro)
        self._loaded_pdf_mode = "auto"                 # modo com que o livro atual foi carregado
        self._was_maximized = False                    # estado da janela antes da tela cheia
        self._sidebar_before_fs = True                 # barra lateral visível antes da tela cheia
        self._frac = 0.0                   # progresso atual (0 a 1)
        self._gen = 0                      # invalida restaurações de posição antigas
        self._restoring = False
        self._thread: LoaderThread | None = None
        self._covers: dict[str, QPixmap] = {}
        self._cover_pending: set[str] = set()
        self._cover_failed: set[str] = set()
        self._cover_threads: list[CoverThread] = []

        self.rerender_timer = QTimer(self)  # várias preferências mudando juntas = uma recomposição só
        self.rerender_timer.setSingleShot(True)
        self.rerender_timer.setInterval(0)
        self.rerender_timer.timeout.connect(self._rerender_text)

        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(700)
        self.save_timer.timeout.connect(self._save_position)

        # --- barra lateral (painel escuro e arredondado)
        side = QFrame(objectName="sidebar")
        self.sidebar = side
        side.setFixedWidth(264)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(18, 22, 18, 18)
        sl.setSpacing(10)

        sl.addWidget(QLabel(APP_NAME, objectName="title"))
        subtitle = QLabel(formats.SIDEBAR_SUMMARY, objectName="muted")
        subtitle.setWordWrap(True)
        sl.addWidget(subtitle)
        sl.addSpacing(8)

        self.btn_library = AnimatedButton()
        self.btn_library.clicked.connect(self.show_library)
        sl.addWidget(self.btn_library)

        sl.addSpacing(10)
        self._query = ""   # o que está na pesquisa da biblioteca
        self.search = QLineEdit()
        self.search.setObjectName("search")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _text: self._search_timer.start())
        self._search_timer = QTimer(self)   # espera uma pausa na digitação antes de refazer a estante
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(150)
        self._search_timer.timeout.connect(self._apply_search)
        sl.addWidget(self.search)
        sl.addStretch(1)

        # zoom e rotação das páginas (só aparece em quadrinhos e PDF em imagem)
        self.view_box = QWidget(objectName="box")
        vb = QVBoxLayout(self.view_box)
        vb.setContentsMargins(0, 0, 0, 0)
        vb.setSpacing(8)
        fit_row = QHBoxLayout()
        fit_row.setSpacing(8)
        self.btn_fit_page = AnimatedButton()
        self.btn_fit_page.clicked.connect(lambda: self.comic.fit_page())
        self.btn_fit_width = AnimatedButton()
        self.btn_fit_width.clicked.connect(lambda: self.comic.fit_width())
        fit_row.addWidget(self.btn_fit_page)
        fit_row.addWidget(self.btn_fit_width)
        vb.addLayout(fit_row)
        tool_row = QHBoxLayout()
        tool_row.setSpacing(8)
        self._tool_buttons: list[tuple[AnimatedButton, str]] = []   # (botão, chave da dica)
        for text, tip_key, action in (
            (ICON["rotate_left"], "win.rotate_left_tip", lambda: self.comic.rotate(-90)),
            (ICON["rotate_right"], "win.rotate_right_tip", lambda: self.comic.rotate(90)),
            (ICON["zoom_out"], "win.zoom_out_tip", lambda: self.comic.zoom_step(-1)),
            (ICON["zoom_in"], "win.zoom_in_tip", lambda: self.comic.zoom_step(+1)),
        ):
            b = AnimatedButton(text)
            self._tool_buttons.append((b, tip_key))
            b.clicked.connect(lambda _=False, a=action: a())
            tool_row.addWidget(b)
        vb.addLayout(tool_row)
        sl.addWidget(self.view_box)

        # navegação de páginas (só aparece em quadrinhos)
        self.nav_box = QWidget(objectName="box")
        nav = QHBoxLayout(self.nav_box)
        nav.setContentsMargins(0, 0, 0, 0)
        nav.setSpacing(8)
        self.btn_prev = AnimatedButton()
        self.btn_next = AnimatedButton()
        for b, delta in ((self.btn_prev, -1), (self.btn_next, +1)):
            b.clicked.connect(lambda _=False, d=delta: self.comic.go_to(self.comic.index + d))
            nav.addWidget(b)
        sl.addWidget(self.nav_box)

        # indicador de progresso da leitura
        self.read_label = QLabel(tr("win.no_book"), objectName="muted")
        self.read_label.setWordWrap(True)
        self.read_bar = QProgressBar(objectName="readbar")
        self.read_bar.setRange(0, 1000)
        self.read_bar.setTextVisible(False)
        self.read_bar.setFixedHeight(6)
        sl.addWidget(self.read_label)
        sl.addWidget(self.read_bar)

        # controles de fonte (só para texto)
        self.font_box = QWidget(objectName="box")
        fb = QVBoxLayout(self.font_box)
        fb.setContentsMargins(0, 0, 0, 0)
        fb.setSpacing(8)
        self.font_label = QLabel(objectName="muted")
        self.font_label.setAlignment(Qt.AlignCenter)
        fb.addWidget(self.font_label)
        font_row = QHBoxLayout()
        font_row.setSpacing(8)
        self.btn_minus = AnimatedButton("A−")
        self.btn_plus = AnimatedButton("A+")
        self.btn_minus.clicked.connect(lambda: self.change_font(-1))
        self.btn_plus.clicked.connect(lambda: self.change_font(+1))
        font_row.addWidget(self.btn_minus)
        font_row.addWidget(self.btn_plus)
        fb.addLayout(font_row)
        sl.addWidget(self.font_box)

        self.btn_ruler = AnimatedButton()
        self.btn_ruler.clicked.connect(self.toggle_ruler)
        sl.addWidget(self.btn_ruler)

        # --- painel principal (cartão arredondado): biblioteca OU leitura
        self.library = LibraryView()
        self.library.set_visual(self.shelf_view, self.gallery_3d, self.reduce_motion)
        self.library.open_requested.connect(self.open_book)
        self.library.menu_requested.connect(self._on_card_menu)
        self.library.browse_requested.connect(self.open_dialog)
        self.library.settings_requested.connect(self.open_settings)
        self.library.accessibility_requested.connect(lambda: self.open_settings(TAB_ACCESSIBILITY))
        self.library.create_collection_requested.connect(self.create_collection)
        self.library.collection_opened.connect(self._enter_collection)
        self.library.collection_back_requested.connect(self._leave_collection)
        self.library.collection_menu_requested.connect(self._on_collection_menu)
        self.library.collection_edit_requested.connect(lambda: self.edit_collection(self._open_collection))
        self.library.collection_delete_requested.connect(lambda: self.delete_collection(self._open_collection))
        self.library.shortcuts_requested.connect(self.show_shortcuts)

        self.reader = Reader(self.text_width)
        self.reader.setFrameShape(QFrame.NoFrame)
        self.reader.setOpenLinks(False)
        self.reader.verticalScrollBar().valueChanged.connect(self._on_scroll)

        self.comic = ComicView(self.page_fit, self.page_zoom)
        self.comic.page_changed.connect(self._on_comic_page)
        self.comic.fit_changed.connect(self._on_fit_changed)
        self._sync_flip()

        self.stack = QStackedWidget()  # texto ou quadrinhos
        self.stack.addWidget(self.reader)
        self.stack.addWidget(self.comic)

        self.view_stack = QStackedWidget()  # biblioteca ou leitura
        self.view_stack.addWidget(self.library)
        self.view_stack.addWidget(self.stack)

        card = QFrame(objectName="card")
        self.card = card
        cl = QVBoxLayout(card)
        cl.setContentsMargins(6, 6, 6, 6)
        cl.addWidget(self.view_stack)

        # camada por cima da leitura: cor fosca e régua de foco
        self.overlay = ReadingOverlay(self.view_stack)
        self.overlay.scroll_requested.connect(self._scroll_reading)

        root = BackdropWidget()
        self.backdrop = root
        lay = QHBoxLayout(root)
        lay.setContentsMargins(12, 12, 12, 4)
        lay.setSpacing(12)
        lay.addWidget(side)
        lay.addWidget(card, 1)
        self.setCentralWidget(root)

        # --- barra de status com indicador de carregamento
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)  # modo "indeterminado"
        self.progress.setFixedWidth(140)
        self.progress.setTextVisible(False)
        self.progress.hide()
        self.statusBar().setSizeGripEnabled(False)
        self.statusBar().addPermanentWidget(self.progress)
        self.statusBar().showMessage(tr("win.ready"))

        # --- atalhos
        # StandardKey usa a convenção de cada sistema (no Mac, Ctrl vira Cmd automaticamente)
        QShortcut(QKeySequence(QKeySequence.StandardKey.Open), self, activated=self.open_dialog)
        QShortcut(QKeySequence("Ctrl+L"), self, activated=self.show_library)
        QShortcut(QKeySequence("Ctrl+D"), self, activated=self.cycle_theme)
        QShortcut(QKeySequence("Ctrl+,"), self, activated=self.open_settings)
        QShortcut(QKeySequence("Ctrl+0"), self, activated=self._reset_zoom)
        QShortcut(QKeySequence("Ctrl+1"), self, activated=lambda: self._page_cmd("actual_size"))
        QShortcut(QKeySequence("Ctrl+2"), self, activated=lambda: self._page_cmd("fit_width"))
        QShortcut(QKeySequence("Ctrl+G"), self, activated=self.goto_page)
        QShortcut(QKeySequence("Ctrl+B"), self, activated=self.toggle_sidebar)
        QShortcut(QKeySequence("Ctrl+F"), self, activated=self.focus_search)
        QShortcut(QKeySequence("Ctrl+R"), self, activated=self.toggle_ruler)
        # com a régua ligada, ↑ ↓ movem a régua (e só então rolam a página, nas bordas)
        self.sc_ruler_up = QShortcut(QKeySequence("Up"), self, activated=lambda: self.overlay.step(-1))
        self.sc_ruler_down = QShortcut(QKeySequence("Down"), self, activated=lambda: self.overlay.step(+1))
        self.sc_ruler_up.setEnabled(False)
        self.sc_ruler_down.setEnabled(False)
        QShortcut(QKeySequence("F11"), self, activated=self.toggle_fullscreen)
        QShortcut(QKeySequence("Esc"), self, activated=self.exit_fullscreen)
        QShortcut(QKeySequence("F1"), self, activated=self.show_shortcuts)
        QShortcut(QKeySequence(QKeySequence.StandardKey.ZoomIn), self, activated=lambda: self.change_font(+1))
        QShortcut(QKeySequence("Ctrl+="), self, activated=lambda: self.change_font(+1))
        QShortcut(QKeySequence(QKeySequence.StandardKey.ZoomOut), self, activated=lambda: self.change_font(-1))

        self._apply_font()
        self.apply_theme()
        self._retext()
        self.view_stack.setCurrentWidget(self.library)  # o app sempre abre na estante
        self._update_controls()
        QTimer.singleShot(0, self._startup)

    # ---- dados salvos
    def _load_positions(self) -> dict:
        try:
            data = json.loads(self.settings.value("positions", "{}", type=str))
            return data if isinstance(data, dict) else {}
        except (ValueError, TypeError):
            return {}

    def _load_library(self) -> dict:
        lib: dict = {}
        try:
            data = json.loads(self.settings.value("library", "{}", type=str))
        except (ValueError, TypeError):
            data = {}
        if isinstance(data, dict):
            for path, v in data.items():
                try:
                    lib[path] = {
                        "title": str(v.get("title") or Path(path).stem),
                        "opened": float(v.get("opened", 0)),
                        "progress": float(v.get("progress", 0)),
                    }
                except (AttributeError, TypeError, ValueError):
                    continue
        if not lib:  # primeira vez: aproveita o histórico de leitura que já existia
            for i, path in enumerate(self._positions):
                lib[path] = {"title": Path(path).stem, "opened": float(i), "progress": 0.0}
        return lib

    def _save_library(self):
        self.settings.setValue("library", json.dumps(self._library))

    def _remember(self, path: str, title: str):
        old = self._library.pop(path, {})
        self._library[path] = {
            "title": title,
            "opened": time.time(),
            "progress": float(old.get("progress", 0.0)),
        }
        while len(self._library) > MAX_LIBRARY:
            oldest = min(self._library, key=lambda k: self._library[k].get("opened", 0))
            del self._library[oldest]
        self._save_library()

    def _save_position(self):
        if not self._current or self._restoring or self._kind is None:
            return
        pos = self.comic.index if self._kind == "comic" else self._top_char()
        self._positions.pop(self._current, None)  # reinsere no fim = mais recente
        self._positions[self._current] = {"kind": self._kind, "pos": int(pos)}
        while len(self._positions) > MAX_SAVED_POSITIONS:
            self._positions.pop(next(iter(self._positions)))
        self.settings.setValue("positions", json.dumps(self._positions))
        entry = self._library.get(self._current)
        if entry is not None:
            entry["progress"] = round(self._frac, 4)
            self._save_library()

    # ---- livros da biblioteca (mais recentes primeiro)
    def _recent_paths(self) -> list[str]:
        items = sorted(self._library.items(), key=lambda kv: kv[1].get("opened", 0), reverse=True)
        return [p for p, _ in items if Path(p).is_file()]

    # ---- pesquisa na barra lateral
    def _apply_search(self):
        """Filtra a estante com o que foi digitado; se estiver lendo, volta para a estante para mostrar os resultados."""
        self._query = self.search.text().strip()
        if self._view != "library":
            self.show_library()   # já refaz a estante
        else:
            self.refresh_library()

    def focus_search(self):
        if not self.sidebar.isVisible():
            self.sidebar.setVisible(True)
        self.search.setFocus()
        self.search.selectAll()

    # ---- estante
    def _startup(self):
        """Faxina do cache de capas (livros removidos/alterados) e primeira exibição da estante."""
        keys = set()
        for path in self._recent_paths():
            try:
                keys.add(cover_key(path))
            except OSError:
                pass
        prune_cover_cache(self.cover_dir, keys)
        self.refresh_library()

    def refresh_library(self):
        recent = self._recent_paths()  # só arquivos que ainda existem
        present = {p: self._library[p] for p in recent}
        query = self._query if busca.terms(self._query) else ""
        hits = busca.filter_library(present, query)   # sem pesquisa, são todos
        open_col = colecoes.find(self._collections, self._open_collection)
        if self._open_collection is not None and open_col is None:
            self._open_collection = None  # a coleção aberta foi apagada
        if open_col is not None:
            shown = colecoes.members(open_col, hits)
        else:
            shown = colecoes.loose([p for p in recent if p in hits], self._collections)
        entries = [(p, self._library[p]) for p in shown]
        collection_infos = []
        for col in self._collections:
            pool = present   # com pesquisa: a coleção cujo nome combina aparece inteira; as outras só com os livros que combinam
            if query and open_col is None:
                if not busca.matches(query, col["name"]):
                    pool = hits
                if not colecoes.members(col, pool):
                    continue
            ms = colecoes.members(col, pool)
            collection_infos.append({
                "id": col["id"], "name": col["name"], "count": len(ms),
                "progress": colecoes.progress(col, pool), "cover_paths": ms[:3],
                "books": [{"path": p, "title": pool[p].get("title") or Path(p).stem,
                           "progress": float(pool[p].get("progress", 0.0))} for p in ms[:shelf.MAX_BOOKS]],
            })
        open_info = None
        if open_col is not None:
            open_info = next(i for i in collection_infos if i["id"] == open_col["id"])
        # capas: de tudo que aparece em algum cartão (livros soltos e miniaturas das coleções)
        if self.shelf_view:   # na prateleira todos os volumes aparecem (lombada e capa)
            from_collections = [b["path"] for i in collection_infos for b in i["books"]]
        else:
            from_collections = [p for i in collection_infos for p in i["cover_paths"]]
        needed = list(dict.fromkeys(shown + from_collections))
        jobs = []
        for path in needed:
            if path in self._covers or path in self._cover_pending or path in self._cover_failed:
                continue
            if Path(path).suffix.lower() not in COVER_EXTS:
                continue  # TXT/MD/RTF usam a capa gerada
            try:
                key = cover_key(path)
            except OSError:
                continue
            thumb = self.cover_dir / f"{key}.jpg"
            if thumb.is_file():
                pix = QPixmap(str(thumb))
                if not pix.isNull():
                    self._covers[path] = pix
                    continue
            if (self.cover_dir / f"{key}.none").exists():
                continue
            jobs.append((path, key))
            self._cover_pending.add(path)

        self.library.set_entries(entries, self._covers, collection_infos, open_info, query)
        if jobs:
            worker = CoverThread(jobs, str(self.cover_dir), self)
            worker.ready.connect(self._on_cover_ready)
            worker.finished.connect(lambda w=worker: self._on_cover_thread_done(w))
            self._cover_threads.append(worker)
            worker.start()

    def _on_cover_ready(self, path: str, thumb: str):
        self._cover_pending.discard(path)
        pix = QPixmap(thumb) if thumb else QPixmap()
        if pix.isNull():
            self._cover_failed.add(path)
            return
        self._covers[path] = pix
        self.library.update_cover(path, pix)

    def _on_cover_thread_done(self, worker: CoverThread):
        if worker in self._cover_threads:
            self._cover_threads.remove(worker)
        worker.deleteLater()

    def _on_card_menu(self, path: str, global_pos: QPoint):
        menu = QMenu(self)
        act_open = menu.addAction(tr("menu.open"))
        menu.addSeparator()
        add_actions = {}
        current = colecoes.collection_of(self._collections, path)
        sub_menu = menu.addMenu(f"{ICON['collection']}  {tr('menu.add_to_collection')}")
        for col in self._collections:
            if current is None or col["id"] != current["id"]:
                add_actions[sub_menu.addAction(col["name"])] = col["id"]
        if add_actions:
            sub_menu.addSeparator()
        act_new = sub_menu.addAction(tr("menu.new_collection"))
        act_out = menu.addAction(tr("menu.remove_from_collection")) if current is not None else None
        menu.addSeparator()
        act_remove = menu.addAction(tr("menu.remove_from_library"))
        chosen = menu.exec(global_pos)
        if chosen is act_open:
            self.open_book(path)
        elif chosen in add_actions:
            self._set_collections(colecoes.add_book(self._collections, add_actions[chosen], path))
        elif chosen is act_new:
            self.create_collection(preselect=[path])
        elif act_out is not None and chosen is act_out:
            self._set_collections(colecoes.remove_book(self._collections, path))
        elif chosen is act_remove:
            title = self._library.get(path, {}).get("title", Path(path).stem)
            if not ask_yes_no(self, tr("dlg.remove_title"), tr("dlg.remove_text", title=title)):
                return
            self._library.pop(path, None)  # só esquece o livro; o arquivo não é apagado
            self._collections = colecoes.remove_book(self._collections, path)
            self.settings.setValue("collections", colecoes.dumps(self._collections))
            self._save_library()
            self.refresh_library()

    # ---- coleções
    def _set_collections(self, cols: list):
        self._collections = cols
        self.settings.setValue("collections", colecoes.dumps(cols))
        self.refresh_library()

    def _book_choices(self) -> list[tuple[str, str]]:
        return [(p, str(e.get("title") or Path(p).stem)) for p, e in self._library.items()]

    def create_collection(self, preselect=()):
        if self._view != "library":
            self.show_library()
        if not self._library:
            notify(self, "info", tr("col.create_title"), tr("dlg.need_book_text"))
            return
        dialog = CollectionDialog(self, self._book_choices(), checked=preselect)
        accepted = dialog.exec() == QDialog.Accepted
        name, paths = dialog.values()
        dialog.deleteLater()
        name = colecoes.clean_name(name)
        if accepted and name:
            cols, _cid = colecoes.create(self._collections, name, paths)
            self._set_collections(cols)

    def edit_collection(self, cid):
        col = colecoes.find(self._collections, cid)
        if col is None:
            return
        dialog = CollectionDialog(self, self._book_choices(), name=col["name"], checked=col["books"], editing=True)
        accepted = dialog.exec() == QDialog.Accepted
        name, paths = dialog.values()
        dialog.deleteLater()
        name = colecoes.clean_name(name)
        if accepted and name:
            self._set_collections(colecoes.update(self._collections, cid, name=name, paths=paths))

    def delete_collection(self, cid):
        col = colecoes.find(self._collections, cid)
        if col is None:
            return
        if ask_yes_no(self, tr("dlg.delete_collection_title"), tr("dlg.delete_collection_text", name=col["name"])):
            if self._open_collection == cid:
                self._open_collection = None
            self._set_collections(colecoes.delete(self._collections, cid))

    def _enter_collection(self, cid: str):
        self._open_collection = cid
        self.refresh_library()

    def _leave_collection(self):
        self._open_collection = None
        self.refresh_library()

    def _on_collection_menu(self, cid: str, global_pos: QPoint):
        menu = QMenu(self)
        act_open = menu.addAction(tr("menu.open"))
        act_edit = menu.addAction(f"{ICON['edit']}  {tr('menu.edit_collection')}")
        act_delete = menu.addAction(f"{ICON['delete']}  {tr('menu.delete_collection')}")
        chosen = menu.exec(global_pos)
        if chosen is act_open:
            self._enter_collection(cid)
        elif chosen is act_edit:
            self.edit_collection(cid)
        elif chosen is act_delete:
            self.delete_collection(cid)

    # ---- idioma
    def _apply_language(self):
        """Troca o idioma da interface na hora (a janela de configurações se refaz sozinha)."""
        i18n.set_language(self.language or i18n.detect(QLocale.system().name()))
        self._retext()
        self.library.retranslate()
        self.statusBar().showMessage(tr("win.ready"))

    def _retext(self):
        """Refaz os textos da janela principal no idioma ativo (os da estante ficam em LibraryView.retranslate)."""
        self.btn_library.setText(with_icon("library", tr("win.back_library")))
        self.search.setPlaceholderText(tr("win.search"))
        self.search.setToolTip(tr("win.search_tip"))
        self.btn_fit_page.setText(with_icon("fit_page", tr("win.fit_page")))
        self.btn_fit_page.setToolTip(tr("win.fit_page_tip"))
        self.btn_fit_width.setText(with_icon("fit_width", tr("win.fit_width")))
        self.btn_fit_width.setToolTip(tr("win.fit_width_tip"))
        for button, tip_key in self._tool_buttons:
            button.setToolTip(tr(tip_key))
        self.btn_prev.setText(with_icon("prev", tr("win.prev")))
        self.btn_next.setText(f"{tr('win.next')}  {ICON['next']}")
        self.btn_ruler.setToolTip(tr("win.ruler_tip"))
        if self._current is None:
            self._html = tr("win.welcome")   # ainda sem livro: o texto de boas-vindas acompanha o idioma
        self._sync_neuro()                   # texto do botão da régua
        self._apply_font()                   # "Fonte: 13 pt"
        self._refresh_progress()

    def _refresh_progress(self):
        """Refaz o texto do progresso de leitura (ex.: "Página 3 de 10 · 30% lido") no idioma ativo."""
        if self._current is None or self._kind is None:
            self.read_label.setText(tr("win.no_book"))
        elif self._kind == "comic":
            total = self.comic.total
            if total > 0:
                self.read_label.setText(self._comic_progress_text(self.comic.index, total))
        else:
            self._update_text_progress()

    @staticmethod
    def _comic_progress_text(index: int, total: int) -> str:
        return tr("win.progress_page", page=index + 1, total=total, pct=round((index + 1) / total * 100))

    # ---- troca de telas
    def show_library(self):
        self.save_timer.stop()
        self._save_position()  # guarda onde parou e o progresso mostrado na estante
        self._view = "library"
        self.view_stack.setCurrentWidget(self.library)
        self._update_controls()
        self.setWindowTitle(APP_NAME)
        self.refresh_library()

    def show_reader(self):
        self._view = "reader"
        self.view_stack.setCurrentWidget(self.stack)
        self._update_controls()
        if self._title:
            self.setWindowTitle(f"{self._title} — {APP_NAME}")

    def _update_controls(self):
        reading = self._view == "reader"
        comic = reading and self._kind == "comic"
        self.btn_library.setVisible(reading)
        self.view_box.setVisible(comic)
        self.nav_box.setVisible(comic)
        self.font_box.setVisible(reading and not comic)
        self.btn_ruler.setVisible(reading)
        self._sync_neuro()
        self.read_label.setVisible(reading)
        self.read_bar.setVisible(reading)
        # na leitura o painel central é sempre opaco; na biblioteca ele respeita a transparência escolhida
        self.card.setProperty("reading", "true" if reading else "false")
        style = self.card.style()
        style.unpolish(self.card)
        style.polish(self.card)

    # ---- tema
    def _custom_colors(self) -> dict:
        return {"bg": self.custom_bg, "text": self.custom_text, "accent": self.custom_accent}

    def apply_theme(self):
        colors = resolve(self.theme_key, self._custom_colors(), self.panel_opacity,
                         self.colorblind, self.colorblind_strength)
        THEME["c"] = colors
        QApplication.instance().setStyleSheet(build_qss(colors))
        photo_ok = self.backdrop.set_backdrop(solid(colors["window"]), self.bg_image, self.bg_dim)
        if self.bg_image and not photo_ok:  # arquivo apagado ou movido: esquece a foto
            self.bg_image = ""
            self.settings.setValue("bg_image", "")
            self.statusBar().showMessage(tr("win.photo_missing"), 6000)
        self.comic.set_color_filter(self.colorblind, self.colorblind_strength)
        self._sync_flip()   # o fundo atrás da página que vira acompanha o tema
        for widget in self.findChildren(AnimatedButton) + self.findChildren(BookCard):
            widget.update()
        self.library.restyle()   # prateleira e galeria 3D também desenham à mão
        if self._kind != "comic":
            self._render()  # em quadrinhos o estilo do texto é aplicado só na próxima abertura
        self._apply_font()  # garante a fonte após o stylesheet ser reaplicado

    def set_theme(self, key: str):
        key = normalize_pref("theme", key)
        if key == self.theme_key:
            return
        self.theme_key = key
        self.settings.setValue("theme", key)
        self.apply_theme()

    def cycle_theme(self):
        self.set_theme(next_theme(self.theme_key))

    # ---- configurações (botão ⚙)
    def _sync_flip(self):
        """Virada de página em 3D: ligada só se a preferência está ligada e "reduzir movimento" desligado."""
        self.comic.set_flip(self.page_flip and not self.reduce_motion, solid(THEME.get("c", {}).get("window", "#1c1c1e")))

    def _pref_values(self) -> dict:
        return {
            "theme": self.theme_key, "font_size": self.font_size, "font_family": self.font_family,
            "line_spacing": self.line_spacing, "text_width": self.text_width, "justify": self.justify,
            "pdf_mode": self.pdf_mode,
            **{key: getattr(self, key) for key in APPEARANCE_KEYS},
            **{key: getattr(self, key) for key in NEURO_KEYS + VISUAL_KEYS},
            "language": self.language or i18n.current(),
            "dyslexic_available": neuro.has_dyslexic(QFontDatabase.families()),
        }

    def open_settings(self, tab: str = TAB_GENERAL):
        dialog = SettingsDialog(self, self._pref_values(), tab)
        dialog.changed.connect(self._on_pref_changed)
        dialog.clear_cache_requested.connect(self._clear_cover_cache)
        dialog.open_cache_requested.connect(self._open_cache_folder)
        dialog.open_fonts_requested.connect(self._open_fonts_folder)
        dialog.exec()
        dialog.deleteLater()

    def _on_pref_changed(self, key: str, value):
        if key not in DEFAULT_PREFS:
            return
        value = normalize_pref(key, value)
        if key == "theme":
            self.set_theme(value)
            return
        setattr(self, key, value)
        self.settings.setValue(key, value)
        if key in ("font_size", "font_family"):
            self._apply_font()
            if self._kind == "text":
                self._update_text_progress()
        elif key in APPEARANCE_KEYS:
            self.apply_theme()  # refaz cores, foto de fundo e filtro de daltonismo
        elif key == "dyslexic_font":
            self._dyslexic_warned = False
            self._apply_font()
        elif key in NEURO_KEYS:
            self._sync_neuro()
        elif key in VISUAL_KEYS:
            self.library.set_visual(self.shelf_view, self.gallery_3d, self.reduce_motion)
            self._sync_flip()
        elif key == "language":
            self._apply_language()
        elif key == "pdf_mode":
            pass  # vale na próxima vez que um PDF for aberto
        elif key in ("page_fit", "page_zoom"):
            self.comic.set_fit(self.page_fit, self.page_zoom)
        elif key == "text_width":
            self.reader.set_text_width(value)
        else:  # espaçamento e justificado mudam o estilo do documento: recompõe o texto
            self.rerender_timer.start()

    def _rerender_text(self):
        if self._kind != "comic":
            self._render()  # mantém a posição de leitura

    def _clear_cover_cache(self):
        removed = prune_cover_cache(self.cover_dir, set())
        self._covers.clear()
        self._cover_failed.clear()
        self.statusBar().showMessage(tr("win.cache_cleared", n=removed))
        self.refresh_library()

    # ---- neurodivergência: fonte para dislexia, régua de foco e camada de cor
    def _fonts_dir(self) -> Path:
        return neuro.font_dirs(paths.candidate_dirs())[0]

    def _load_dyslexic_fonts(self):
        """Registra os arquivos OpenDyslexic de assets/fonts (se houver). A fonte instalada no sistema também vale."""
        for path in neuro.find_font_files(neuro.font_dirs(paths.candidate_dirs())):
            if QFontDatabase.addApplicationFont(str(path)) < 0:
                log.warning("Não foi possível carregar a fonte %s", path)

    def _open_fonts_folder(self):
        folder = self._fonts_dir()
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def _sync_neuro(self):
        """Aplica régua, cor fosca e botão conforme as preferências e a tela atual."""
        reading = self._view == "reader"
        self.overlay.set_tint(neuro.overlay_rgba(self.overlay_color, self.overlay_opacity))
        self.overlay.set_ruler(self.ruler_on, self.ruler_opacity, self.ruler_height, self.ruler_style)
        self.overlay.set_reading(reading)
        for shortcut in (self.sc_ruler_up, self.sc_ruler_down):
            shortcut.setEnabled(self.ruler_on and reading)
        self.btn_ruler.setText(with_icon("ruler", tr("win.ruler_button_on" if self.ruler_on else "win.ruler_button_off")))

    def toggle_ruler(self):
        if self._view != "reader":
            return
        self._on_pref_changed("ruler_on", not self.ruler_on)
        self.statusBar().showMessage(tr("win.ruler_status_on" if self.ruler_on else "win.ruler_status_off"), 2500)

    def _scroll_reading(self, delta: int):
        view = self.comic if self._kind == "comic" else self.reader
        bar = view.verticalScrollBar()
        bar.setValue(bar.value() + delta)

    def _open_cache_folder(self):
        try:
            self.cover_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.cover_dir)))

    # ---- atalhos de leitura (estilo SumatraPDF)
    def _paged(self) -> bool:
        """True quando a leitura atual é em páginas (quadrinhos ou PDF em imagem)."""
        return self._view == "reader" and self._kind == "comic"

    def _page_cmd(self, name: str):
        if self._paged():
            getattr(self.comic, name)()

    def _reset_zoom(self):
        """Ctrl+0: ajusta na página (páginas) ou volta à fonte padrão (texto)."""
        if self._paged():
            self.comic.fit_page()
        elif self._view == "reader" and self._kind == "text":
            self._on_pref_changed("font_size", FONT_DEFAULT)

    def _on_fit_changed(self, fit: str, zoom: float):
        """O usuário mudou o zoom das páginas: lembra para os próximos livros."""
        self.page_fit = normalize_pref("page_fit", fit)
        self.page_zoom = normalize_pref("page_zoom", zoom)
        self.settings.setValue("page_fit", self.page_fit)
        self.settings.setValue("page_zoom", self.page_zoom)

    def goto_page(self):
        """Ctrl+G: ir para uma página (quadrinhos, PDF em imagem e PDF com texto)."""
        if self._view != "reader":
            return
        if self._paged():
            total, current = self.comic.total, self.comic.index + 1
        elif self._kind == "text" and self._page_starts:
            total = len(self._page_starts)
            current = max(1, bisect.bisect_right(self._page_starts, self._top_char()))
        else:
            self.statusBar().showMessage(tr("win.no_pages"))
            return
        if total < 1:
            return
        dialog = QInputDialog(self)
        dialog.setWindowTitle(tr("dlg.goto_title"))
        dialog.setLabelText(tr("dlg.goto_label", total=total))
        dialog.setInputMode(QInputDialog.IntInput)
        dialog.setIntRange(1, total)
        dialog.setIntValue(min(current, total))
        dialog.setOkButtonText(tr("dlg.goto_ok"))
        dialog.setCancelButtonText(tr("common.cancel"))
        if dialog.exec() == QDialog.Accepted:
            number = dialog.intValue()
            if self._paged():
                self.comic.go_to(number - 1)
                self.comic.setFocus()
            else:
                self._scroll_to_char(self._page_starts[number - 1])
                self.reader.setFocus()
        dialog.deleteLater()

    def toggle_sidebar(self):
        self.sidebar.setVisible(not self.sidebar.isVisible())

    def toggle_fullscreen(self):
        if self.isFullScreen():
            self.exit_fullscreen()
            return
        self._was_maximized = self.isMaximized()
        self._sidebar_before_fs = self.sidebar.isVisible()
        self.sidebar.hide()
        self.statusBar().hide()
        self.showFullScreen()

    def exit_fullscreen(self):
        if not self.isFullScreen():
            return
        self.sidebar.setVisible(self._sidebar_before_fs)
        self.statusBar().show()
        if self._was_maximized:
            self.showMaximized()
        else:
            self.showNormal()

    def show_shortcuts(self):
        box = QMessageBox(self)
        box.setWindowTitle(tr("sc.title"))
        box.setTextFormat(Qt.RichText)
        box.setText(shortcuts_html())
        box.addButton(tr("common.close"), QMessageBox.RejectRole)
        box.exec()
        box.deleteLater()

    # ---- fonte
    def _apply_font(self):
        family, found = neuro.effective_family(
            self.font_family, self.dyslexic_font, set(QFontDatabase.families()))
        if self.dyslexic_font and not found and not self._dyslexic_warned:
            self._dyslexic_warned = True
            self.statusBar().showMessage(tr("win.dys_missing"), 9000)
        f = QFont()
        f.setFamilies(font_stack(family))
        f.setPointSize(self.font_size)
        self.reader.setFont(f)
        self.reader.document().setDefaultFont(f)  # atualiza também o texto já carregado
        self.font_label.setText(tr("win.font_label", n=self.font_size))
        self.btn_minus.setEnabled(self.font_size > FONT_MIN)
        self.btn_plus.setEnabled(self.font_size < FONT_MAX)

    def change_font(self, delta: int):
        if self._view != "reader":
            return
        if self._kind == "comic":  # em páginas, Ctrl++ / Ctrl+- dão zoom
            self.comic.zoom_step(delta)
            return
        self.font_size = normalize_pref("font_size", self.font_size + delta)
        self.settings.setValue("font_size", self.font_size)
        self._apply_font()
        if self._kind == "text":
            self._update_text_progress()

    # ---- posição no texto (por caractere: não depende de fonte nem do tamanho da janela)
    def _top_char(self) -> int:
        point = QPoint(self.reader.viewport().width() // 2, 2)
        return self.reader.cursorForPosition(point).position()

    def _render(self, char_pos: int | None = None):
        if char_pos is None:
            char_pos = self._top_char()
        self._gen += 1
        self._restoring = True
        self.reader.document().setDefaultStyleSheet(
            reader_css(THEME["c"], self.line_spacing, self.justify))
        self.reader.setHtml(self._html)
        self._scroll_to_char(char_pos)

    def _scroll_to_char(self, pos: int, tries: int = 8):
        gen = self._gen

        def attempt(left: int):
            if gen != self._gen:
                return  # outra renderização/abertura assumiu
            doc = self.reader.document()
            bar = self.reader.verticalScrollBar()
            target = 0
            if pos > 0:
                cur = QTextCursor(doc)
                cur.setPosition(max(0, min(pos, doc.characterCount() - 1)))
                target = max(0, bar.value() + self.reader.cursorRect(cur).top())
            bar.setValue(target)
            # o Qt calcula o layout de textos longos aos poucos: tenta de novo se foi limitado
            if left > 0 and bar.value() < target - 2:
                QTimer.singleShot(100, lambda: attempt(left - 1))
                return
            self._restoring = False
            if self._kind == "text":
                self._update_text_progress()

        QTimer.singleShot(0, lambda: attempt(tries))

    def _compute_pdf_starts(self) -> list[int]:
        starts = []
        block = self.reader.document().begin()
        while block.isValid():
            text = block.text()
            if text.startswith("— ") and PAGE_RE.match(text):
                starts.append(block.position())
            block = block.next()
        return starts

    # ---- progresso
    def _set_progress(self, text: str, fraction: float):
        self._frac = max(0.0, min(1.0, fraction))
        self.read_label.setText(text)
        self.read_bar.setValue(int(self._frac * 1000))

    def _on_scroll(self, _value: int):
        if self._restoring or self._kind != "text":
            return
        self._update_text_progress()
        self.save_timer.start()

    def _update_text_progress(self):
        bar = self.reader.verticalScrollBar()
        pos = self._top_char()
        total = max(1, self.reader.document().characterCount() - 1)
        frac = pos / total
        if bar.maximum() > 0 and bar.value() >= bar.maximum():
            frac = 1.0
        pct = round(frac * 100)
        if self._page_starts:
            page = max(1, bisect.bisect_right(self._page_starts, pos))
            n = self._pdf_pages or len(self._page_starts)
            self._set_progress(tr("win.progress_page", page=min(page, n), total=n, pct=pct), frac)
        else:
            self._set_progress(tr("win.progress_pct", pct=pct), frac)

    def _on_comic_page(self, index: int, total: int):
        if self._kind != "comic":
            return
        self._set_progress(self._comic_progress_text(index, total), (index + 1) / total)
        self.btn_prev.setEnabled(index > 0)
        self.btn_next.setEnabled(index < total - 1)
        self.save_timer.start()

    # ---- abrir arquivos
    def open_dialog(self):
        start = str(Path(self._current).parent) if self._current else str(Path.home())
        path, _ = QFileDialog.getOpenFileName(self, tr("dlg.open_book"), start, supported_filter())
        if path:
            self.open_book(path)

    def open_book(self, path: str):
        """Abre um livro. Se já é o livro carregado, volta a ele na hora, sem recarregar."""
        busy = self._thread is not None and self._thread.isRunning()
        is_pdf = path.lower().endswith(".pdf")
        mode_changed = is_pdf and self._loaded_pdf_mode != self.pdf_mode  # trocou "texto/páginas" nas configurações
        if path == self._current and self._kind is not None and not busy and not mode_changed:
            self.show_reader()
            return
        self.load(path)

    def load(self, path: str):
        if self._thread is not None and self._thread.isRunning():
            self.statusBar().showMessage(tr("win.wait_loading"))
            return
        self.save_timer.stop()
        self._save_position()  # guarda onde o usuário parou no livro atual
        self.progress.show()
        self.statusBar().showMessage(tr("win.loading", name=Path(path).name))

        self._thread = LoaderThread(path, self, pdf_mode=self.pdf_mode)
        self._thread.loaded.connect(lambda res, p=path: self._on_loaded(p, res))
        self._thread.failed.connect(self._on_failed)
        self._thread.finished.connect(self._on_finished)
        self._thread.start()

    def _on_loaded(self, path: str, res: LoadResult):
        source = None
        if res.kind == "pdfpages":  # o PDF é aberto aqui, na thread da interface (é onde as páginas são desenhadas)
            try:
                source = PdfPageSource(res.pdf_path)
            except Exception as exc:  # noqa: BLE001
                self._on_failed(f"{type(exc).__name__}: {exc}")
                return
        paged = res.kind in ("comic", "pdfpages")  # a interface trata os dois como "páginas"
        self._gen += 1
        gen = self._gen
        saved = self._positions.get(path, {})
        self.comic.clear()
        self._cleanup_tmp()  # também fecha o PDF anterior
        self._pdf_source = source
        self._loaded_pdf_mode = self.pdf_mode
        self._current = path
        self._kind = "comic" if paged else "text"
        self._title = res.title
        self._remember(path, res.title)
        self._frac = self._library[path]["progress"]
        self._restoring = True  # não salva posição até o conteúdo ser aplicado
        self._page_starts = []
        self._pdf_pages = res.pdf_pages
        self._tmpdir = res.tmpdir  # imagens de quadrinhos, PDF convertido (DJVU/CAJ) ou figuras de DOCX/PPTX/CHM
        if paged:
            self.stack.setCurrentWidget(self.comic)
        else:
            self.stack.setCurrentWidget(self.reader)

        self.show_reader()
        self.statusBar().showMessage(tr("win.opened", name=Path(path).name))
        # o conteúdo é aplicado no próximo ciclo, já com a tela de leitura visível e com tamanho correto
        QTimer.singleShot(0, lambda: self._apply_loaded(gen, res, saved))

    def _apply_loaded(self, gen: int, res: LoadResult, saved: dict):
        if gen != self._gen:
            return
        if res.kind in ("comic", "pdfpages"):
            start = saved.get("pos", 0) if saved.get("kind") == "comic" else 0
            self._restoring = False
            if res.kind == "pdfpages":
                self.comic.set_pdf(self._pdf_source, int(start))
            else:
                self.comic.set_pages(res.pages, int(start))
            self.comic.setFocus()
        else:
            self._html = res.html
            start = saved.get("pos", 0) if saved.get("kind") == "text" else 0
            self._render(int(start))
            self._page_starts = self._compute_pdf_starts() if res.pdf_pages else []
            self.reader.setFocus()

    def _on_failed(self, message: str):
        self.statusBar().showMessage(tr("win.open_error"))
        notify(self, "warning", tr("dlg.open_error_title"), message)

    def _on_finished(self):
        self.progress.hide()

    def _cleanup_tmp(self):
        if self._pdf_source is not None:   # primeiro fecha o PDF: no Windows um arquivo aberto não pode ser apagado
            self._pdf_source.close()
            self._pdf_source = None
        if self._tmpdir:
            shutil.rmtree(self._tmpdir, ignore_errors=True)
            self._tmpdir = ""

    def closeEvent(self, event):
        self.save_timer.stop()
        self._save_position()
        self.settings.setValue("theme", self.theme_key)
        self.settings.setValue("font_size", self.font_size)
        self.settings.sync()
        for worker in list(self._cover_threads):
            worker.requestInterruption()
            worker.wait(2000)
        if self._thread is not None and self._thread.isRunning():
            self._thread.requestInterruption()
            self._thread.wait(5000)
        self._cleanup_tmp()
        super().closeEvent(event)
