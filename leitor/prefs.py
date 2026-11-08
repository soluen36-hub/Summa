"""Preferências do usuário: valores padrão, limites e validação (sem Qt, testável).

Toda preferência que vem do disco ou da janela de configurações passa por `normalize_pref`,
então um valor corrompido ou fora do intervalo nunca chega à interface.
"""
from __future__ import annotations

import math

from .constants import FONT_DEFAULT, FONT_MAX, FONT_MIN
from . import colorblind, i18n
from .colors import normalize_color
from .neuro import (
    OVERLAY_KEYS, OVERLAY_OPACITY_DEFAULT, OVERLAY_OPACITY_MAX, OVERLAY_OPACITY_MIN, RULER_HEIGHT_DEFAULT,
    RULER_HEIGHT_MAX, RULER_HEIGHT_MIN, RULER_OPACITY_DEFAULT, RULER_OPACITY_MAX, RULER_OPACITY_MIN, RULER_STYLES,
)
from .palettes import CUSTOM_DEFAULTS, DEFAULT_THEME, normalize_theme
from .viewmath import FIT_MODES, ZOOM_MAX, ZOOM_MIN

# Fontes oferecidas na janela de configurações (se a escolhida não existir no sistema,
# o Qt usa a próxima da lista de reserva definida em window._apply_font).
FONT_FAMILIES = [
    "Georgia", "Charter", "Noto Serif", "DejaVu Serif", "Palatino Linotype",
    "Segoe UI", "Arial", "Verdana", "Helvetica", "Noto Sans",
]

LINE_SPACING_MIN, LINE_SPACING_MAX = 120, 220   # em % da altura da linha
PANEL_OPACITY_MIN, PANEL_OPACITY_MAX = 20, 100
BG_DIM_MIN, BG_DIM_MAX = 0, 80
MAX_PATH_CHARS = 1024
TEXT_WIDTH_MIN, TEXT_WIDTH_MAX = 520, 1100      # largura máxima da coluna de texto (px)

DEFAULT_PREFS: dict = {
    "theme": DEFAULT_THEME,   # light, dark, sepia ou green (ver palettes.py)
    "font_size": FONT_DEFAULT,
    "font_family": FONT_FAMILIES[0],
    "line_spacing": 165,
    "text_width": 780,
    "justify": False,
    "custom_bg": CUSTOM_DEFAULTS["bg"],         # tema personalizado: fundo dos painéis ('#aarrggbb' = com transparência)
    "custom_text": CUSTOM_DEFAULTS["text"],
    "custom_accent": CUSTOM_DEFAULTS["accent"],
    "panel_opacity": 100,    # % de opacidade dos painéis (menos que 100 deixa a foto de fundo aparecer)
    "bg_image": "",          # caminho da foto de fundo da biblioteca ("" = nenhuma)
    "bg_dim": 30,            # % de escurecimento da foto, para o texto continuar legível
    "colorblind": "none",    # filtro de daltonismo: none, protanopia, deuteranopia, tritanopia
    "colorblind_strength": 100,
    "dyslexic_font": False,  # usa a fonte OpenDyslexic nos textos (se estiver disponível)
    "ruler_on": False,       # régua de foco ligada
    "ruler_style": "band",   # band (barra translúcida) ou focus (escurece o resto)
    "ruler_opacity": RULER_OPACITY_DEFAULT,
    "ruler_height": RULER_HEIGHT_DEFAULT,
    "overlay_color": "none", # camada de cor fosca sobre a página: none, blue, mint, pink, cream, lavender
    "overlay_opacity": OVERLAY_OPACITY_DEFAULT,
    "shelf_view": False,     # coleções como livros em pé numa prateleira (em vez de cartões largos)
    "gallery_3d": False,     # biblioteca em galeria 3D (capas em perspectiva) em vez da grade de cartões
    "reduce_motion": False,  # sem animações: capas e livros mudam de lugar na hora
    "page_flip": True,       # virada de página em 3D nos quadrinhos e PDFs em imagem (desligue nas Configurações)
    "language": "",          # idioma da interface (código de locales/*.json); "" = o idioma do sistema
    "pdf_mode": "auto",   # "auto": texto quando o PDF tem texto; "pages": sempre páginas em imagem
    "page_fit": "width",  # ajuste das páginas (quadrinhos e PDF em imagem): width, page, actual ou custom
    "page_zoom": 1.0,     # fator usado quando page_fit == "custom" (1.0 = tamanho real)
}

PDF_MODES = ["auto", "pages"]

_INT_LIMITS = {
    "font_size": (FONT_MIN, FONT_MAX),
    "line_spacing": (LINE_SPACING_MIN, LINE_SPACING_MAX),
    "text_width": (TEXT_WIDTH_MIN, TEXT_WIDTH_MAX),
    "panel_opacity": (PANEL_OPACITY_MIN, PANEL_OPACITY_MAX),
    "bg_dim": (BG_DIM_MIN, BG_DIM_MAX),
    "colorblind_strength": (0, 100),
    "ruler_opacity": (RULER_OPACITY_MIN, RULER_OPACITY_MAX),
    "ruler_height": (RULER_HEIGHT_MIN, RULER_HEIGHT_MAX),
    "overlay_opacity": (OVERLAY_OPACITY_MIN, OVERLAY_OPACITY_MAX),
}


def normalize_pref(key: str, value):
    """Converte `value` para o tipo certo da preferência `key` e o mantém dentro dos limites.

    Valor inválido (texto, None, fora da lista) vira o padrão da preferência.
    """
    if key not in DEFAULT_PREFS:
        raise KeyError(key)
    default = DEFAULT_PREFS[key]
    if key in _INT_LIMITS:
        lo, hi = _INT_LIMITS[key]
        try:
            return max(lo, min(hi, int(value)))
        except (TypeError, ValueError):
            return default
    if key == "font_family":
        return value if value in FONT_FAMILIES else default
    if key == "theme":
        return normalize_theme(value)
    if key in ("custom_bg", "custom_text", "custom_accent"):
        return normalize_color(value, default)
    if key == "colorblind":
        return value if value in colorblind.KINDS else default
    if key == "bg_image":
        return value.strip() if isinstance(value, str) and len(value) <= MAX_PATH_CHARS else default
    if key == "ruler_style":
        return value if value in RULER_STYLES else default
    if key == "overlay_color":
        return value if value in OVERLAY_KEYS else default
    if key == "language":
        return i18n.normalize(value)
    if key == "pdf_mode":
        return value if value in PDF_MODES else default
    if key == "page_fit":
        return value if value in FIT_MODES else default
    if key == "page_zoom":
        try:
            zoom = float(value)
        except (TypeError, ValueError):
            return default
        if not math.isfinite(zoom):  # NaN/inf viriam "esmagados" para o limite máximo
            return default
        return max(ZOOM_MIN, min(ZOOM_MAX, zoom))
    if isinstance(default, bool):  # justify (o QSettings pode devolver "true"/"false")
        if isinstance(value, str):
            return value.strip().lower() in ("1", "true", "yes", "sim")
        return bool(value)
    return default


def font_stack(family: str) -> list[str]:
    """Família escolhida primeiro, seguida das reservas (sem repetir)."""
    fallbacks = ["Georgia", "Charter", "Noto Serif", "DejaVu Serif", "serif"]
    stack = [family] + [f for f in fallbacks if f != family]
    return stack
