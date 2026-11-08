"""Constantes compartilhadas.
"""
from __future__ import annotations

import re

from . import formats
from .i18n import tr

APP_NAME = "Summa"  # nome oficial; as chaves do QSettings continuam "LeitorDeLivros/Leitor" para não perder os dados


def supported_filter() -> str:
    """Filtro da janela "Abrir arquivo" (os nomes dos grupos seguem o idioma da interface)."""
    return ";;".join(f"{tr(key) if key else 'PDF'} ({pattern})" for key, pattern in formats.filter_entries())


FONT_MIN, FONT_MAX, FONT_DEFAULT = 9, 32, 13
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}
COVER_EXTS = {".pdf", ".epub", ".cbz", ".cbr"}  # os demais formatos usam uma capa gerada
MAX_SAVED_POSITIONS = 50
MAX_LIBRARY = 60
THUMB_W = 360  # largura das miniaturas guardadas em cache (px)
PAGE_RE = re.compile(r"^— \S+ (\d+) —$")   # "— Página 3 —", "— Page 3 —", "— ページ 3 —"...
