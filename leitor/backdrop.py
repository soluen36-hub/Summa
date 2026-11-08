"""Fundo da janela: cor do tema e, se o usuário escolheu, uma foto (com escurecimento) atrás dos painéis."""
from __future__ import annotations

import logging

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import QWidget

from . import viewmath

log = logging.getLogger(__name__)
MAX_SIDE = 2560   # fotos maiores são reduzidas uma vez ao abrir (memória e velocidade)


class BackdropWidget(QWidget):
    """Widget raiz: pinta a cor de fundo e a foto; os painéis translúcidos ficam por cima."""

    def __init__(self):
        super().__init__()
        self.setObjectName("root")
        self._color = QColor("#000000")
        self._photo: QPixmap | None = None
        self._dim = 0

    def set_backdrop(self, color: str, path: str = "", dim_percent: int = 0) -> bool:
        """Define cor, foto e escurecimento. Devolve False se a foto pedida não pôde ser aberta."""
        self._color = QColor(color)
        self._dim = max(0, min(100, int(dim_percent)))
        ok = True
        if not path:
            self._photo = None
        elif getattr(self, "_photo_path", None) != path or self._photo is None:
            pixmap = QPixmap(path)
            if pixmap.isNull():
                log.warning("Não foi possível abrir a imagem de fundo: %s", path)
                self._photo, ok = None, False
            else:
                if max(pixmap.width(), pixmap.height()) > MAX_SIDE:
                    pixmap = pixmap.scaled(MAX_SIDE, MAX_SIDE, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                self._photo = pixmap
        self._photo_path = path if self._photo is not None else ""
        self.update()
        return ok

    def has_photo(self) -> bool:
        return self._photo is not None

    def paintEvent(self, _event):
        p = QPainter(self)
        p.fillRect(self.rect(), self._color)
        if self._photo is not None:
            x, y, w, h = viewmath.cover_rect(self._photo.width(), self._photo.height(), self.width(), self.height())
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawPixmap(QRectF(self.rect()), self._photo, QRectF(x, y, w, h))
            if self._dim:
                p.fillRect(self.rect(), QColor(0, 0, 0, round(255 * self._dim / 100)))
        p.end()
