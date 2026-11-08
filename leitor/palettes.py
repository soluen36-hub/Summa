"""Paletas de cores dos temas (sem Qt, testável).

Para criar um tema novo: acrescente uma entrada em `THEMES` com as 13 cores de `COLOR_KEYS`.
Ele aparece sozinho na janela de configurações e no ciclo do botão de tema (Ctrl+D);
os testes conferem se todas as chaves existem e se o texto tem contraste suficiente.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import colorblind
from .colors import contrast, format_color, mix_rgb, parse_color, solid, with_opacity
from .icons import ICON

COLOR_KEYS = (
    "window", "card", "text", "muted", "track", "accent", "accent_hover", "btn_text",
    "side", "side_text", "side_muted", "side_btn", "side_hover",
)


DERIVED_KEYS = ("card_solid", "side_solid")   # calculadas em `resolve`: versões opacas de card e side

CUSTOM_KEY = "custom"
CUSTOM_DEFAULTS = {"bg": "#e61e2230", "text": "#f2f2f2", "accent": "#7aa2f7"}   # fundo com ~90% de opacidade


@dataclass(frozen=True)
class Theme:
    key: str
    symbol: str
    colors: dict


THEMES: dict[str, Theme] = {t.key: t for t in (
    Theme("light", ICON["theme_light"], dict(
        window="#dcdcdc", card="#f2f2f2", text="#1f1f1f", muted="#626262", track="#cfcfcf",
        accent="#2b67c8", accent_hover="#4682e6", btn_text="#ffffff",
        side="#e9e9e9", side_text="#222222", side_muted="#666666",
        side_btn="#d8d8d8", side_hover="#c8c8c8",
    )),
    Theme("dark", ICON["theme_dark"], dict(
        window="#0f1114", card="#1e1e1e", text="#f2f2f2", muted="#9a9a9a", track="#2a2d33",
        accent="#7aa2f7", accent_hover="#9bb8fa", btn_text="#101218",
        side="#16181d", side_text="#e8eaf0", side_muted="#8a91a3",
        side_btn="#21252e", side_hover="#2d3340",
    )),
    Theme("sepia", ICON["theme_sepia"], dict(
        window="#d8c8a4", card="#f4ecd8", text="#40321f", muted="#6c5a3d", track="#e1d4b4",
        accent="#8f5424", accent_hover="#b06a31", btn_text="#fff8ea",
        side="#eadfc4", side_text="#46371f", side_muted="#68583c",
        side_btn="#dccdaa", side_hover="#cdb98f",
    )),
    Theme("green", ICON["theme_green"], dict(
        window="#07120b", card="#10241a", text="#cdeccf", muted="#79a47f", track="#1c3a2a",
        accent="#5fd38a", accent_hover="#86e6a8", btn_text="#06140b",
        side="#0b1b12", side_text="#d2f0d6", side_muted="#6f9a77",
        side_btn="#153020", side_hover="#1f4429",
    )),
)}



def build_custom_palette(bg: str, text: str, accent: str) -> dict:
    """Paleta completa a partir de 3 cores. A cor de fundo pode ter transparência: ela vale para os painéis."""
    bg_rgba = parse_color(bg) or parse_color(CUSTOM_DEFAULTS["bg"])
    bg_rgb = bg_rgba[:3]
    text_rgb = (parse_color(text) or parse_color(CUSTOM_DEFAULTS["text"]))[:3]
    accent_rgb = (parse_color(accent) or parse_color(CUSTOM_DEFAULTS["accent"]))[:3]
    lum = 0.2126 * bg_rgb[0] + 0.7152 * bg_rgb[1] + 0.0722 * bg_rgb[2]
    dark = lum < 115
    white, black = (255, 255, 255), (0, 0, 0)

    def hexc(rgb, alpha=255):
        return format_color(*rgb, alpha)

    accent_hex = hexc(accent_rgb)
    btn_text = max(("#101218", "#ffffff"), key=lambda c: contrast(c, accent_hex))
    muted = hexc(mix_rgb(text_rgb, bg_rgb, 0.38))
    return dict(
        window=hexc(mix_rgb(bg_rgb, black, 0.35 if dark else 0.10)),
        card=hexc(bg_rgb, bg_rgba[3]),
        text=hexc(text_rgb), muted=muted, track=hexc(mix_rgb(bg_rgb, text_rgb, 0.16)),
        accent=accent_hex, accent_hover=hexc(mix_rgb(accent_rgb, white if dark else black, 0.18)),
        btn_text=btn_text,
        side=hexc(mix_rgb(bg_rgb, text_rgb, 0.05), bg_rgba[3]),
        side_text=hexc(text_rgb), side_muted=muted,
        side_btn=hexc(mix_rgb(bg_rgb, text_rgb, 0.10)), side_hover=hexc(mix_rgb(bg_rgb, text_rgb, 0.20)),
    )


THEMES[CUSTOM_KEY] = Theme(
    CUSTOM_KEY, ICON["theme_custom"], build_custom_palette(**CUSTOM_DEFAULTS))

DEFAULT_THEME = "light"
THEME_KEYS = [k for k in THEMES if k != CUSTOM_KEY]   # os que o Ctrl+D percorre (o personalizado se escolhe nas configurações)
ALL_THEME_KEYS = list(THEMES)


def normalize_theme(value) -> str:
    """Nome de tema válido; qualquer outra coisa (None, texto desconhecido) vira o padrão."""
    return value if isinstance(value, str) and value in THEMES else DEFAULT_THEME


def migrate_legacy_theme(dark) -> str:
    """Versões até 0.11 guardavam só `dark` (verdadeiro/falso); converte para o nome do tema."""
    if isinstance(dark, str):
        dark = dark.strip().lower() in ("1", "true", "yes", "sim")
    return "dark" if dark else "light"


def next_theme(key: str) -> str:
    """Próximo tema do ciclo (Ctrl+D); partindo do personalizado, volta ao primeiro."""
    key = normalize_theme(key)
    if key not in THEME_KEYS:
        return THEME_KEYS[0]
    return THEME_KEYS[(THEME_KEYS.index(key) + 1) % len(THEME_KEYS)]


def colors_for(key: str, custom: dict | None = None) -> dict:
    key = normalize_theme(key)
    if key == CUSTOM_KEY:
        merged = {**CUSTOM_DEFAULTS, **(custom or {})}
        return build_custom_palette(merged["bg"], merged["text"], merged["accent"])
    return THEMES[key].colors


def resolve(key: str, custom: dict | None = None, panel_opacity: float = 100,
            cb_kind: str = colorblind.NONE, cb_strength=1.0) -> dict:
    """Cores prontas para usar: tema (ou personalizado) → filtro de daltonismo → opacidade dos painéis.

    Acrescenta `card_solid` e `side_solid`: os painéis sem transparência, para janelas, menus e a leitura.
    """
    colors = dict(colors_for(key, custom))
    if colorblind.is_active(cb_kind, cb_strength):
        colors = {name: colorblind.transform_color(value, cb_kind, cb_strength) for name, value in colors.items()}
    window = solid(colors["window"])
    colors["card_solid"] = solid(colors["card"], window)
    colors["side_solid"] = solid(colors["side"], window)
    colors["card"] = with_opacity(colors["card"], panel_opacity)
    colors["side"] = with_opacity(colors["side"], panel_opacity)
    return colors
