"""Camada transparente por cima da área de leitura: cor fosca (sobrecarga sensorial) e régua de foco.

Não recebe cliques (tudo passa para o livro embaixo). A régua segue o mouse; as setas ↑ ↓ (ligadas pela
janela) a movem, e o mouse volta a controlá-la quando anda de novo.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QPainter
from PySide6.QtWidgets import QWidget

from . import neuro


class ReadingOverlay(QWidget):
    scroll_requested = Signal(int)   # a régua chegou na borda: rolar a página (px; negativo = para cima)

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.NoFocus)
        self._tint: tuple | None = None
        self._ruler_on = False
        self._opacity = neuro.RULER_OPACITY_DEFAULT
        self._height = neuro.RULER_HEIGHT_DEFAULT
        self._style = "band"
        self._state = neuro.RulerState()
        self._reading = False
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._poll_mouse)
        parent.installEventFilter(self)   # acompanha o tamanho da área de leitura
        self.setGeometry(parent.rect())
        self.hide()

    # ---- configuração
    def set_tint(self, rgba: tuple | None):
        self._tint = rgba
        self._refresh()

    def set_ruler(self, on: bool, opacity: int, height: int, style: str):
        self._ruler_on = bool(on)
        self._opacity, self._height, self._style = int(opacity), int(height), style
        self._refresh()

    def set_reading(self, reading: bool):
        """Só aparece enquanto um livro está aberto."""
        self._reading = bool(reading)
        self._refresh()

    def active(self) -> bool:
        return self._reading and (self._tint is not None or self._ruler_on)

    def _refresh(self):
        if self.active():
            self.setGeometry(self.parentWidget().rect())
            self.show()
            self.raise_()
        else:
            self.hide()
        if self._ruler_on and self._reading:
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()
        self.update()

    # ---- régua
    def step(self, direction: int):
        """Seta ↑ (-1) ou ↓ (+1): move a régua; nas bordas pede para rolar a página."""
        if not (self._ruler_on and self._reading):
            return
        scroll = self._state.on_key(direction, self._height, self.height())
        if scroll:
            self.scroll_requested.emit(scroll)
        self.update()

    def _poll_mouse(self):
        pos = self.mapFromGlobal(QCursor.pos())
        if self.rect().contains(pos) and self._state.on_mouse(pos.y()):
            self.update()

    # ---- pintura e eventos
    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if obj is self.parentWidget() and event.type() == QEvent.Resize:
            self.setGeometry(self.parentWidget().rect())
        return False

    def paintEvent(self, _event):
        p = QPainter(self)
        if self._tint is not None:
            p.fillRect(self.rect(), QColor(*self._tint))
        if self._ruler_on:
            top, h = self._state.band(self._height, self.height())
            alpha = round(255 * self._opacity / 100)
            if self._style == "focus":   # escurece tudo, menos a faixa
                shade = QColor(0, 0, 0, alpha)
                p.fillRect(0, 0, self.width(), top, shade)
                p.fillRect(0, top + h, self.width(), self.height() - top - h, shade)
            else:                         # barra cinza translúcida sobre a linha
                p.fillRect(0, top, self.width(), h, QColor(128, 128, 128, alpha))
        p.end()
