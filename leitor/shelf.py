"""Estante de coleções (sem Qt): largura das lombadas, encaixe na prateleira e animação do livro "puxado".

Cada volume é um livro em pé. Todos mostram a lombada; o que está sob o mouse é puxado para a frente e gira
(ver projection.box_faces), mostrando a capa em perspectiva ao lado da lombada.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass

from . import projection
from .projection import clamp, lerp, smoothstep

BOOK_H = 150.0           # altura do livro (px)
COVER_RATIO = 0.68       # largura da capa / altura
SPINE_MIN, SPINE_MAX = 24.0, 38.0
GAP = 2.0                # vão entre lombadas
MAX_BOOKS = 24
PULL_YAW = 52.0          # giro do livro puxado (graus)
PULL_LIFT = 8.0          # quanto ele sobe da prateleira (px)
PULL_FORWARD = 50.0      # quanto ele vem para a frente (px de profundidade)
FOCAL = 520.0


@dataclass(frozen=True)
class Slot:
    index: int
    x: float          # borda esquerda da lombada, sem o efeito do mouse
    width: float      # espessura da lombada


def spine_width(key: str) -> float:
    """Espessura da lombada, sempre a mesma para o mesmo livro (parece um livro "mais grosso" ou "mais fino")."""
    n = int(hashlib.md5(key.encode("utf-8")).hexdigest()[:6], 16) / 0xFFFFFF
    return round(lerp(SPINE_MIN, SPINE_MAX, n), 1)


def cover_width(height: float = BOOK_H) -> float:
    return height * COVER_RATIO


def pulled_geometry(thickness: float, t: float) -> tuple[float, float, float, float, float]:
    """Livro puxado no instante t (0 a 1): (giro, elevação, avanço, desvio da borda esquerda, largura extra).

    `desvio` é a posição da borda esquerda da lombada em relação ao centro do livro (para ancorá-la no lugar
    original, sem invadir o vizinho da esquerda); `extra` é quanto o livro fica mais largo do que a lombada.
    """
    e = hover_amount(t)
    yaw, lift, forward = PULL_YAW * e, PULL_LIFT * e, PULL_FORWARD * e
    faces = projection.box_faces(0.0, 0.0, thickness, cover_width(), BOOK_H, yaw, FOCAL, forward)
    xs = [pt[0] for face in faces.values() if face for pt in face]
    left, right = min(xs), max(xs)
    return yaw, lift, forward, left, max(0.0, (right - left) - thickness)


def max_pull_extra() -> float:
    """Maior largura extra que um livro puxado pode ocupar (reserva no fim da prateleira)."""
    return max(pulled_geometry(w, 1.0)[4] for w in (SPINE_MIN, SPINE_MAX))


def layout_books(keys: list[str], avail: float, reserve: float | None = None) -> tuple[list[Slot], int]:
    """Encaixa as lombadas em `avail` px, deixando `reserve` livre para o livro puxado.

    Devolve (lugares, quantos ficaram de fora). Se não couber, as lombadas encolhem até 70% antes de cortar.
    """
    reserve = max_pull_extra() if reserve is None else reserve
    room = max(0.0, avail - reserve)
    total_keys = len(keys)
    keys = keys[:MAX_BOOKS]
    widths = [spine_width(k) for k in keys]
    total = sum(widths) + GAP * max(0, len(widths) - 1)
    scale = 1.0
    if total > room and total > 0:
        scale = max(0.7, room / total)
    slots, x = [], 0.0
    for i, w in enumerate(widths):
        w *= scale
        if x + w > room + 1e-6:
            break
        slots.append(Slot(i, round(x, 2), round(w, 2)))
        x += w + GAP * scale
    return slots, total_keys - len(slots)


def hover_amount(t: float) -> float:
    """Curva suave do puxar (t de 0 a 1)."""
    return smoothstep(t)


def neighbor_shift(slot_index: int, pulled_index: int | None, extra: float) -> float:
    """Quanto o livro `slot_index` vai para a direita para dar lugar ao livro puxado (`extra` = largura extra dele agora)."""
    if pulled_index is None or slot_index <= pulled_index:
        return 0.0
    return extra


# --------------------------------------------------------------------------
# Cores da lombada
# --------------------------------------------------------------------------
def relative_luminance(rgb: tuple[int, int, int]) -> float:
    def lin(c: float) -> float:
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def readable_on(rgb: tuple[int, int, int]) -> tuple[int, int, int]:
    """Branco ou preto, o que tiver mais contraste sobre a cor da lombada (texto do título)."""
    lum = relative_luminance(rgb)
    white_contrast = 1.05 / (lum + 0.05)
    black_contrast = (lum + 0.05) / 0.05
    return (255, 255, 255) if white_contrast >= black_contrast else (0, 0, 0)


def shade(rgb: tuple[int, int, int], factor: float) -> tuple[int, int, int]:
    """Escurece (factor < 1) ou clareia (> 1) a cor."""
    if factor <= 1:
        return tuple(int(clamp(c * factor, 0, 255)) for c in rgb)
    return tuple(int(clamp(c + (255 - c) * (factor - 1), 0, 255)) for c in rgb)


def fallback_spine_rgb(key: str) -> tuple[int, int, int]:
    """Cor da lombada de um livro sem capa: o mesmo matiz que o cartão usa para o título."""
    import colorsys
    hue = (int(hashlib.md5(key.encode("utf-8")).hexdigest()[:6], 16) % 360) / 360
    r, g, b = colorsys.hls_to_rgb(hue, 0.36, 0.55)
    return int(r * 255), int(g * 255), int(b * 255)
