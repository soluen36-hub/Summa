"""Capa desenhada uma vez numa imagem (usada pela galeria 3D e pela estante de coleções).

A galeria e a estante só transformam (inclinam, espelham, escurecem) essa imagem na hora de pintar, então o custo
por quadro é pequeno e a capa tem o mesmo visual do cartão da biblioteca: cantos arredondados, selo do formato e
barra de progresso.
"""
from __future__ import annotations

import hashlib

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPixmap

from .i18n import tr

DENSITY = 1.5          # a imagem tem 1,5× a resolução do tamanho mostrado (fica nítida ao inclinar)
RADIUS = 10


def status_text(progress: float) -> str:
    """"Novo", "Lido 42%" ou "Concluído", como no cartão da biblioteca."""
    if progress >= 0.98:
        return tr("lib.status_done")
    if progress <= 0.005:
        return tr("lib.status_new")
    return tr("lib.status_read", pct=round(progress * 100))


def face_path(w: float, h: float) -> QPainterPath:
    """Contorno arredondado da capa nas coordenadas da imagem (para escurecer só a capa, sem os cantos)."""
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, w, h), RADIUS * DENSITY, RADIUS * DENSITY)
    return path


def _paint_placeholder(p: QPainter, rect: QRectF, title: str, ext: str):
    hue = int(hashlib.md5(title.encode("utf-8")).hexdigest()[:6], 16) % 360
    grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
    grad.setColorAt(0.0, QColor.fromHsl(hue, 120, 110))
    grad.setColorAt(1.0, QColor.fromHsl((hue + 30) % 360, 130, 70))
    p.fillRect(rect, QBrush(grad))
    font = QFont()
    font.setPointSize(24)
    font.setBold(True)
    p.setFont(font)
    p.setPen(QColor(255, 255, 255, 210))
    p.drawText(rect, Qt.AlignCenter, ext)


def render_face(pm: QPixmap | None, title: str, ext: str, progress: float, w: int, h: int, accent: str) -> QPixmap:
    """Imagem da capa de tamanho w×h (mostrado), com `DENSITY` vezes mais pixels."""
    face = QPixmap(max(1, round(w * DENSITY)), max(1, round(h * DENSITY)))
    face.fill(Qt.transparent)
    p = QPainter(face)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
    p.scale(DENSITY, DENSITY)
    rect = QRectF(0, 0, w, h)
    clip = QPainterPath()
    clip.addRoundedRect(rect, RADIUS, RADIUS)
    p.setClipPath(clip)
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
        _paint_placeholder(p, rect, title, ext)
    if progress > 0.005:
        bar = QRectF(0, h - 5, w, 5)
        p.fillRect(bar, QColor(0, 0, 0, 120))
        p.fillRect(QRectF(0, h - 5, w * min(1.0, progress), 5), QColor(accent))
    p.setClipping(False)
    badge_font = QFont()
    badge_font.setPointSize(8)
    badge_font.setBold(True)
    p.setFont(badge_font)
    pill_w = QFontMetrics(badge_font).horizontalAdvance(ext) + 16
    pill = QRectF(8, 8, pill_w, 20)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(0, 0, 0, 150))
    p.drawRoundedRect(pill, 10, 10)
    p.setPen(QColor("#ffffff"))
    p.drawText(pill, Qt.AlignCenter, ext)
    p.end()
    return face


def average_rgb(pm: QPixmap | None) -> tuple[int, int, int] | None:
    """Cor média da capa (para pintar a lombada do livro); None se não houver imagem."""
    if pm is None or pm.isNull():
        return None
    c = pm.toImage().scaled(1, 1, Qt.IgnoreAspectRatio, Qt.SmoothTransformation).pixelColor(0, 0)
    return c.red(), c.green(), c.blue()
