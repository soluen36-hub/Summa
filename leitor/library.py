"""Estante: cartões de livros e grade.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPoint, QRectF, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import (
    QBrush, QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
)
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from .theme import THEME, mix
from . import colecoes
from .i18n import tr, trn
from .icons import with_icon
from .widgets import AnimatedButton, LinkButton, wrap_two_lines


# --------------------------------------------------------------------------
# Estante (biblioteca)
# --------------------------------------------------------------------------
class BookCard(QWidget):
    """Cartão da estante: capa arredondada, formato, barra de progresso, título e status."""
    clicked = Signal(str)
    menu_requested = Signal(str, QPoint)
    W, H = 172, 314
    PAD = 9
    COVER_H = 232

    def __init__(self, path: str, entry: dict, cover: QPixmap | None):
        super().__init__()
        self.path = path
        self.title = (entry.get("title") or Path(path).stem).replace("_", " ")
        self.progress = float(entry.get("progress", 0.0))
        self.ext = Path(path).suffix.lstrip(".").upper()
        self._cover = cover
        self._t = 0.0
        self._pressed = False
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(170)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)
        self.setFixedSize(self.W, self.H)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(f"{self.title}\n{path}")
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(
            lambda pos: self.menu_requested.emit(self.path, self.mapToGlobal(pos))
        )

    def set_cover(self, pixmap: QPixmap):
        self._cover = pixmap
        self.update()

    def _on_anim(self, value):
        self._t = float(value)
        self.update()

    def _animate_to(self, end: float):
        self._anim.stop()
        self._anim.setStartValue(self._t)
        self._anim.setEndValue(end)
        self._anim.start()

    def enterEvent(self, event):
        self._animate_to(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._animate_to(0.0)
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        self._pressed = event.button() == Qt.LeftButton
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self._pressed and event.button() == Qt.LeftButton \
                and self.rect().contains(event.position().toPoint()):
            self.clicked.emit(self.path)
        self._pressed = False
        super().mouseReleaseEvent(event)

    def _status_text(self) -> str:
        if self.progress >= 0.98:
            return tr("lib.status_done")
        if self.progress <= 0.005:
            return tr("lib.status_new")
        return tr("lib.status_read", pct=round(self.progress * 100))

    def _paint_placeholder(self, p: QPainter, cover: QRectF):
        hue = int(hashlib.md5(self.title.encode("utf-8")).hexdigest()[:6], 16) % 360
        grad = QLinearGradient(cover.topLeft(), cover.bottomRight())
        grad.setColorAt(0.0, QColor.fromHsl(hue, 120, 110))
        grad.setColorAt(1.0, QColor.fromHsl((hue + 30) % 360, 130, 70))
        p.fillRect(cover, QBrush(grad))
        font = QFont(self.font())
        font.setPointSize(24)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor(255, 255, 255, 210))
        p.drawText(cover, Qt.AlignCenter, self.ext)

    def paintEvent(self, _event):
        c = THEME["c"]
        p = QPainter(self)
        p.setRenderHints(
            QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing
        )

        base = mix(c["card"], c["text"], 0.05)
        hover = mix(c["card"], c["text"], 0.12)
        p.setPen(Qt.NoPen)
        p.setBrush(mix(base, hover, self._t))
        p.drawRoundedRect(QRectF(self.rect()), 14, 14)

        # capa (com cantos arredondados e preenchendo o espaço, alinhada ao topo)
        cover = QRectF(self.PAD, self.PAD, self.W - 2 * self.PAD, self.COVER_H)
        clip = QPainterPath()
        clip.addRoundedRect(cover, 10, 10)
        p.save()
        p.setClipPath(clip)
        pm = self._cover
        if pm is not None and not pm.isNull():
            sw, sh = pm.width(), pm.height()
            ratio = cover.width() / cover.height()
            if sw / sh > ratio:
                nw = sh * ratio
                src = QRectF((sw - nw) / 2, 0, nw, sh)
            else:
                src = QRectF(0, 0, sw, sw / ratio)
            p.drawPixmap(cover, pm, src)
        else:
            self._paint_placeholder(p, cover)
        if self.progress > 0.005:
            bar = QRectF(cover.left(), cover.bottom() - 5, cover.width(), 5)
            p.fillRect(bar, QColor(0, 0, 0, 120))
            p.fillRect(
                QRectF(bar.left(), bar.top(), bar.width() * min(1.0, self.progress), bar.height()),
                QColor(c["accent"]),
            )
        p.restore()

        # selo com o formato
        badge_font = QFont(self.font())
        badge_font.setPointSize(8)
        badge_font.setBold(True)
        p.setFont(badge_font)
        width = QFontMetrics(badge_font).horizontalAdvance(self.ext) + 16
        pill = QRectF(cover.left() + 8, cover.top() + 8, width, 20)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 150))
        p.drawRoundedRect(pill, 10, 10)
        p.setPen(QColor("#ffffff"))
        p.drawText(pill, Qt.AlignCenter, self.ext)

        # título (até 2 linhas) e status
        title_font = QFont(self.font())
        title_font.setPointSize(10)
        title_font.setBold(True)
        fm = QFontMetrics(title_font)
        tx, tw, ty = self.PAD + 3, self.W - 2 * self.PAD - 6, cover.bottom() + 10
        line1, line2 = wrap_two_lines(self.title, fm, tw)
        p.setFont(title_font)
        p.setPen(QColor(c["text"]))
        flags = Qt.AlignLeft | Qt.AlignVCenter
        p.drawText(QRectF(tx, ty, tw, fm.height()), flags, line1)
        if line2:
            p.drawText(QRectF(tx, ty + fm.height(), tw, fm.height()), flags, line2)
        status_font = QFont(self.font())
        status_font.setPointSize(9)
        p.setFont(status_font)
        p.setPen(QColor(c["muted"]))
        p.drawText(QRectF(tx, ty + 2 * fm.height() + 2, tw, 16), flags, self._status_text())
        p.end()


class CollectionCard(QWidget):
    """Caixa larga de uma coleção: capas empilhadas, nome, quantidade de volumes e 'Lido N%'."""
    clicked = Signal(str)
    menu_requested = Signal(str, QPoint)
    W, H = 2 * BookCard.W + 16, 150
    PAD = 12
    MINI_W, MINI_H = 72, 104

    def __init__(self, info: dict, covers: dict):
        super().__init__()
        self.cid = info["id"]
        self.name = info["name"]
        self.count = int(info["count"])
        self.progress = float(info["progress"])
        self.cover_paths = list(info.get("cover_paths", []))[:3]
        self._covers = covers
        self._t = 0.0
        self._pressed = False
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(170)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)
        self.setFixedSize(self.W, self.H)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(f"{self.name}\n{colecoes.volumes_text(self.count)}")
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(
            lambda pos: self.menu_requested.emit(self.cid, self.mapToGlobal(pos))
        )

    def has_book(self, path: str) -> bool:
        return path in self.cover_paths

    def _on_anim(self, value):
        self._t = float(value)
        self.update()

    def _animate_to(self, end: float):
        self._anim.stop()
        self._anim.setStartValue(self._t)
        self._anim.setEndValue(end)
        self._anim.start()

    def enterEvent(self, event):
        self._animate_to(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._animate_to(0.0)
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        self._pressed = event.button() == Qt.LeftButton
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self._pressed and event.button() == Qt.LeftButton \
                and self.rect().contains(event.position().toPoint()):
            self.clicked.emit(self.cid)
        self._pressed = False
        super().mouseReleaseEvent(event)

    def paintEvent(self, _event):
        c = THEME["c"]
        p = QPainter(self)
        p.setRenderHints(
            QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing
        )
        base = mix(c["card"], c["text"], 0.05)
        hover = mix(c["card"], c["text"], 0.12)
        p.setPen(QPen(QColor(c["track"]), 1))
        p.setBrush(mix(base, hover, self._t))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 14, 14)

        # capas empilhadas (a primeira fica na frente)
        n = max(1, len(self.cover_paths))
        step = 26
        for i in reversed(range(n)):
            rect = QRectF(self.PAD + i * step, self.PAD + 6 + i * 3, self.MINI_W, self.MINI_H)
            clip = QPainterPath()
            clip.addRoundedRect(rect, 7, 7)
            p.save()
            p.setClipPath(clip)
            path = self.cover_paths[i] if i < len(self.cover_paths) else ""
            pm = self._covers.get(path)
            if pm is not None and not pm.isNull():
                sw, sh = pm.width(), pm.height()
                ratio = rect.width() / rect.height()
                if sw / sh > ratio:
                    nw = sh * ratio
                    src = QRectF((sw - nw) / 2, 0, nw, sh)
                else:
                    src = QRectF(0, 0, sw, sw / ratio)
                p.drawPixmap(rect, pm, src)
            else:
                hue = int(hashlib.md5((self.name + path).encode("utf-8")).hexdigest()[:6], 16) % 360
                p.fillRect(rect, QColor.fromHsl(hue, 90, 90))
            p.restore()
            p.setPen(QPen(QColor(0, 0, 0, 90), 1))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(rect, 7, 7)

        # texto à direita das capas
        tx = self.PAD + 2 * 26 + self.MINI_W + 18
        tw = self.W - tx - self.PAD
        title_font = QFont(self.font())
        title_font.setPointSize(12)
        title_font.setBold(True)
        fm = QFontMetrics(title_font)
        line1, line2 = wrap_two_lines(self.name, fm, tw)
        p.setFont(title_font)
        p.setPen(QColor(c["text"]))
        flags = Qt.AlignLeft | Qt.AlignVCenter
        ty = self.PAD + 6
        p.drawText(QRectF(tx, ty, tw, fm.height()), flags, line1)
        if line2:
            p.drawText(QRectF(tx, ty + fm.height(), tw, fm.height()), flags, line2)
        small = QFont(self.font())
        small.setPointSize(9)
        p.setFont(small)
        p.setPen(QColor(c["muted"]))
        p.drawText(QRectF(tx, self.H - 62, tw, 16), flags, colecoes.volumes_text(self.count))
        bar = QRectF(tx, self.H - 40, tw, 5)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(c["track"]))
        p.drawRoundedRect(bar, 2.5, 2.5)
        if self.progress > 0.005:
            p.setBrush(QColor(c["accent"]))
            p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * min(1.0, self.progress), 5), 2.5, 2.5)
        p.setPen(QColor(c["muted"]))
        p.drawText(QRectF(tx, self.H - 30, tw, 16), flags, colecoes.read_text(self.progress))
        p.end()


class LibraryView(QWidget):
    """Tela inicial: grade de livros recentes (ou aviso de estante vazia)."""
    open_requested = Signal(str)
    menu_requested = Signal(str, QPoint)
    browse_requested = Signal()
    settings_requested = Signal()
    shortcuts_requested = Signal()
    create_collection_requested = Signal()
    accessibility_requested = Signal()
    collection_opened = Signal(str)
    collection_menu_requested = Signal(str, QPoint)
    collection_back_requested = Signal()
    collection_edit_requested = Signal()
    collection_delete_requested = Signal()
    SPACING = 16

    def __init__(self):
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(30, 28, 14, 10)
        outer.setSpacing(4)
        self.title = QLabel(objectName="libtitle")
        self.subtitle = QLabel(objectName="libsub")
        # título + ações em texto ao lado (como "Abertos Recentemente  ▸ Abrir um documento…")
        head = QHBoxLayout()
        head.setSpacing(10)
        head.addWidget(self.title, 0, Qt.AlignBottom)
        self.act_open = LinkButton("open")
        self.act_shortcuts = LinkButton("shortcuts")
        self.act_settings = LinkButton("settings")
        self.act_open.clicked.connect(self.browse_requested)
        self.act_shortcuts.clicked.connect(self.shortcuts_requested)
        self.act_settings.clicked.connect(self.settings_requested)
        self.act_collection = LinkButton("collection")
        self.act_collection.clicked.connect(self.create_collection_requested)
        self.act_access = LinkButton("accessibility")
        self.act_access.clicked.connect(self.accessibility_requested)
        # só dentro de uma coleção
        self.act_back = LinkButton("library")
        self.act_edit = LinkButton("edit")
        self.act_delete = LinkButton("delete")
        self.act_back.clicked.connect(self.collection_back_requested)
        self.act_edit.clicked.connect(self.collection_edit_requested)
        self.act_delete.clicked.connect(self.collection_delete_requested)
        for button in (self.act_back, self.act_open, self.act_shortcuts, self.act_settings,
                       self.act_collection, self.act_access, self.act_edit, self.act_delete):
            head.addWidget(button, 0, Qt.AlignBottom)
        head.addStretch(1)
        outer.addLayout(head)
        outer.addWidget(self.subtitle)
        outer.addSpacing(14)

        # grade rolável
        self.scroll = QScrollArea(objectName="shelf")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.host = QWidget(objectName="shelfhost")
        host_layout = self.host_layout = QVBoxLayout(self.host)
        host_layout.setContentsMargins(0, 0, 14, 12)
        row = QHBoxLayout()
        self.grid_widget = QWidget()
        self.grid = QGridLayout(self.grid_widget)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(self.SPACING)
        row.addWidget(self.grid_widget)
        row.addStretch(1)
        host_layout.addLayout(row)
        # coleções: caixas largas abaixo dos livros soltos
        self.coll_label = QLabel(objectName="libsub")
        host_layout.addSpacing(14)
        host_layout.addWidget(self.coll_label)
        crow = QHBoxLayout()
        self.cgrid_widget = QWidget()
        self.cgrid = QGridLayout(self.cgrid_widget)
        self.cgrid.setContentsMargins(0, 6, 0, 0)
        self.cgrid.setSpacing(self.SPACING)
        crow.addWidget(self.cgrid_widget)
        crow.addStretch(1)
        host_layout.addLayout(crow)
        host_layout.addStretch(1)
        self.scroll.setWidget(self.host)
        self.host.setAutoFillBackground(False)  # o QScrollArea liga isso por padrão
        self.scroll.viewport().setAutoFillBackground(False)
        outer.addWidget(self.scroll, 1)

        # estante vazia
        self.empty = QWidget()
        el = QVBoxLayout(self.empty)
        el.setSpacing(8)
        empty_title = QLabel(objectName="libtitle")
        self.empty_title = empty_title
        empty_title.setAlignment(Qt.AlignCenter)
        empty_sub = QLabel(objectName="libsub")
        self.empty_sub = empty_sub
        empty_sub.setAlignment(Qt.AlignCenter)
        browse = AnimatedButton(primary=True)
        self.empty_browse = browse
        browse.setFixedWidth(200)
        browse.clicked.connect(self.browse_requested)
        el.addStretch(1)
        el.addWidget(empty_title)
        el.addWidget(empty_sub)
        el.addSpacing(10)
        el.addWidget(browse, 0, Qt.AlignHCenter)
        el.addStretch(2)
        outer.addWidget(self.empty, 1)

        self._cards: dict[str, BookCard] = {}
        self._ccards: dict = {}                # CollectionCard ou CollectionShelf (modo prateleira)
        self.gallery = None                    # GalleryView: criada só quando o modo 3D é usado (carregamento leve)
        self._gallery_active = False
        self._shelf_mode = False
        self._gallery_mode = False
        self._reduce_motion = False
        self._covers: dict = {}
        self._cols = 0
        self._ccols = 0
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(80)
        self._timer.timeout.connect(self._relayout)
        self._last = ([], {}, (), None, "")   # argumentos do último set_entries (para refazer os textos ao trocar de idioma)
        self.retranslate()

    def set_entries(self, entries, covers: dict, collections=(), open_info: dict | None = None, query: str = ""):
        """Mostra a estante.

        entries: livros soltos [(caminho, dados)]; collections: [{id, name, count, progress,
        cover_paths}] mostradas abaixo; open_info: {"name", "count", "progress"} quando se está
        dentro de uma coleção (entries são então os volumes dela e não há outras coleções);
        query: o que está digitado na pesquisa ("" = sem pesquisa; os resultados já vêm filtrados).
        """
        self._last = (entries, covers, collections, open_info, query)
        self._covers = covers
        for card in list(self._cards.values()) + list(self._ccards.values()):
            card.hide()
            card.setParent(None)
            card.deleteLater()
        self._cards.clear()
        self._ccards.clear()
        for grid in (self.grid, self.cgrid):
            while grid.count():
                grid.takeAt(0)

        gallery_on = self._gallery_mode and len(entries) > 0
        if gallery_on:                      # a galeria 3D mostra as capas: não cria um cartão por livro
            self._ensure_gallery().set_items(entries, covers)
        else:
            for path, entry in entries:
                card = BookCard(path, entry, covers.get(path))
                card.clicked.connect(self.open_requested)
                card.menu_requested.connect(self.menu_requested)
                self._cards[path] = card
        self._gallery_active = gallery_on
        if self.gallery is not None:
            self.gallery.setVisible(gallery_on)
        if open_info is None:
            for info in collections:
                if self._shelf_mode:
                    from .shelfview import CollectionShelf   # só carrega o código da prateleira quando ela é usada
                    card = CollectionShelf(info, covers, self._reduce_motion)
                    card.book_clicked.connect(self.open_requested)
                else:
                    card = CollectionCard(info, covers)
                card.clicked.connect(self.collection_opened)
                card.menu_requested.connect(self.collection_menu_requested)
                self._ccards[info["id"]] = card

        n, nc = len(entries), len(self._ccards)
        inside = open_info is not None
        self.title.setText(open_info["name"] if inside else tr("lib.title"))
        if inside:
            self.subtitle.setText(
                tr("lib.collection_sub", volumes=colecoes.volumes_text(open_info["count"]),
                   read=colecoes.read_text(open_info["progress"]))
                if n else (tr("lib.no_results_sub", query=query) if query else tr("lib.collection_empty"))
            )
        elif query:
            self.subtitle.setText(tr("lib.search_sub", items=trn("lib.items", n), query=query))
        else:
            self.subtitle.setText(tr("lib.subtitle", items=trn("lib.items", n)))
        self.subtitle.setVisible(n > 0 or inside)
        for button in (self.act_back, self.act_edit, self.act_delete):
            button.setVisible(inside)
        for button in (self.act_open, self.act_shortcuts, self.act_settings, self.act_collection, self.act_access):
            button.setVisible(not inside)
        has_content = n > 0 or nc > 0
        self.scroll.setVisible(has_content)
        self.grid_widget.setVisible(n > 0 and not gallery_on)
        self.coll_label.setVisible(nc > 0)
        self.cgrid_widget.setVisible(nc > 0)
        self.empty.setVisible(not has_content and not inside)
        self._set_empty_texts(query)
        self._cols = 0
        self._relayout()

    def _set_empty_texts(self, query: str = ""):
        """Aviso do centro da tela: estante vazia (com o botão de abrir) ou, numa pesquisa, 'nada encontrado'."""
        if query:
            self.empty_title.setText(tr("lib.no_results_title"))
            self.empty_sub.setText(tr("lib.no_results_sub", query=query))
        else:
            self.empty_title.setText(tr("lib.empty_title"))
            self.empty_sub.setText(tr("lib.empty_sub"))
        self.empty_browse.setVisible(not query)

    def retranslate(self):
        """Refaz todos os textos no idioma ativo (títulos, links, tooltips, cartões)."""
        for button, name in ((self.act_open, "open"), (self.act_shortcuts, "shortcuts"), (self.act_settings, "settings"),
                             (self.act_collection, "collection"), (self.act_access, "access"), (self.act_back, "back"),
                             (self.act_edit, "edit"), (self.act_delete, "delete")):
            button.set_texts(tr(f"lib.{name}"), tr(f"lib.{name}_tip"))
        self.coll_label.setText(tr("lib.collections"))
        self.empty_browse.setText(with_icon("open", tr("lib.open")))
        if self.gallery is not None:
            self.gallery.retranslate()
        entries, covers, collections, open_info, query = self._last
        if self._cards or self._ccards or self._gallery_active or open_info is not None or query:
            self.set_entries(entries, covers, collections, open_info, query)   # cartões e subtítulo também
        else:
            self.title.setText(tr("lib.title"))
            self._set_empty_texts()

    def update_cover(self, path: str, pixmap: QPixmap):
        card = self._cards.get(path)
        if card is not None:
            card.set_cover(pixmap)
        if self.gallery is not None and self._gallery_active:
            self.gallery.update_cover(path, pixmap)
        for ccard in self._ccards.values():
            if ccard.has_book(path):
                ccard.update()

    # ---- modos visuais (prateleira de coleções e galeria 3D)
    def set_visual(self, shelf: bool, gallery: bool, reduce_motion: bool):
        """Liga ou desliga a prateleira de coleções, a galeria 3D e a redução de movimento."""
        changed = (bool(shelf), bool(gallery)) != (self._shelf_mode, self._gallery_mode)
        motion_changed = bool(reduce_motion) != self._reduce_motion
        self._shelf_mode, self._gallery_mode, self._reduce_motion = bool(shelf), bool(gallery), bool(reduce_motion)
        if self.gallery is not None:
            self.gallery.set_reduce_motion(self._reduce_motion)
        if changed or motion_changed:
            self.set_entries(*self._last)

    def _ensure_gallery(self):
        if self.gallery is None:
            from .galleryview import GalleryView          # código da galeria só é carregado se for usado
            self.gallery = GalleryView()
            self.gallery.set_reduce_motion(self._reduce_motion)
            self.gallery.open_requested.connect(self.open_requested)
            self.gallery.menu_requested.connect(self.menu_requested)
            self.host_layout.insertWidget(0, self.gallery)
        return self.gallery

    def restyle(self):
        """O tema, o filtro de daltonismo ou as cores mudaram: repinta tudo que desenha à mão."""
        for card in list(self._cards.values()) + list(self._ccards.values()):
            card.update()
        if self.gallery is not None:
            self.gallery.update()

    def _gallery_height(self) -> int:
        view = self.scroll.viewport().height()
        return 440 if self._ccards else max(360, view - 24)

    def _relayout(self):
        if self._gallery_active and self.gallery is not None:
            self.gallery.setFixedHeight(self._gallery_height())
        if self._shelf_mode:
            shelf_w = max(480, self.scroll.viewport().width() - 14)
            for card in self._ccards.values():
                card.setFixedWidth(shelf_w)
        if not self._cards and not self._ccards:
            return
        avail = max(1, self.scroll.viewport().width() - 14)
        cols = max(1, (avail + self.SPACING) // (BookCard.W + self.SPACING))
        ccols = 1 if self._shelf_mode else max(1, (avail + self.SPACING) // (CollectionCard.W + self.SPACING))
        if (cols, ccols) == (self._cols, self._ccols) \
                and self.grid.count() == len(self._cards) and self.cgrid.count() == len(self._ccards):
            return
        self._cols, self._ccols = cols, ccols
        for grid in (self.grid, self.cgrid):
            while grid.count():
                grid.takeAt(0)
        for i, card in enumerate(self._cards.values()):
            self.grid.addWidget(card, i // cols, i % cols, Qt.AlignTop | Qt.AlignLeft)
            card.show()
        for i, card in enumerate(self._ccards.values()):
            self.cgrid.addWidget(card, i // ccols, i % ccols, Qt.AlignTop | Qt.AlignLeft)
            card.show()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._timer.start()
