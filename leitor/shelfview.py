"""Coleção como prateleira: cada volume é um livro em pé; o que está sob o mouse é puxado e mostra a capa inclinada.

A geometria (largura das lombadas, encaixe, o giro do livro puxado) está em shelf.py e projection.py, sem Qt e com
testes. Aqui só se pinta: lombada com o título na vertical, a tábua da prateleira e a capa em perspectiva.
O relógio de animação só roda enquanto algum livro está mudando de posição.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPen, QTransform
from PySide6.QtWidgets import QWidget

from . import colecoes, coverface, shelf
from .projection import box_faces, qt_matrix
from .theme import THEME, mix
from .widgets import wrap_two_lines

PULL_SECONDS = 0.16          # tempo para puxar ou devolver um livro


class CollectionShelf(QWidget):
    """Linha de prateleira de uma coleção: nome e progresso à esquerda, livros em pé à direita."""
    clicked = Signal(str)               # clicou na prateleira ou no nome: abre a coleção
    book_clicked = Signal(str)          # clicou num livro: abre aquele volume
    menu_requested = Signal(str, QPoint)
    H = 214
    INFO_W = 210
    PAD = 14

    def __init__(self, info: dict, covers: dict, reduce_motion: bool = False):
        super().__init__()
        self.cid = info["id"]
        self.name = info["name"]
        self.count = int(info["count"])
        self.progress = float(info["progress"])
        self.books = list(info.get("books") or
                          [{"path": p, "title": Path(p).stem, "progress": 0.0} for p in info.get("cover_paths", [])])
        self.cover_paths = [b["path"] for b in self.books][:3]
        self._covers = covers
        self._reduce_motion = reduce_motion
        self._amount: dict[int, float] = {}      # livro -> quanto está puxado (0 a 1)
        self._hover: int | None = None
        self._pressed = False
        self._layout_key = None
        self._layout_cache = ([], 0)
        self._faces: dict = {}
        self._spine_rgb: dict = {}
        self._clock = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self.setFixedHeight(self.H)
        self.setMinimumWidth(480)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(f"{self.name}\n{colecoes.volumes_text(self.count)}")
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda pos: self.menu_requested.emit(self.cid, self.mapToGlobal(pos)))

    def has_book(self, path: str) -> bool:
        return any(b["path"] == path for b in self.books)

    # ---- geometria
    def _shelf_left(self) -> float:
        return self.INFO_W + self.PAD

    def _base_y(self) -> float:
        return self.H - 46

    def _slots(self):
        avail = self.width() - self._shelf_left() - self.PAD - 8
        key = (avail, len(self.books))
        if key != self._layout_key:
            self._layout_key = key
            self._layout_cache = shelf.layout_books([b["path"] for b in self.books], avail)
        return self._layout_cache

    def _extra(self, slots, index: int) -> float:
        """Largura extra do livro `index` agora (0 se parado)."""
        t = self._amount.get(index, 0.0)
        if t <= 0.0:
            return 0.0
        return shelf.pulled_geometry(slots[index].width, t)[4]

    def _positions(self, slots) -> list[float]:
        """Borda esquerda de cada lombada já com os vizinhos afastados pelos livros puxados."""
        out = []
        for slot in slots:
            shift = sum(shelf.neighbor_shift(slot.index, j, self._extra(slots, j)) for j in self._amount if j < len(slots))
            out.append(self._shelf_left() + slot.x + shift)
        return out

    def _book_at(self, x: float, y: float) -> int | None:
        slots, _hidden = self._slots()
        if not slots or not (self._base_y() - shelf.BOOK_H - 20 <= y <= self._base_y() + 4):
            return None
        for slot, left in zip(slots, self._positions(slots)):
            width = slot.width + self._extra(slots, slot.index)
            if left - 1 <= x <= left + width + 1:
                return slot.index
        return None

    # ---- animação
    def _target(self, index: int) -> float:
        return 1.0 if index == self._hover else 0.0

    def _set_hover(self, index: int | None):
        if index == self._hover:
            return
        self._hover = index
        if self._reduce_motion:
            for j in list(self._amount):
                self._amount[j] = self._target(j)
            if index is not None:
                self._amount[index] = 1.0
            self._amount = {j: t for j, t in self._amount.items() if t > 0}
            self.update()
        else:
            if index is not None:
                self._amount.setdefault(index, 0.0)
            self._start()

    def _start(self):
        if not self._timer.isActive():
            self._clock.start()
            self._timer.start()

    def _tick(self):
        dt = self._clock.restart() / 1000.0
        step = dt / PULL_SECONDS
        busy = False
        for j in list(self._amount):
            goal = self._target(j)
            t = self._amount[j]
            t = min(goal, t + step) if goal > t else max(goal, t - step)
            if t <= 0.0 and goal == 0.0:
                del self._amount[j]
                continue
            self._amount[j] = t
            busy = busy or t != goal
        if not busy:
            self._timer.stop()
        self.update()

    # ---- mouse
    def mouseMoveEvent(self, event):
        pos = event.position()
        self._set_hover(self._book_at(pos.x(), pos.y()))

    def leaveEvent(self, event):
        self._set_hover(None)
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        self._pressed = event.button() == Qt.LeftButton
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self._pressed and event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            pos = event.position()
            index = self._book_at(pos.x(), pos.y())
            if index is not None:
                self.book_clicked.emit(self.books[index]["path"])
            else:
                self.clicked.emit(self.cid)
        self._pressed = False
        super().mouseReleaseEvent(event)

    # ---- pintura
    def _spine_color(self, book: dict) -> tuple[int, int, int]:
        pm = self._covers.get(book["path"])
        key = (book["path"], pm.cacheKey() if pm is not None and not pm.isNull() else 0)
        rgb = self._spine_rgb.get(key)
        if rgb is None:
            rgb = coverface.average_rgb(pm) or shelf.fallback_spine_rgb(book["path"])
            self._spine_rgb[key] = rgb
        return rgb

    def _cover_face(self, book: dict):
        pm = self._covers.get(book["path"])
        w, h = round(shelf.cover_width()), round(shelf.BOOK_H)
        accent = THEME["c"]["accent"]
        key = (book["path"], pm.cacheKey() if pm is not None and not pm.isNull() else 0,
               round(book["progress"] * 100), accent)
        face = self._faces.get(key)
        if face is None:
            if len(self._faces) > 60:
                self._faces.clear()
            face = coverface.render_face(pm, book["title"].replace("_", " "), Path(book["path"]).suffix.lstrip(".").upper(),
                                         book["progress"], w, h, accent)
            self._faces[key] = face
        return face

    def _paint_spine(self, p: QPainter, w: float, h: float, book: dict, rgb, accent: str):
        """Lombada nas coordenadas locais (0,0)-(w,h): degradê, filetes, título na vertical e marca de progresso."""
        grad = QLinearGradient(0, 0, w, 0)
        grad.setColorAt(0.0, QColor(*shelf.shade(rgb, 1.22)))
        grad.setColorAt(0.2, QColor(*rgb))
        grad.setColorAt(0.8, QColor(*rgb))
        grad.setColorAt(1.0, QColor(*shelf.shade(rgb, 0.68)))
        p.fillRect(QRectF(0, 0, w, h), QBrush(grad))
        fg = shelf.readable_on(rgb)
        line = QColor(*fg)
        line.setAlpha(150)
        p.fillRect(QRectF(4, 12, w - 8, 2), line)
        p.fillRect(QRectF(4, 17, w - 8, 1), line)
        font = QFont(self.font())
        font.setPointSize(8)
        font.setBold(True)
        fm = QFontMetrics(font)
        length = h - 12 - 24 - 10
        p.save()
        p.translate(w / 2, h - 14)
        p.rotate(-90)
        p.setFont(font)
        p.setPen(QColor(*fg))
        p.drawText(QRectF(0, -w / 2, length, w), Qt.AlignVCenter | Qt.AlignLeft,
                   fm.elidedText(book["title"].replace("_", " "), Qt.ElideRight, int(length)))
        p.restore()
        if book["progress"] > 0.005:
            p.fillRect(QRectF(4, h - 8, w - 8, 3), QColor(0, 0, 0, 90))
            p.fillRect(QRectF(4, h - 8, (w - 8) * min(1.0, book["progress"]), 3), QColor(accent))

    def paintEvent(self, _event):
        c = THEME["c"]
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        base = mix(c["card"], c["text"], 0.05)
        p.setPen(QPen(QColor(c["track"]), 1))
        p.setBrush(base)
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 14, 14)
        self._paint_info(p, c)

        slots, hidden = self._slots()
        base_y = self._base_y()
        left0 = self._shelf_left()
        right = self.width() - self.PAD
        # tábua: topo claro, frente e sombra por baixo
        board = mix(c["track"], c["text"], 0.20)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 40))
        p.drawRoundedRect(QRectF(left0 - 10, base_y + 12, right - left0 + 20, 10), 4, 4)
        p.setBrush(board)
        p.drawRoundedRect(QRectF(left0 - 12, base_y, right - left0 + 24, 14), 4, 4)
        p.fillRect(QRectF(left0 - 10, base_y, right - left0 + 20, 2), QColor(255, 255, 255, 70))

        positions = self._positions(slots)
        accent = c["accent"]
        pulled = []
        for slot, x in zip(slots, positions):
            book = self.books[slot.index]
            if self._amount.get(slot.index, 0.0) > 0.001:
                pulled.append((slot, x))
                continue
            rgb = self._spine_color(book)
            p.fillRect(QRectF(x - 1, base_y - 3, slot.width + 2, 5), QColor(0, 0, 0, 55))     # sombra no chão
            p.save()
            p.translate(x, base_y - shelf.BOOK_H)
            self._paint_spine(p, slot.width, shelf.BOOK_H, book, rgb, accent)
            p.restore()
        for slot, x in pulled:                                                                # os puxados ficam por cima
            self._paint_pulled(p, slot, x, base_y, accent)
        if hidden:
            font = QFont(self.font())
            font.setPointSize(9)
            p.setFont(font)
            p.setPen(QColor(c["muted"]))
            p.drawText(QRectF(right - 70, base_y - 24, 70, 18), Qt.AlignRight | Qt.AlignVCenter, f"+{hidden}")
        p.end()

    def _paint_pulled(self, p: QPainter, slot, x: float, base_y: float, accent: str):
        book = self.books[slot.index]
        t = self._amount[slot.index]
        yaw, lift, forward, left_off, extra = shelf.pulled_geometry(slot.width, t)
        faces = box_faces(x - left_off, base_y - lift, slot.width, shelf.cover_width(), shelf.BOOK_H, yaw,
                          shelf.FOCAL, forward)
        p.fillRect(QRectF(x - 1, base_y - 3, slot.width + extra * 0.9 + 4, 5), QColor(0, 0, 0, 70))
        rgb = self._spine_color(book)
        spine, cover = faces["spine"], faces["cover"]
        if spine:
            w, h = slot.width, shelf.BOOK_H
            p.save()
            p.setTransform(QTransform(*qt_matrix([(0, 0), (w, 0), (w, h), (0, h)], spine)))
            self._paint_spine(p, w, h, book, rgb, accent)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, int(70 * t)))          # a lombada fica na sombra enquanto a capa vem para a luz
            p.drawRect(QRectF(0, 0, w, h))
            p.restore()
        if cover:
            face = self._cover_face(book)
            fw, fh = face.width(), face.height()
            p.save()
            p.setTransform(QTransform(*qt_matrix([(0, 0), (fw, 0), (fw, fh), (0, fh)], cover)))
            p.drawPixmap(0, 0, face)
            p.restore()

    def _paint_info(self, p: QPainter, c: dict):
        tx, tw = self.PAD + 6, self.INFO_W - self.PAD - 12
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
        p.drawText(QRectF(tx, self.H - 82, tw, 16), flags, colecoes.volumes_text(self.count))
        bar = QRectF(tx, self.H - 58, tw, 5)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(c["track"]))
        p.drawRoundedRect(bar, 2.5, 2.5)
        if self.progress > 0.005:
            p.setBrush(QColor(c["accent"]))
            p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * min(1.0, self.progress), 5), 2.5, 2.5)
        p.setPen(QColor(c["muted"]))
        p.drawText(QRectF(tx, self.H - 48, tw, 16), flags, colecoes.read_text(self.progress))
