"""Criar cor personalizada: fundo (com transparência), texto e destaque, com o seletor de cores do Qt.

Cada escolha é aplicada ao vivo (sinal `changed`); Cancelar devolve o que estava antes.
"""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QColorDialog, QDialog, QHBoxLayout, QLabel, QVBoxLayout

from . import colors
from .i18n import tr
from .palettes import CUSTOM_DEFAULTS, colors_for
from .widgets import AnimatedButton

ROWS = (
    ("custom_bg", "cc.bg", True, "cc.bg_hint"),      # (chave, texto, aceita transparência, dica)
    ("custom_text", "cc.text", False, ""),
    ("custom_accent", "cc.accent", False, ""),
)
DEFAULT_KEYS = {"custom_bg": "bg", "custom_text": "text", "custom_accent": "accent"}


def _to_qcolor(value: str) -> QColor:
    r, g, b, a = colors.parse_color(value) or (0, 0, 0, 255)
    return QColor(r, g, b, a)


class CustomColorDialog(QDialog):
    changed = Signal(str, object)   # chave da preferência, novo valor

    def __init__(self, parent, values: dict):
        super().__init__(parent)
        self.setObjectName("settings")
        self.setWindowTitle(tr("cc.title"))
        self.setMinimumWidth(480)
        self._original = dict(values)
        self._values = {k: colors.normalize_color(values.get(k), CUSTOM_DEFAULTS[DEFAULT_KEYS[k]]) for k, *_ in ROWS}
        self._buttons: dict[str, AnimatedButton] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 20)
        root.setSpacing(12)
        root.addWidget(QLabel(tr("cc.title"), objectName="settitle"))
        intro = QLabel(tr("cc.intro"), objectName="setvalue")
        intro.setWordWrap(True)
        root.addWidget(intro)

        for key, label, with_alpha, hint in ROWS:
            row = QHBoxLayout()
            row.setSpacing(12)
            name = QLabel(tr(label))
            name.setMinimumWidth(190)
            name.setWordWrap(True)
            button = AnimatedButton("")
            button.setMinimumWidth(170)
            button.clicked.connect(lambda _=False, k=key, a=with_alpha: self._pick(k, a))
            self._buttons[key] = button
            row.addWidget(name)
            row.addWidget(button, 1)
            root.addLayout(row)
            if hint:
                note = QLabel(tr(hint), objectName="setvalue")
                note.setWordWrap(True)
                root.addWidget(note)

        self.contrast_label = QLabel("", objectName="setvalue")
        self.contrast_label.setWordWrap(True)
        root.addWidget(self.contrast_label)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        btn_reset = AnimatedButton(tr("cc.reset"))
        btn_reset.clicked.connect(self._reset)
        btn_cancel = AnimatedButton(tr("common.cancel"))
        btn_cancel.clicked.connect(self.reject)
        btn_ok = AnimatedButton(tr("common.apply"), primary=True)
        btn_ok.setMinimumWidth(110)
        btn_ok.clicked.connect(self.accept)
        footer.addWidget(btn_reset)
        footer.addStretch(1)
        footer.addWidget(btn_cancel)
        footer.addWidget(btn_ok)
        root.addLayout(footer)
        self._refresh()

    # ---- ações
    def _pick(self, key: str, with_alpha: bool):
        options = QColorDialog.DontUseNativeDialog  # o do Qt tem o controle de transparência em todos os sistemas
        if with_alpha:
            options |= QColorDialog.ShowAlphaChannel
        chosen = QColorDialog.getColor(_to_qcolor(self._values[key]), self, tr("cc.pick"), options)
        if not chosen.isValid():
            return
        alpha = chosen.alpha() if with_alpha else 255
        self._set(key, colors.format_color(chosen.red(), chosen.green(), chosen.blue(), alpha))

    def _set(self, key: str, value: str):
        self._values[key] = value
        self._refresh()
        self.changed.emit(key, value)
        self.changed.emit("theme", "custom")   # escolher uma cor passa a usar o tema personalizado

    def _reset(self):
        for key, *_ in ROWS:
            default = CUSTOM_DEFAULTS[DEFAULT_KEYS[key]]
            self._values[key] = default
            self.changed.emit(key, default)
        self.changed.emit("theme", "custom")
        self._refresh()

    def reject(self):
        for key, *_ in ROWS:
            if key in self._original:
                self.changed.emit(key, self._original[key])
        if "theme" in self._original:
            self.changed.emit("theme", self._original["theme"])
        super().reject()

    # ---- visual
    def _refresh(self):
        for key, _label, with_alpha, _hint in ROWS:
            value = self._values[key]
            text = value.upper()
            if with_alpha:
                text += "  ·  " + tr("cc.opaque", pct=colors.alpha_percent(value))
            fg = "#101218" if colors.luminance(colors.solid(value, "#808080")) > 0.4 else "#ffffff"
            button = self._buttons[key]
            button.setText(text)
            button.setStyleSheet(
                f"background: {colors.qss_color(value)}; color: {fg}; border: 1px solid #888888; border-radius: 8px;")
        palette = colors_for("custom", {"bg": self._values["custom_bg"], "text": self._values["custom_text"],
                                        "accent": self._values["custom_accent"]})
        ratio = colors.contrast(self._values["custom_text"], colors.solid(palette["card"], palette["window"]))
        if ratio < 4.5:
            self.contrast_label.setText(tr("cc.low_contrast", ratio=f"{ratio:.1f}"))
        else:
            self.contrast_label.setText(tr("cc.good_contrast", ratio=f"{ratio:.1f}"))
