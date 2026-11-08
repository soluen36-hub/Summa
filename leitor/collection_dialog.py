"""Janela para criar ou editar uma coleção: nome + escolha dos livros (caixas de seleção)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout,
)

from . import colecoes
from .i18n import tr, trn
from .widgets import AnimatedButton


class CollectionDialog(QDialog):
    """`books`: [(caminho, título)] de toda a biblioteca; `checked`: caminhos já na coleção."""

    def __init__(self, parent, books, name: str = "", checked=(), editing: bool = False):
        super().__init__(parent)
        self.setObjectName("settings")  # reaproveita o visual escuro da janela de configurações
        self.setWindowTitle(tr("col.edit_title" if editing else "col.create_title"))
        self.setMinimumWidth(460)
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 20)
        root.setSpacing(10)
        root.addWidget(QLabel(tr("col.edit_title" if editing else "col.create_title"), objectName="settitle"))
        intro = QLabel(tr("col.intro"), objectName="setvalue")
        intro.setWordWrap(True)
        root.addWidget(intro)

        root.addWidget(QLabel(tr("col.name"), objectName="section"))
        self.name = QLineEdit(name)
        self.name.setMaxLength(colecoes.MAX_NAME)
        self.name.setPlaceholderText(tr("col.placeholder"))
        self.name.textChanged.connect(self._update_ok)
        root.addWidget(self.name)

        root.addWidget(QLabel(tr("col.books"), objectName="section"))
        self.list = QListWidget()
        self.list.setSelectionMode(QListWidget.NoSelection)
        self.list.setMinimumHeight(230)
        chosen = set(checked)
        for path, title in sorted(books, key=lambda b: colecoes.natural_key(b[1])):
            item = QListWidgetItem(title)
            item.setData(Qt.UserRole, path)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if path in chosen else Qt.Unchecked)
            self.list.addItem(item)
        root.addWidget(self.list, 1)
        self.hint = QLabel("", objectName="setvalue")
        root.addWidget(self.hint)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = AnimatedButton(tr("common.cancel"))
        cancel.setFixedWidth(110)
        cancel.clicked.connect(self.reject)
        self.ok = AnimatedButton(tr("common.save" if editing else "common.create"), primary=True)
        self.ok.setFixedWidth(110)
        self.ok.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(self.ok)
        root.addLayout(buttons)
        self.list.itemChanged.connect(lambda _i: self._update_hint())
        self._update_hint()
        self._update_ok()

    def _update_ok(self):
        self.ok.setEnabled(bool(colecoes.clean_name(self.name.text())))

    def _update_hint(self):
        n = len(self.selected_paths())
        self.hint.setText(tr("col.none_checked") if n == 0 else trn("col.checked", n))

    def selected_paths(self) -> list[str]:
        return [
            self.list.item(i).data(Qt.UserRole)
            for i in range(self.list.count())
            if self.list.item(i).checkState() == Qt.Checked
        ]

    def values(self) -> tuple[str, list[str]]:
        return colecoes.clean_name(self.name.text()), self.selected_paths()
