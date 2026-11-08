"""Virada de página em 3D (sem Qt, testável): tempo, ângulo, perspectiva e sombras.

A página que vira é presa pela borda esquerda (a "lombada"): a borda direita sobe em direção a quem lê e a página
vai ficando de lado, até sumir, deixando a outra à vista. Ao voltar, o movimento é o mesmo ao contrário.
O Qt só desenha o que é calculado aqui.
"""
from __future__ import annotations

import math

from .projection import Quad, clamp, project_point, smoothstep

DURATION_MS = 420          # duração da virada
MIN_GAP_MS = 250           # trocas de página mais próximas que isso (tecla segurada) não animam
MAX_ANGLE = 90.0           # a página termina de lado (invisível)
FOCAL_FACTOR = 2.2         # distância da "câmera" em múltiplos do maior lado: menor = perspectiva mais forte
EDGE_ON = 89.0             # a partir daqui a página é uma linha: não se desenha
MAX_SHADE = 150            # escurecimento máximo da página que vira (0-255)
MAX_CAST = 120             # sombra máxima lançada na página de baixo (0-255)
CAST_WIDTH = 0.28          # largura da sombra, em fração da largura da página


def progress(elapsed_ms, duration_ms: int = DURATION_MS) -> float:
    """Quanto da animação já passou (0 a 1). Valor estranho (None, NaN, negativo) vira 0 ou 1 sem travar."""
    try:
        t = float(elapsed_ms) / float(duration_ms)
    except (TypeError, ValueError, ZeroDivisionError):
        return 1.0
    if math.isnan(t):
        return 1.0
    return clamp(t, 0.0, 1.0)


def flip_angle(t: float, direction: int) -> float:
    """Ângulo (graus) da página que vira. Avançar: 0 -> 90. Voltar: 90 -> 0."""
    e = smoothstep(t)
    return MAX_ANGLE * (e if direction >= 0 else 1.0 - e)


def focal_for(width: float, height: float) -> float:
    return max(1.0, FOCAL_FACTOR * max(width, height))


def page_quad(width: float, height: float, angle: float) -> Quad:
    """Cantos (topo-esq, topo-dir, baixo-dir, baixo-esq) da página girada `angle` graus em torno da borda esquerda."""
    a = math.radians(clamp(angle, 0.0, MAX_ANGLE))
    cos_a, sin_a = math.cos(a), math.sin(a)
    focal = focal_for(width, height)
    cy = height / 2.0
    corners = ((0.0, -cy), (width, -cy), (width, cy), (0.0, cy))
    return [project_point(x * cos_a, y, x * sin_a, 0.0, cy, focal) for x, y in corners]


def is_edge_on(angle: float) -> bool:
    return angle >= EDGE_ON


def shade_alpha(angle: float) -> int:
    """Escurecimento da página que vira: 0 deitada, mais escura quanto mais de lado."""
    return round(MAX_SHADE * smoothstep(angle / MAX_ANGLE) ** 1.3)


def cast_alpha(angle: float) -> int:
    """Sombra que a página que vira lança na de baixo: forte no começo, some quando ela já saiu."""
    return round(MAX_CAST * math.sin(math.radians(clamp(angle, 0.0, MAX_ANGLE))) ** 0.8)


def should_animate(enabled: bool, old_index: int, new_index: int, visible: bool, busy: bool, has_page: bool) -> bool:
    """Só anima a troca para a página vizinha, com a leitura à vista, sem outra virada em curso e com uma página na tela."""
    return bool(enabled and visible and has_page and not busy and abs(new_index - old_index) == 1)
