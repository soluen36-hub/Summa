"""Filtros para daltonismo (sem Qt, testável).

O filtro CORRIGE as cores para ajudar a distinguir o que a pessoa não separa bem (daltonização), em vez de
só mostrar como um daltônico enxerga. Para cada tipo:
  1. simula a visão dicromata com a matriz de Machado et al. (2009), severidade 1.0;
  2. calcula o que se perde (original − simulado);
  3. empurra essa diferença para os canais que a pessoa enxerga.
Tudo isso é linear e vira UMA matriz 3×3 por tipo, aplicada à imagem inteira de uma vez.
A matriz é aplicada direto nos valores sRGB de 8 bits (sem converter para luz linear): é rápido e basta para ajudar.
"""
from __future__ import annotations

from .colors import format_color, parse_color

NONE = "none"
KINDS = ("none", "protanopia", "deuteranopia", "tritanopia")

IDENTITY = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))

# Simulação (Machado, Oliveira e Fernandes, 2009), severidade 1.0
SIMULATE = {
    "protanopia": ((0.152286, 1.052583, -0.204868), (0.114503, 0.786281, 0.099216), (-0.003882, -0.048116, 1.051998)),
    "deuteranopia": ((0.367322, 0.860646, -0.227968), (0.280085, 0.672501, 0.047413), (-0.011820, 0.042940, 0.968881)),
    "tritanopia": ((1.255528, -0.076749, -0.178779), (-0.078411, 0.930809, 0.147602), (0.004733, 0.691367, 0.303900)),
}

# Para onde vai o erro: protanopia/deuteranopia perdem verde-vermelho (vai para verde e azul); tritanopia, azul-amarelo
SHIFT = {
    "protanopia": ((0.0, 0.0, 0.0), (0.7, 1.0, 0.0), (0.7, 0.0, 1.0)),
    "deuteranopia": ((0.0, 0.0, 0.0), (0.7, 1.0, 0.0), (0.7, 0.0, 1.0)),
    "tritanopia": ((1.0, 0.0, 0.7), (0.0, 1.0, 0.7), (0.0, 0.0, 0.0)),
}


def _mul(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def _sub(a, b):
    return tuple(tuple(a[i][j] - b[i][j] for j in range(3)) for i in range(3))


def _add(a, b):
    return tuple(tuple(a[i][j] + b[i][j] for j in range(3)) for i in range(3))


def normalize_strength(value) -> float:
    """Intensidade de 0 a 1 (aceita 0..100 ou 0..1); inválido vira 1."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return 1.0
    if v != v or v in (float("inf"), float("-inf")):
        return 1.0
    if v > 1.0:
        v /= 100.0
    return max(0.0, min(1.0, v))


def correction_matrix(kind: str, strength=1.0):
    """Matriz 3×3 da correção: identidade + intensidade × (correção − identidade)."""
    if kind not in SIMULATE:
        return IDENTITY
    t = normalize_strength(strength)
    full = _add(IDENTITY, _mul(SHIFT[kind], _sub(IDENTITY, SIMULATE[kind])))
    delta = tuple(tuple(t * (full[i][j] - IDENTITY[i][j]) for j in range(3)) for i in range(3))
    return _add(IDENTITY, delta)


def simulation_matrix(kind: str, strength=1.0):
    """Como um daltônico vê (para comparar); intensidade 1 = dicromacia completa."""
    if kind not in SIMULATE:
        return IDENTITY
    t = normalize_strength(strength)
    delta = tuple(tuple(t * (SIMULATE[kind][i][j] - IDENTITY[i][j]) for j in range(3)) for i in range(3))
    return _add(IDENTITY, delta)


def is_active(kind: str, strength=1.0) -> bool:
    return kind in SIMULATE and normalize_strength(strength) > 0.0


def matrix12(kind: str, strength=1.0) -> tuple:
    """Os 12 números que o Pillow espera em `Image.convert("RGB", matriz)` (a coluna extra é 0)."""
    m = correction_matrix(kind, strength)
    return tuple(v for row in m for v in (*row, 0.0))


def transform_rgb(rgb, kind: str, strength=1.0, matrix=None):
    m = matrix or correction_matrix(kind, strength)
    return tuple(max(0, min(255, round(sum(m[i][j] * rgb[j] for j in range(3))))) for i in range(3))


def transform_color(color: str, kind: str, strength=1.0) -> str:
    """Aplica o filtro a uma cor '#rrggbb'/'#aarrggbb' mantendo a transparência."""
    parsed = parse_color(color)
    if parsed is None or not is_active(kind, strength):
        return color
    r, g, b = transform_rgb(parsed[:3], kind, strength)
    return format_color(r, g, b, parsed[3])


def apply_pil(image, kind: str, strength=1.0):
    """Aplica o filtro a uma imagem do Pillow (RGB). Devolve a mesma imagem se não houver filtro."""
    if not is_active(kind, strength):
        return image
    return image.convert("RGB").convert("RGB", matrix12(kind, strength))
