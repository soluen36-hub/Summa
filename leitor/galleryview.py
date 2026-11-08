"""Galeria 3D: capas em perspectiva numa estante flutuante escura, com reflexo, sombra e arraste com inércia.

Tudo é desenhado com QPainter (sem Qt3D nem OpenGL): a matemática está em gallery.py e projection.py, que não
usam Qt e têm testes. Só há animação enquanto algo se move (o relógio de 60 quadros liga e desliga sozinho), então
parada a galeria não gasta processador. Só as capas perto do foco (até ~10) são pintadas, e cada capa vira uma
imagem uma única vez (coverface.render_face).
"""
from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QBrush, QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPen, QPolygonF, QRadialGradient, QTransform,
)
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QWidget

from . import coverface
from .gallery import (
    GalleryParams, Scroller, VelocityTracker, drag_position, fling_target, gallery_palette, item_pose,
    nearest_index, visible_indices,
)
from .i18n import tr
from .projection import point_in_quad, project_quad, qt_matrix, quad_bounds
from .theme import THEME

DRAG_THRESHOLD = 4          # px: menos que isso ainda é um clique
FACE_CACHE_LIMIT = 80


def _polygon(quad) -> QPolygonF:
    return QPolygonF([QPointF(x, y) for x, y in quad])


