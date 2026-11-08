"""Símbolos de texto (Unicode) usados nos botões, no lugar de emojis coloridos.

Fonte única: para trocar um símbolo, mude só aqui. Todos são caracteres lineares que seguem a
cor do texto do tema. Os que também existem como emoji levam o seletor U+FE0E ("estilo texto"),
para o Windows não desenhá-los coloridos. Os testes impedem a entrada de emojis.
"""
from __future__ import annotations

TEXT_STYLE = "︎"

ICON = {
    "open": "⇨",          # abrir arquivo
    "library": "←",       # voltar para a biblioteca
    "settings": "⚙" + TEXT_STYLE,
    "collection": "⊞",    # criar coleção
    "edit": "✎",
    "ruler": "▬",
    "delete": "✕",
    "shortcuts": "⌨" + TEXT_STYLE,
    "prev": "←",
    "next": "→",
    "rotate_left": "↺",
    "rotate_right": "↻",
    "zoom_out": "−",
    "zoom_in": "+",
    "fit_page": "▢",
    "fit_width": "↔",
    "theme_light": "☼",
    "theme_dark": "☽",
    "theme_sepia": "¶",
    "theme_green": "›_",
    "theme_custom": "◈",
    "accessibility": "◐",
    "language": "⊕",       # símbolo da Terra, para a aba Idioma
}


def with_icon(name: str, text: str = "") -> str:
    """'⇨  Abrir arquivo…': símbolo e texto separados por dois espaços (só o símbolo se sem texto)."""
    return f"{ICON[name]}  {text}" if text else ICON[name]
