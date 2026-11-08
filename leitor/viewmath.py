"""Contas do leitor de páginas (zoom, rotação, rolagem). Sem Qt: tudo aqui é testável.

Vocabulário (igual ao SumatraPDF):
  "width"  = ajustar à largura da janela
  "page"   = ajustar a página inteira na janela
  "actual" = tamanho real (100%)
  "custom" = zoom escolhido pelo usuário (fator em relação ao tamanho real)
"""
from __future__ import annotations

import math

from .i18n import tr

FIT_MODES = ("width", "page", "actual", "custom")

ZOOM_MIN, ZOOM_MAX = 0.10, 8.0
# Degraus do zoom (como no Sumatra): 10% … 800%
ZOOM_LEVELS = (0.10, 0.125, 0.25, 0.33, 0.50, 0.64, 0.70, 0.85, 1.0,
               1.25, 1.50, 2.0, 3.0, 4.0, 6.0, 8.0)

MAX_RENDER_PIXELS = 40_000_000   # teto de pixels de uma página desenhada (~160 MB em RGBA)
MAX_FIT_SCALE = 20.0             # ajustar à janela nunca amplia mais que isso (imagens minúsculas)
SCROLL_FRACTION = 0.9            # Espaço rola 90% da altura visível (sobra uma faixa de contexto)


def rotated_size(width: float, height: float, rotation: int) -> tuple[float, float]:
    """Tamanho da página depois de girar `rotation` graus (múltiplos de 90)."""
    if rotation % 180 == 90:
        return height, width
    return width, height


def fit_scale(mode: str, width: float, height: float, view_w: float, view_h: float,
              custom: float = 1.0) -> float:
    """Fator de escala (1.0 = tamanho real) para a página `width` x `height` (já girada)."""
    if width <= 0 or height <= 0 or view_w <= 0 or view_h <= 0:
        return 1.0
    if mode == "width":
        scale = view_w / width
    elif mode == "page":
        scale = min(view_w / width, view_h / height)
    elif mode == "actual":
        return 1.0
    else:  # "custom" (ou valor desconhecido)
        scale = custom
        if not math.isfinite(scale) or scale <= 0:
            return 1.0
        return max(ZOOM_MIN, min(ZOOM_MAX, scale))
    return max(0.01, min(MAX_FIT_SCALE, scale))


def cap_scale(scale: float, width: float, height: float, dpr: float = 1.0,
              max_pixels: int = MAX_RENDER_PIXELS) -> float:
    """Reduz `scale` se a página desenhada passasse de `max_pixels` (evita estourar a memória)."""
    if width <= 0 or height <= 0:
        return scale
    pixels = (width * scale * dpr) * (height * scale * dpr)
    if pixels <= max_pixels:
        return scale
    return math.sqrt(max_pixels / (width * height)) / dpr


def next_zoom(scale: float, direction: int) -> float:
    """Próximo degrau de zoom acima (direction > 0) ou abaixo (direction < 0) de `scale`."""
    eps = 1e-3
    if direction > 0:
        for level in ZOOM_LEVELS:
            if level > scale + eps:
                return level
        return ZOOM_LEVELS[-1]
    for level in reversed(ZOOM_LEVELS):
        if level < scale - eps:
            return level
    return ZOOM_LEVELS[0]


def zoom_label(mode: str, scale: float) -> str:
    """Texto do aviso que aparece no canto da tela (ex.: "Zoom: Ajustar na Página")."""
    if mode == "page":
        return tr("view.zoom_page")
    if mode == "width":
        return tr("view.zoom_width")
    return tr("view.zoom_pct", pct=round(scale * 100))


def space_action(value: int, maximum: int, viewport_h: int, forward: bool) -> tuple[str, int]:
    """O que fazer ao apertar Espaço (forward) ou Shift+Espaço.

    Devolve ("scroll", novo_valor) para rolar uma tela, ou ("page", +1/-1) quando já está no fim/início.
    """
    step = max(1, int(viewport_h * SCROLL_FRACTION))
    if forward:
        if value >= maximum:
            return "page", 1
        return "scroll", min(maximum, value + step)
    if value <= 0:
        return "page", -1
    return "scroll", max(0, value - step)


def scroll_fraction(value: int, maximum: int) -> float:
    """Posição da barra de rolagem como fração de 0 a 1 (0 quando não há o que rolar)."""
    if maximum <= 0:
        return 0.0
    return max(0.0, min(1.0, value / maximum))


def cover_rect(img_w: float, img_h: float, box_w: float, box_h: float) -> tuple[float, float, float, float]:
    """Parte da imagem (x, y, largura, altura) que preenche a caixa toda sem distorcer, centralizada (como 'cover')."""
    if img_w <= 0 or img_h <= 0 or box_w <= 0 or box_h <= 0:
        return (0.0, 0.0, max(0.0, img_w), max(0.0, img_h))
    box_ratio = box_w / box_h
    if img_w / img_h > box_ratio:      # imagem mais larga que a caixa: corta dos lados
        w = img_h * box_ratio
        return ((img_w - w) / 2, 0.0, w, img_h)
    h = img_w / box_ratio              # mais alta: corta em cima e embaixo
    return (0.0, (img_h - h) / 2, img_w, h)
