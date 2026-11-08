"""Widgets genéricos reutilizáveis.
"""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter
from PySide6.QtWidgets import QMessageBox, QPushButton

from .i18n import tr
from .icons import ICON, with_icon

from .theme import THEME, darken, mix


def wrap_two_lines(text: str, fm: QFontMetrics, width: int) -> tuple[str, str]:
    """Quebra o texto em até duas linhas que cabem em `width` px (a segunda termina em "…" se sobrar)."""
    words = text.split()
    line1, i = "", 0
    while i < len(words):
        trial = (line1 + " " + words[i]).strip()
        if line1 and fm.horizontalAdvance(trial) > width:
            break
        line1 = trial
        i += 1
    rest = " ".join(words[i:])
    return (
        fm.elidedText(line1, Qt.ElideRight, width),
        fm.elidedText(rest, Qt.ElideRight, width) if rest else "",
    )


# --------------------------------------------------------------------------
# Botão arredondado com transição suave de cor ao passar o mouse
# (o QSS não tem animações, então a cor é interpolada e desenhada aqui)
# --------------------------------------------------------------------------
class AnimatedButton(QPushButton):
    RADIUS = 11

    def __init__(self, text: str = "", primary: bool = False):
        super().__init__(text)
        self.primary = primary
        self._t = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(170)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.setMinimumHeight(40)

    def _on_anim(self, value):
        self._t = float(value)
        self.update()

    def _animate_to(self, end: float):
        self._anim.stop()
        self._anim.setStartValue(self._t)
        self._anim.setEndValue(end)
        self._anim.start()

    def enterEvent(self, event):
        if self.isEnabled():
            self._animate_to(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._animate_to(0.0)
        super().leaveEvent(event)

    def paintEvent(self, _event):
        c = THEME["c"]
        if self.primary:
            base, hover, fg = c["accent"], c["accent_hover"], c["btn_text"]
        else:
            base, hover, fg = c["side_btn"], c["side_hover"], c["side_text"]

        if not self.isEnabled():
            bg = QColor(c["side_hover"] if self.primary else c["side_btn"])
            fg = c["side_muted"]
        else:
            bg = mix(base, hover, self._t)
            if self.isDown():
                bg = darken(bg, 0.18)

        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(QRectF(self.rect()), self.RADIUS, self.RADIUS)
        font = QFont(self.font())
        font.setBold(self.primary)
        p.setFont(font)
        p.setPen(QColor(fg))
        p.drawText(self.rect(), Qt.AlignCenter, self.text())
        p.end()


class LinkButton(QPushButton):
    """Ação em texto limpo, como os links da tela inicial do SumatraPDF: '⇨  Abrir arquivo…'.

    O visual vem do QSS (`QPushButton#link`), então acompanha o tema ativo.
    """

    def __init__(self, icon: str, text: str = "", tip: str = ""):
        super().__init__("", objectName="link")
        self._icon = icon
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.setFlat(True)
        self.set_texts(text, tip)

    def set_texts(self, text: str, tip: str = ""):
        """Texto e dica no idioma ativo (chamado de novo quando o idioma muda)."""
        self.setText(with_icon(self._icon, text) if text else ICON[self._icon])
        self.setToolTip(tip)


def ask_yes_no(parent, title: str, text: str) -> bool:
    """Pergunta com botões Sim/Não no idioma do programa (o padrão é Não)."""
    box = QMessageBox(QMessageBox.Question, title, text, QMessageBox.NoButton, parent)
    yes = box.addButton(tr("common.yes"), QMessageBox.YesRole)
    no = box.addButton(tr("common.no"), QMessageBox.NoRole)
    box.setDefaultButton(no)
    box.exec()
    answer = box.clickedButton() is yes
    box.deleteLater()
    return answer


def notify(parent, kind: str, title: str, text: str) -> None:
    """Aviso ("info" ou "warning") com o botão OK no idioma do programa."""
    icon = QMessageBox.Warning if kind == "warning" else QMessageBox.Information
    box = QMessageBox(icon, title, text, QMessageBox.NoButton, parent)
    ok = box.addButton(tr("common.ok"), QMessageBox.AcceptRole)
    box.setDefaultButton(ok)
    box.exec()
    box.deleteLater()
