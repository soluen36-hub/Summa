"""Galeria 3D de capas (sem Qt): poses de cada capa, física do arraste e cores da galeria.

A galeria é um "coverflow": a capa em foco fica de frente, as vizinhas giram para o centro e recuam.
`item_pose(d)` diz como desenhar uma capa a `d` posições do foco (d = índice − posição atual, pode ser
fracionário durante a animação). O Qt só pega essas poses e desenha com QPainter e QTransform.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from . import colors
from .projection import clamp, smoothstep


@dataclass(frozen=True)
class GalleryParams:
    cover_w: float = 190.0         # tamanho da capa em foco (px)
    cover_h: float = 285.0
    center_gap: float = 0.78       # distância do foco à 1ª vizinha (em larguras de capa)
    side_gap: float = 0.30         # distância entre as vizinhas (em larguras de capa)
    max_yaw: float = 58.0          # giro das vizinhas (graus)
    push: float = 120.0            # quanto as vizinhas recuam (px de profundidade)
    push_extra: float = 40.0       # recuo adicional por posição além da 1ª
    focal: float = 900.0           # distância da câmera
    fade_start: float = 3.2        # a partir daqui as capas começam a sumir
    fade_len: float = 1.6
    radius: float = 5.0            # só desenha capas a menos de `radius` posições do foco

    def scaled(self, cover_h: float) -> "GalleryParams":
        """Mesmas proporções com a capa em foco de altura `cover_h` (a galeria acompanha o tamanho da janela)."""
        k = max(cover_h, 1.0) / self.cover_h
        return GalleryParams(self.cover_w * k, cover_h, self.center_gap, self.side_gap, self.max_yaw,
                             self.push * k, self.push_extra * k, self.focal * k, self.fade_start, self.fade_len,
                             self.radius)


@dataclass(frozen=True)
class Pose:
    x: float          # deslocamento horizontal do centro, em px, relativo ao centro da galeria
    yaw: float        # graus (ver projection.project_quad)
    push: float       # recuo em px
    alpha: float      # 0..1
    shade: float      # 0..1: 1 = cor original, menos = escurecida (capas laterais ficam na penumbra)
    z_order: float    # maior = desenha por cima


def item_pose(d: float, p: GalleryParams = GalleryParams()) -> Pose:
    a = abs(d)
    s = 1.0 if d > 0 else -1.0 if d < 0 else 0.0
    t = smoothstep(a)                                                 # 0 no foco, 1 na 1ª vizinha ou além
    x = s * (p.cover_w * (p.center_gap * t + p.side_gap * max(a - 1.0, 0.0)))
    yaw = -s * p.max_yaw * t
    push = p.push * t + p.push_extra * max(a - 1.0, 0.0)
    alpha = clamp(1.0 - (a - p.fade_start) / p.fade_len, 0.0, 1.0)
    shade = 1.0 - 0.40 * t - 0.06 * max(a - 1.0, 0.0)
    return Pose(x, yaw, push, alpha, clamp(shade, 0.2, 1.0), -a)


def visible_indices(position: float, count: int, radius: float = 5.0) -> list[int]:
    """Índices a desenhar, do mais longe para o mais perto do foco (assim o foco fica por cima)."""
    if count <= 0:
        return []
    lo = max(0, math.ceil(position - radius))
    hi = min(count - 1, math.floor(position + radius))
    return sorted(range(lo, hi + 1), key=lambda i: -abs(i - position))


def nearest_index(position: float, count: int) -> int:
    return int(clamp(round(position), 0, max(0, count - 1)))


# --------------------------------------------------------------------------
# Física do arraste
# --------------------------------------------------------------------------
RUBBER = 0.35          # fração do arraste que passa do começo/fim da fila
THROW_SECONDS = 0.25   # a inércia "joga" a posição este tempo à frente da velocidade de soltar
MAX_THROW = 6.0        # no máximo tantas capas por arremesso


def drag_position(start: float, dx: float, px_per_item: float, count: int) -> float:
    """Posição durante o arraste: arrastar para a esquerda avança. Passou das pontas, "estica" com resistência."""
    raw = start - dx / max(px_per_item, 1.0)
    last = max(0, count - 1)
    if raw < 0:
        return raw * RUBBER
    if raw > last:
        return last + (raw - last) * RUBBER
    return raw


def fling_target(position: float, velocity: float, count: int) -> int:
    """Capa onde a galeria vai parar ao soltar o mouse (velocidade em capas por segundo, sinal da posição)."""
    throw = clamp(velocity * THROW_SECONDS, -MAX_THROW, MAX_THROW)
    return int(clamp(round(position + throw), 0, max(0, count - 1)))


class Scroller:
    """Posição fracionária que persegue um alvo com uma mola amortecida (sem "quicar").

    `reduce_motion` pula direto para o alvo: nenhuma animação.
    """
    STIFFNESS = 90.0          # maior = mais rápido
    SUBSTEP = 1 / 240

    def __init__(self, reduce_motion: bool = False):
        self.position = 0.0
        self.target = 0.0
        self.velocity = 0.0
        self.reduce_motion = reduce_motion
        self.dragging = False

    @property
    def moving(self) -> bool:
        return self.dragging or abs(self.target - self.position) > 1e-3 or abs(self.velocity) > 1e-3

    def jump(self, index: float):
        self.position = self.target = float(index)
        self.velocity = 0.0

    def go_to(self, index: float, count: int):
        self.target = clamp(round(index), 0, max(0, count - 1))
        if self.reduce_motion:
            self.jump(self.target)

    def step(self, dt: float) -> bool:
        """Avança `dt` segundos. Devolve True se ainda está em movimento."""
        if self.dragging:
            return True
        dt = min(max(dt, 0.0), 0.1)                   # janela travada por um instante não vira um salto enorme
        damping = 2 * math.sqrt(self.STIFFNESS)       # amortecimento crítico
        while dt > 1e-9:
            h = min(dt, self.SUBSTEP)
            accel = self.STIFFNESS * (self.target - self.position) - damping * self.velocity
            self.velocity += accel * h
            self.position += self.velocity * h
            dt -= h
        if abs(self.target - self.position) < 1e-3 and abs(self.velocity) < 1e-2:
            self.position, self.velocity = self.target, 0.0
        return self.moving


class VelocityTracker:
    """Velocidade do arraste (capas por segundo) a partir das últimas posições."""

    def __init__(self, window: float = 0.12):
        self.window = window
        self.samples: list[tuple[float, float]] = []

    def add(self, t: float, position: float):
        self.samples.append((t, position))
        while len(self.samples) > 2 and t - self.samples[0][0] > self.window:
            self.samples.pop(0)

    def velocity(self) -> float:
        if len(self.samples) < 2:
            return 0.0
        (t0, p0), (t1, p1) = self.samples[0], self.samples[-1]
        return (p1 - p0) / (t1 - t0) if t1 - t0 > 1e-4 else 0.0

    def reset(self):
        self.samples.clear()


# --------------------------------------------------------------------------
# Cores: a galeria é sempre escura, mas herda o matiz do tema ativo (sépia fica marrom, verde fica verde...)
# --------------------------------------------------------------------------
def _rgb(color: str) -> tuple[int, int, int]:
    r, g, b, _a = colors.parse_color(color) or (0, 0, 0, 255)
    return r, g, b


def gallery_palette(theme: dict) -> dict:
    """Cores da galeria (todas '#rrggbb') a partir das cores resolvidas do tema (já com daltonismo/personalizado)."""
    window = _rgb(colors.solid(theme["window"]))
    accent = _rgb(colors.solid(theme["accent"]))
    text = _rgb(colors.solid(theme["text"]))
    black = (0, 0, 0)
    lum = colors.luminance(colors.format_color(*window))
    depth = 0.80 if lum > 0.2 else 0.30            # tema claro escurece mais; tema escuro só aprofunda
    top = colors.mix_rgb(window, black, depth + 0.10)
    bottom = colors.mix_rgb(window, black, depth - 0.12)
    floor = colors.mix_rgb(bottom, black, 0.35)
    light = (235, 235, 235)
    fmt = colors.format_color
    muted = fmt(*colors.mix_rgb(top, light, 0.62))
    for step in range(1, 9):                                    # texto secundário: clareia até ter contraste legível (4,5:1)
        if colors.contrast(muted, fmt(*bottom)) >= 4.5:
            break
        muted = fmt(*colors.mix_rgb(top, light, min(1.0, 0.62 + 0.05 * step)))
    text_color = fmt(*text) if colors.luminance(fmt(*text)) > 0.5 else fmt(*light)    # texto claro do tema, senão branco
    if colors.contrast(text_color, fmt(*bottom)) < 7.0:
        text_color = fmt(*light)
    return {
        "bg_top": fmt(*top), "bg_bottom": fmt(*bottom), "floor": fmt(*floor),
        "spot": fmt(*colors.mix_rgb(accent, black, 0.35)),
        "line": fmt(*colors.mix_rgb(accent, light, 0.25)),
        "text": text_color,
        "muted": muted,
        "accent": fmt(*accent),
    }
