"""Ferramentas para dislexia, TDAH e sensibilidade sensorial (sem Qt, testável).

- fonte OpenDyslexic: onde procurar os arquivos e qual família usar;
- régua de foco: estado e movimento da faixa (mouse ou setas);
- camada de cor fosca sobre a página (reduz o brilho do fundo branco).
"""
from __future__ import annotations

from pathlib import Path

# ---------------------------------------------------------------- fonte para dislexia
DYSLEXIC_FAMILY = "OpenDyslexic"
FONT_SUBDIR = ("assets", "fonts")
FONT_EXTS = (".otf", ".ttf")


def font_dirs(app_dirs) -> list[Path]:
    """Pastas assets/fonts dentro das pastas do programa."""
    return [Path(d).joinpath(*FONT_SUBDIR) for d in app_dirs]


def find_font_files(dirs) -> list[Path]:
    """Arquivos .otf/.ttf cujo nome começa com 'OpenDyslexic' (qualquer caixa), em ordem estável."""
    found: list[Path] = []
    for folder in dirs:
        try:
            for path in sorted(Path(folder).iterdir()):
                if path.suffix.lower() in FONT_EXTS and path.name.lower().startswith("opendyslexic") and path.is_file():
                    found.append(path)
        except OSError:
            continue
    return found


def has_dyslexic(available_families) -> bool:
    return any(str(f).lower().startswith(DYSLEXIC_FAMILY.lower()) for f in available_families)


def effective_family(family: str, dyslexic: bool, available_families) -> tuple[str, bool]:
    """(família a usar, a fonte pedida estava disponível?). Sem a fonte, volta para a família normal."""
    if not dyslexic:
        return family, True
    for name in available_families:
        if str(name).lower() == DYSLEXIC_FAMILY.lower():
            return str(name), True
    for name in available_families:   # ex.: "OpenDyslexic3", "OpenDyslexicAlta"
        if str(name).lower().startswith(DYSLEXIC_FAMILY.lower()):
            return str(name), True
    return family, False


# ---------------------------------------------------------------- camada de cor (sobrecarga sensorial)
OVERLAY_COLORS = {
    "none": ("Nenhuma", None),
    "blue": ("Azul bebê", "#a8d8ff"),
    "mint": ("Verde menta", "#b8f0d0"),
    "pink": ("Rosa claro", "#ffc8dc"),
    "cream": ("Creme", "#fff0b8"),
    "lavender": ("Lavanda", "#d9ccff"),
}
OVERLAY_KEYS = tuple(OVERLAY_COLORS)
OVERLAY_OPACITY_MIN, OVERLAY_OPACITY_MAX, OVERLAY_OPACITY_DEFAULT = 5, 30, 12


def overlay_rgba(key: str, percent) -> tuple[int, int, int, int] | None:
    """(r, g, b, a) da camada, ou None se não houver camada. A opacidade fica entre 5% e 30%."""
    label_hex = OVERLAY_COLORS.get(key)
    if label_hex is None or label_hex[1] is None:
        return None
    try:
        pct = max(OVERLAY_OPACITY_MIN, min(OVERLAY_OPACITY_MAX, float(percent)))
    except (TypeError, ValueError):
        pct = OVERLAY_OPACITY_DEFAULT
    h = label_hex[1][1:]
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), round(255 * pct / 100)


# ---------------------------------------------------------------- régua de foco
RULER_STYLES = ("band", "focus")   # barra translúcida | escurece tudo menos a faixa
RULER_OPACITY_MIN, RULER_OPACITY_MAX, RULER_OPACITY_DEFAULT = 10, 80, 35
RULER_HEIGHT_MIN, RULER_HEIGHT_MAX, RULER_HEIGHT_DEFAULT = 24, 200, 56
MOUSE_THRESHOLD = 3   # px que o mouse precisa andar para reassumir o controle da régua


class RulerState:
    """Posição da régua. Segue o mouse; as setas movem a régua até o mouse andar de novo."""

    def __init__(self):
        self.center: float | None = None
        self.mode = "mouse"
        self._last_mouse: float | None = None

    def band(self, band_h: int, view_h: int) -> tuple[int, int]:
        """(topo, altura) da faixa dentro da área de leitura, sempre inteira dentro dela."""
        band_h = max(1, min(int(band_h), max(1, int(view_h))))
        center = view_h / 2 if self.center is None else self.center
        top = round(center - band_h / 2)
        return max(0, min(top, int(view_h) - band_h)), band_h

    def on_mouse(self, y: float) -> bool:
        """Nova posição do mouse (y dentro da área). Devolve True se a régua mudou de lugar."""
        moved = self._last_mouse is None or abs(y - self._last_mouse) >= MOUSE_THRESHOLD
        self._last_mouse = y
        if moved:
            self.mode = "mouse"
        if self.mode != "mouse" or self.center == y:
            return False
        self.center = float(y)
        return True

    def on_key(self, direction: int, band_h: int, view_h: int) -> int:
        """Move a régua meia faixa para cima (-1) ou para baixo (+1).

        Devolve quantos pixels a página deve rolar (0 se a régua ainda tem espaço; ±passo na borda).
        """
        self.mode = "keyboard"
        direction = -1 if direction < 0 else 1
        band_h = max(1, min(int(band_h), max(1, int(view_h))))
        step = max(8, band_h // 2)
        lo, hi = band_h / 2, view_h - band_h / 2
        current = view_h / 2 if self.center is None else self.center
        new = current + direction * step
        scroll = 0
        if new > hi:
            scroll, new = step, hi
        elif new < lo:
            scroll, new = -step, lo
        self.center = float(new)
        return scroll