class GalleryView(QWidget):
    open_requested = Signal(str)
    menu_requested = Signal(str, QPoint)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.setMinimumHeight(320)
        self.setCursor(Qt.OpenHandCursor)
        self._items: list[dict] = []
        self._covers: dict = {}
        self._faces: dict = {}
        self._scroller = Scroller()
        self._tracker = VelocityTracker()
        self._clock = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self._press: dict | None = None
        self._hits: list = []
        self._wheel = 0
        self._palette_key = None
        self._palette: dict = {}
        self.retranslate()

    # ---- dados
    def set_items(self, entries, covers: dict):
        """entries: [(caminho, dados)] como na estante; covers: {caminho: QPixmap} (o mesmo dicionário da janela)."""
        current = self.current_path()
        self._items = [
            {"path": path, "title": (entry.get("title") or Path(path).stem).replace("_", " "),
             "ext": Path(path).suffix.lstrip(".").upper(), "progress": float(entry.get("progress", 0.0))}
            for path, entry in entries
        ]
        self._covers = covers
        self._faces.clear()
        index = next((i for i, it in enumerate(self._items) if it["path"] == current), None)
        if index is None:
            index = nearest_index(self._scroller.position, len(self._items))
        self._scroller.jump(index)
        self._announce()
        self.update()

    def update_cover(self, path: str, pixmap):
        self._covers[path] = pixmap
        for key in [k for k in self._faces if k[0] == path]:
            del self._faces[key]
        self.update()

    def set_reduce_motion(self, on: bool):
        self._scroller.reduce_motion = bool(on)
        if on:
            self._scroller.jump(self._scroller.target)
            self._timer.stop()
        self.update()

    def retranslate(self):
        self.setAccessibleName(tr("lib.gallery_tip"))
        self.setToolTip(tr("lib.gallery_tip"))
        self._announce()
        self.update()

    def current_index(self) -> int:
        return nearest_index(self._scroller.position, len(self._items))

    def current_path(self) -> str:
        return self._items[self.current_index()]["path"] if self._items else ""

    def _announce(self):
        if not self._items:
            self.setAccessibleDescription("")
            return
        i = self.current_index()
        item = self._items[i]
        self.setAccessibleDescription(
            f"{item['title']}. {coverface.status_text(item['progress'])}. {i + 1} / {len(self._items)}")

    # ---- animação
    def _go(self, index: float):
        self._scroller.go_to(index, len(self._items))
        self._announce()
        if self._scroller.reduce_motion or not self._scroller.moving:
            self.update()
        else:
            self._start()

    def _start(self):
        if not self._timer.isActive():
            self._clock.start()
            self._timer.start()

    def _tick(self):
        dt = self._clock.restart() / 1000.0
        if not self._scroller.step(dt):
            self._timer.stop()
        self.update()

    # ---- geometria
    def _layout(self):
        w, h = self.width(), self.height()
        floor_y = round(h * 0.74)
        cover_h = min(max(h * 0.50, 140.0), 380.0)
        cover_h = min(cover_h, w * 0.42 * 1.5)           # janela estreita: capa menor
        return w, h, floor_y, GalleryParams().scaled(cover_h)

    def _colors(self) -> dict:
        c = THEME["c"]
        key = (c["window"], c["accent"], c["text"])
        if key != self._palette_key:                       # tema, daltonismo ou cor personalizada mudaram
            self._palette_key = key
            self._palette = gallery_palette(c)
            self._faces.clear()                            # a barra de progresso usa a cor de destaque
        return self._palette

    def _face(self, index: int, prm: GalleryParams):
        item = self._items[index]
        w, h = round(prm.cover_w), round(prm.cover_h)
        accent = THEME["c"]["accent"]
        key = (item["path"], w, h, round(item["progress"] * 100), accent)
        face = self._faces.get(key)
        if face is None:
            if len(self._faces) > FACE_CACHE_LIMIT:
                self._faces.clear()
            face = coverface.render_face(self._covers.get(item["path"]), item["title"], item["ext"],
                                         item["progress"], w, h, accent)
            self._faces[key] = face
        return face

    # ---- pintura
    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        w, h, floor_y, prm = self._layout()
        pal = self._colors()

        bg = QLinearGradient(0, 0, 0, floor_y)
        bg.setColorAt(0.0, QColor(pal["bg_top"]))
        bg.setColorAt(1.0, QColor(pal["bg_bottom"]))
        p.fillRect(QRectF(0, 0, w, floor_y), QBrush(bg))
        p.fillRect(QRectF(0, floor_y, w, h - floor_y), QColor(pal["floor"]))
        spot = QRadialGradient(w / 2, floor_y * 0.55, max(w, h) * 0.45)
        near, far = QColor(pal["spot"]), QColor(pal["spot"])
        near.setAlpha(120)
        far.setAlpha(0)
        spot.setColorAt(0.0, near)
        spot.setColorAt(1.0, far)
        p.fillRect(QRectF(0, 0, w, floor_y), QBrush(spot))

        self._hits = []
        n = len(self._items)
        if n:
            self._paint_covers(p, w, h, floor_y, prm, pal)
        line = QColor(pal["line"])
        line.setAlpha(90)
        p.setPen(QPen(line, 1))
        p.drawLine(0, floor_y, w, floor_y)
        if n:
            self._paint_caption(p, w, h, floor_y, pal)
        p.end()

    def _paint_covers(self, p: QPainter, w: int, h: int, floor_y: int, prm: GalleryParams, pal: dict):
        pos = self._scroller.position
        cy = floor_y - prm.cover_h / 2
        plans = []
        for i in visible_indices(pos, len(self._items), prm.radius):
            pose = item_pose(i - pos, prm)
            if pose.alpha <= 0.01:
                continue
            quad = project_quad(w / 2 + pose.x, cy, prm.cover_w, prm.cover_h, pose.yaw, prm.focal, pose.push)
            plans.append((i, pose, quad))

        # 1) sombras no chão e reflexos (espelho em torno do chão)
        for i, pose, quad in plans:
            x0, _y0, x1, _y1 = quad_bounds(quad)
            shadow = QColor(0, 0, 0, int(140 * pose.alpha))
            p.setPen(Qt.NoPen)
            p.setBrush(shadow)
            p.drawEllipse(QRectF(x0, floor_y - 5, x1 - x0, 14))
            face = self._face(i, prm)
            fw, fh = face.width(), face.height()
            mirrored = [(x, 2 * floor_y - y) for x, y in quad]
            p.save()
            p.setOpacity(pose.alpha * 0.30)
            p.setTransform(QTransform(*qt_matrix([(0, 0), (fw, 0), (fw, fh), (0, fh)], mirrored)))
            p.drawPixmap(0, 0, face)
            p.restore()
        fade_h = prm.cover_h * 0.7
        fade = QLinearGradient(0, floor_y, 0, floor_y + fade_h)
        top, bottom = QColor(pal["floor"]), QColor(pal["floor"])
        top.setAlpha(110)
        bottom.setAlpha(255)
        fade.setColorAt(0.0, top)
        fade.setColorAt(1.0, bottom)
        p.fillRect(QRectF(0, floor_y, w, fade_h), QBrush(fade))

        # 2) capas, das mais longe para a do foco
        for i, pose, quad in plans:
            face = self._face(i, prm)
            fw, fh = face.width(), face.height()
            p.save()
            p.setOpacity(pose.alpha)
            p.setTransform(QTransform(*qt_matrix([(0, 0), (fw, 0), (fw, fh), (0, fh)], quad)))
            p.drawPixmap(0, 0, face)
            if pose.shade < 0.999:                           # as laterais ficam na penumbra
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(0, 0, 0, int(255 * (1.0 - pose.shade))))
                p.drawPath(coverface.face_path(fw, fh))
            p.restore()
            self._hits.append((i, quad))
        p.setOpacity(1.0)

        if self.hasFocus():                                  # quem usa o teclado precisa ver onde está
            ring = QColor(pal["accent"])
            p.setPen(QPen(ring, 2))
            p.setBrush(Qt.NoBrush)
            focus = self.current_index()
            for i, quad in self._hits:
                if i == focus:
                    p.drawPolygon(_polygon(quad))

    def _paint_caption(self, p: QPainter, w: int, h: int, floor_y: int, pal: dict):
        item = self._items[self.current_index()]
        title_font = QFont(self.font())
        title_font.setPointSize(13)
        title_font.setBold(True)
        fm = QFontMetrics(title_font)
        top = floor_y + 16
        p.setFont(title_font)
        p.setPen(QColor(pal["text"]))
        p.drawText(QRectF(40, top, w - 80, fm.height() + 4), Qt.AlignHCenter | Qt.AlignVCenter,
                   fm.elidedText(item["title"], Qt.ElideRight, w - 80))
        small = QFont(self.font())
        small.setPointSize(10)
        p.setFont(small)
        p.setPen(QColor(pal["muted"]))
        p.drawText(QRectF(40, top + fm.height() + 6, w - 80, 18), Qt.AlignHCenter | Qt.AlignVCenter,
                   f"{coverface.status_text(item['progress'])}   ·   {self.current_index() + 1} / {len(self._items)}")

    # ---- mouse e teclado
    def _hit(self, x: float, y: float) -> int | None:
        for index, quad in reversed(self._hits):             # a última pintada está por cima
            if point_in_quad(x, y, quad):
                return index
        return None

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            pos = event.position()
            self._press = {"x": pos.x(), "y": pos.y(), "start": self._scroller.position, "moved": False}
            self._tracker.reset()
            self._tracker.add(time.monotonic(), self._scroller.position)
            self.setFocus()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        pos = event.position()
        if self._press is None:
            self.setCursor(Qt.PointingHandCursor if self._hit(pos.x(), pos.y()) is not None else Qt.OpenHandCursor)
            return
        dx = pos.x() - self._press["x"]
        if not self._press["moved"] and abs(dx) > DRAG_THRESHOLD:
            self._press["moved"] = True
            self._scroller.dragging = True
            self._timer.stop()
            self.setCursor(Qt.ClosedHandCursor)
        if self._press["moved"]:
            _w, _h, _f, prm = self._layout()
            value = drag_position(self._press["start"], dx, prm.cover_w * 0.40, len(self._items))
            self._scroller.position = self._scroller.target = value
            self._scroller.velocity = 0.0
            self._tracker.add(time.monotonic(), value)
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton or self._press is None:
            return super().mouseReleaseEvent(event)
        press, self._press = self._press, None
        n = len(self._items)
        if press["moved"]:
            self._scroller.dragging = False
            target = fling_target(self._scroller.position, self._tracker.velocity(), n)
            self.setCursor(Qt.OpenHandCursor)
            self._go(target)
        else:
            index = self._hit(press["x"], press["y"])
            if index is not None:
                if index == self.current_index():
                    self.open_requested.emit(self._items[index]["path"])
                else:
                    self._go(index)
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        pos = event.position()
        index = self._hit(pos.x(), pos.y())
        if index is not None:
            self.open_requested.emit(self._items[index]["path"])

    def contextMenuEvent(self, event):
        pos = event.pos()
        index = self._hit(pos.x(), pos.y())
        if index is None and self._items:
            index = self.current_index()
        if index is not None:
            self.menu_requested.emit(self._items[index]["path"], event.globalPos())

    def wheelEvent(self, event):
        delta = event.angleDelta().y() or event.angleDelta().x()
        self._wheel += delta
        steps = int(self._wheel / 120)
        if steps:
            self._wheel -= steps * 120
            self._go(self._scroller.target - steps)          # roda para cima = capa anterior
        event.accept()                                        # a galeria não deixa a página rolar junto

    def keyPressEvent(self, event):
        key = event.key()
        n = len(self._items)
        cur = int(self._scroller.target)
        moves = {Qt.Key_Left: -1, Qt.Key_Up: -1, Qt.Key_Right: 1, Qt.Key_Down: 1, Qt.Key_PageUp: -3, Qt.Key_PageDown: 3}
        if key in moves:
            self._go(cur + moves[key])
        elif key == Qt.Key_Home:
            self._go(0)
        elif key == Qt.Key_End:
            self._go(n - 1)
        elif key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space) and n:
            self.open_requested.emit(self.current_path())
        else:
            return super().keyPressEvent(event)
        event.accept()

    def focusInEvent(self, event):
        self._announce()
        self.update()
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        self.update()
        super().focusOutEvent(event)

    def resizeEvent(self, event):
        self._faces.clear()                                    # o tamanho da capa mudou
        super().resizeEvent(event)
