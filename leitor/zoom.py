"""Contas de zoom, ajuste à janela e rotação das páginas (sem Qt, testável).

Convenção: o zoom é a porcentagem do tamanho natural da página (100% = pixels da imagem; para PDF,
96 dpi). Os modos "Ajustar na Largura" e "Ajustar na Página" calculam a largura sozinhos.
"""
from __future__ import annotations

FIT_WIDTH, FIT_PAGE, CUSTOM = "width", "page", "custom"

ZOOM_STEPS = (25, 33, 50, 66, 75, 100, 125, 150, 200, 300)
ZOOM_MIN, ZOOM_MAX = ZOOM_STEPS[0], ZOOM_STEPS[-1]


def next_zoom(current_pct: float, direction: int) -> int:
    """Próximo degrau de zoom acima (direction > 0) ou abaixo (direction < 0) do valor atual (em %)."""
    if direction > 0:
        for step in ZOOM_STEPS:
            if step > current_pct + 0.5:
                return step
        return ZOOM_MAX
    for step in reversed(ZOOM_STEPS):
        if step < current_pct - 0.5:
            return step
    return ZOOM_MIN


def normalize_rotation(degrees: int) -> int:
    """Leva qualquer ângulo para 0, 90, 180 ou 270."""
    return (round(degrees / 90) * 90) % 360


def rotated_size(width: float, height: float, rotation: int) -> tuple[float, float]:
    """Tamanho da página como aparece na tela depois de girada."""
    return (height, width) if rotation % 180 else (width, height)


def display_width(mode: str, view_w: float, view_h: float, native_w: float, native_h: float,
                  rotation: int = 0, zoom_pct: float = 100) -> float:
    """Largura (px lógicos) com que a página, já girada, aparece na tela."""
    shown_w, shown_h = rotated_size(native_w, native_h, rotation)
    if shown_w <= 0 or shown_h <= 0:
        return view_w
    if mode == FIT_PAGE:  # a página inteira cabe na janela, sem rolagem
        return min(view_w, view_h * shown_w / shown_h)
    if mode == FIT_WIDTH:
        return view_w
    return shown_w * zoom_pct / 100.0


def render_width(shown_w: float, native_w: float, native_h: float, rotation: int = 0) -> float:
    """Largura com que a página deve ser desenhada ANTES de girar, para aparecer com `shown_w` depois."""
    if rotation % 180 and native_h > 0:
        return shown_w * native_w / native_h
    return shown_w


def effective_zoom_pct(shown_w: float, native_w: float, native_h: float, rotation: int = 0) -> float:
    """Zoom (%) que corresponde à largura mostrada (usado ao dar zoom a partir de um modo de ajuste)."""
    natural_w = rotated_size(native_w, native_h, rotation)[0]
    return shown_w * 100.0 / natural_w if natural_w > 0 else 100.0


def zoom_label(mode: str, pct: float) -> str:
    if mode == FIT_PAGE:
        return "Ajustar na Página"
    if mode == FIT_WIDTH:
        return "Ajustar na Largura"
    return f"{round(pct)}%"
