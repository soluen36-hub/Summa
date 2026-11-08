"""Contas com cores (sem Qt, testável): '#rrggbb' ou '#aarrggbb' (o mesmo formato do QColor).

A transparência (alfa) vem antes das cores, como no Qt: '#80ff0000' é vermelho com 50% de opacidade.
"""
from __future__ import annotations

import re

_HEX = re.compile(r"^#(?:[0-9a-fA-F]{2}){3,4}$")


def parse_color(value) -> tuple[int, int, int, int] | None:
    """(r, g, b, a) de '#rrggbb' ou '#aarrggbb'; None para qualquer outra coisa."""
    if not isinstance(value, str) or not _HEX.match(value.strip()):
        return None
    h = value.strip()[1:]
    if len(h) == 6:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 255)
    return (int(h[2:4], 16), int(h[4:6], 16), int(h[6:8], 16), int(h[0:2], 16))


def format_color(r: float, g: float, b: float, a: float = 255) -> str:
    """'#rrggbb' (opaca) ou '#aarrggbb' (com transparência); valores fora de 0..255 são limitados."""
    r, g, b, a = (max(0, min(255, round(v))) for v in (r, g, b, a))
    return f"#{r:02x}{g:02x}{b:02x}" if a == 255 else f"#{a:02x}{r:02x}{g:02x}{b:02x}"


def normalize_color(value, default: str) -> str:
    """Cor válida (minúscula, sem alfa quando opaca) ou `default`."""
    parsed = parse_color(value)
    return format_color(*parsed) if parsed else default


def alpha_percent(color: str) -> int:
    parsed = parse_color(color)
    return round((parsed[3] if parsed else 255) * 100 / 255)


def mix_rgb(a: tuple, b: tuple, t: float) -> tuple[float, float, float]:
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def with_opacity(color: str, percent: float) -> str:
    """Multiplica a opacidade da cor por `percent`% (100 não muda nada)."""
    r, g, b, a = parse_color(color) or (0, 0, 0, 255)
    return format_color(r, g, b, a * max(0.0, min(100.0, percent)) / 100)


def solid(color: str, backdrop: str = "#000000") -> str:
    """A cor 'achatada' sobre `backdrop`: '#rrggbb' opaca (para janelas e menus, que não podem ser transparentes)."""
    r, g, b, a = parse_color(color) or (0, 0, 0, 255)
    br, bg, bb, _ = parse_color(backdrop) or (0, 0, 0, 255)
    t = a / 255
    return format_color(br + (r - br) * t, bg + (g - bg) * t, bb + (b - bb) * t)


def qss_color(color: str) -> str:
    """Cor no formato da folha de estilo do Qt: 'rgba(r, g, b, a)' quando há transparência."""
    parsed = parse_color(color)
    if parsed is None or parsed[3] == 255:
        return color
    r, g, b, a = parsed
    return f"rgba({r}, {g}, {b}, {a})"


def _lin(channel: float) -> float:
    s = channel / 255
    return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4


def luminance(color: str) -> float:
    r, g, b, _ = parse_color(color) or (0, 0, 0, 255)
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast(fg: str, bg: str) -> float:
    """Razão de contraste WCAG entre duas cores (1 a 21); a transparência é ignorada."""
    a, b = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)
