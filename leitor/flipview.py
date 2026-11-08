"""Tela da virada de página: cobre a área de leitura durante ~0,4 s e desenha as duas páginas em perspectiva."""
from __future__ import annotations

from PySide6.QtCore import QElapsedTimer, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPolygonF, QTransform
from PySide6.QtWidgets import QWidget

from . import flipmath
from .projection import qt_matrix

FRAME_MS = 16   # ~60 quadros por segundo


class FlipOverlay(QWidget):
    """Mostra a página de antes parada e, quando recebe a de depois (`begin`), anima a virada.

    Fica por cima da leitura e deixa o mouse passar. `finished` avisa que a virada acabou (ou foi interrompida).
    """
    finished = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.hide()
        self._old = None
        self._new = None
        self._direction = 1
        self._t = 0.0
        self._bg = QColor("#000000")
        self._running = False
        self._clock = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setInterval(FRAME_MS)
        self._timer.timeout.connect(self._tick)

    @property
    def running(self) -> bool:
        return self.isVisible()

    def prepare(self, old_pixmap, direction: int, background: QColor):
        """Cobre a leitura com a página de antes (parada) enquanto a de depois é preparada."""
        self._timer.stop()
        self._running = False
        self._old, self._new = old_pixmap, None
        self._direction = 1 if direction >= 0 else -1
        self._t = 0.0 if self._direction >= 0 else 1.0
        self._bg = QColor(background)
        self.setGeometry(self.parentWidget().rect())
        self.raise_()
        self.show()
        self.update()

    def begin(self, new_pixmap):
        """Recebe a página de depois e começa a animar."""
        self._new = new_pixmap
        self._running = True
        self._clock.restart()
        self._timer.start()

    def stop(self):
        """Interrompe na hora (outra página pedida, troca de livro, janela redimensionada)."""
        was_visible = self.isVisible()
        self._timer.stop()
        self._running = False
        self._old = self._new = None
        self.hide()
        if was_visible:
            self.finished.emit()

    def _tick(self):
        self._t = flipmath.progress(self._clock.elapsed())
        if self._t >= 1.0:
            self.stop()
            return
        self.update()

    # ---- desenho
    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), self._bg)
        w, h = float(self.width()), float(self.height())
        if self._old is None or w <= 0 or h <= 0:
            p.end()
            return
        if not self._running or self._new is None:
            self._draw_flat(p, self._old, w, h)
            p.end()
            return
        forward = self._direction >= 0
        under, top = (self._new, self._old) if forward else (self._old, self._new)
        angle = flipmath.flip_angle(self._t, self._direction)
        self._draw_flat(p, under, w, h)
        quad = flipmath.page_quad(w, h, angle)
        self._draw_cast(p, quad, angle, w, h)
        self._draw_turning(p, top, quad, angle, w, h)
        p.end()

    @staticmethod
    def _draw_flat(p: QPainter, pixmap, w: float, h: float):
        p.drawPixmap(QRectF(0, 0, w, h), pixmap, QRectF(0, 0, pixmap.width(), pixmap.height()))

    @staticmethod
    def _draw_cast(p: QPainter, quad, angle: float, w: float, h: float):
        """Sombra suave na página de baixo, logo à direita da borda que se levanta."""
        alpha = flipmath.cast_alpha(angle)
        if alpha <= 0:
            return
        edge = max(quad[1][0], quad[2][0])
        width = flipmath.CAST_WIDTH * w
        grad = QLinearGradient(edge, 0, edge + width, 0)
        grad.setColorAt(0.0, QColor(0, 0, 0, alpha))
        grad.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.fillRect(QRectF(edge, 0, width, h), grad)

    @staticmethod
    def _draw_turning(p: QPainter, pixmap, quad, angle: float, w: float, h: float):
        if flipmath.is_edge_on(angle):
            return
        try:
            matrix = qt_matrix([(0, 0), (w, 0), (w, h), (0, h)], quad)
        except ValueError:   # quadrilátero degenerado: nesse quadro só não desenha a página
            return
        p.save()
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setTransform(QTransform(*matrix))
        p.drawPixmap(QRectF(0, 0, w, h), pixmap, QRectF(0, 0, pixmap.width(), pixmap.height()))
        p.restore()
        shade = flipmath.shade_alpha(angle)
        if shade > 0:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, shade))
            p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in quad]))
