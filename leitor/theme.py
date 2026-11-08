"""Tema ativo, folha de estilo (QSS) e CSS do texto.
"""
from __future__ import annotations

from PySide6.QtGui import QColor

from .colors import qss_color


# --------------------------------------------------------------------------
# As paletas ficam em palettes.py (claro, escuro, sépia, verde). Aqui só o tema ativo e o QSS.
# --------------------------------------------------------------------------
from .palettes import DEFAULT_THEME, colors_for

THEME = {"c": colors_for(DEFAULT_THEME)}  # tema ativo (lido pelos widgets desenhados à mão)


def mix(c1, c2, t: float) -> QColor:
    """Mistura duas cores (texto '#rrggbb'/'#aarrggbb' ou QColor), inclusive a transparência."""
    a, b = QColor(c1), QColor(c2)
    return QColor(
        round(a.red() + (b.red() - a.red()) * t),
        round(a.green() + (b.green() - a.green()) * t),
        round(a.blue() + (b.blue() - a.blue()) * t),
        round(a.alpha() + (b.alpha() - a.alpha()) * t),
    )


def darken(color, t: float) -> QColor:
    """Escurece a cor em `t` (0 a 1) sem mexer na transparência."""
    c = QColor(color)
    return QColor(round(c.red() * (1 - t)), round(c.green() * (1 - t)), round(c.blue() * (1 - t)), c.alpha())


def build_qss(c: dict) -> str:
    # Regras presas aos painéis (#sidebar, #card) para não afetar os diálogos do sistema.
    # Cores com transparência viram rgba(); janelas, menus e avisos usam as versões opacas (side_solid).
    c = {name: qss_color(value) for name, value in c.items()}
    return f"""
    QMainWindow {{ background: {c['window']}; }}

    QFrame#sidebar {{ background: {c['side']}; border-radius: 18px; }}
    QFrame#sidebar QLabel {{ color: {c['side_text']}; background: transparent; }}
    QFrame#sidebar QLabel#title {{ font-size: 22px; font-weight: 700; }}
    QFrame#sidebar QLabel#muted {{ color: {c['side_muted']}; font-size: 11px; }}
    QFrame#sidebar QWidget#box {{ background: transparent; }}

    QFrame#sidebar QLineEdit#search {{
        background: {c['side_btn']}; color: {c['side_text']}; selection-background-color: {c['accent']};
        border: 1px solid transparent; border-radius: 10px; padding: 7px 12px; min-height: 22px;
    }}
    QFrame#sidebar QLineEdit#search:hover {{ background: {c['side_hover']}; }}
    QFrame#sidebar QLineEdit#search:focus {{ border: 1px solid {c['accent']}; }}
    QFrame#sidebar QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
    QFrame#sidebar QScrollBar::handle:vertical {{
        background: {c['side_hover']}; border-radius: 4px; min-height: 24px;
    }}
    QFrame#sidebar QScrollBar::add-line:vertical, QFrame#sidebar QScrollBar::sub-line:vertical {{ height: 0; }}

    QFrame#card {{ background: {c['card']}; border-radius: 18px; }}
    QFrame#card[reading="true"] {{ background: {c['card_solid']}; }}
    QFrame#card QTextBrowser {{
        background: transparent; color: {c['text']}; border: none;
        selection-background-color: {c['accent']}; selection-color: {c['btn_text']};
    }}
    QFrame#card QScrollArea#comic {{ background: transparent; border: none; }}
    QFrame#card QScrollArea#comic QLabel {{ background: transparent; color: {c['muted']}; }}
    QFrame#card QScrollArea#shelf {{ background: transparent; border: none; }}
    QFrame#card QWidget#shelfhost {{ background: transparent; }}
    QFrame#card QLabel#libtitle {{
        color: {c['text']}; background: transparent; font-size: 26px; font-weight: 700;
    }}
    QFrame#card QLabel#libsub {{ color: {c['muted']}; background: transparent; font-size: 12px; }}
    QFrame#card QPushButton#link {{
        background: transparent; border: none; color: {c['accent']};
        padding: 4px 8px; font-size: 13px; text-align: left;
    }}
    QFrame#card QPushButton#link:hover {{ color: {c['accent_hover']}; background: {c['track']}; border-radius: 6px; }}
    QFrame#card QScrollBar:vertical {{ background: transparent; width: 10px; margin: 8px 3px; }}
    QFrame#card QScrollBar::handle:vertical {{
        background: {c['track']}; border-radius: 4px; min-height: 36px;
    }}
    QFrame#card QScrollBar::handle:vertical:hover {{ background: {c['muted']}; }}
    QFrame#card QScrollBar::add-line:vertical, QFrame#card QScrollBar::sub-line:vertical {{ height: 0; }}

    QMenu {{
        background: {c['side_solid']}; color: {c['side_text']};
        border: 1px solid {c['side_hover']}; padding: 6px;
    }}
    QMenu::item {{ padding: 8px 22px; border-radius: 6px; }}
    QMenu::item:selected {{ background: {c['side_hover']}; }}

    QDialog#settings {{ background: {c['side_solid']}; }}
    QDialog#settings QLabel {{ color: {c['side_text']}; background: transparent; }}
    QDialog#settings QLabel#settitle {{ font-size: 20px; font-weight: 700; }}
    QDialog#settings QLabel#section {{ color: {c['accent_hover']}; font-size: 11px; font-weight: 700; }}
    QDialog#settings QLabel#setvalue {{ color: {c['side_muted']}; }}
    QDialog#settings QComboBox, QDialog#settings QSpinBox {{
        background: {c['side_btn']}; color: {c['side_text']};
        border: 1px solid {c['side_hover']}; border-radius: 8px; padding: 5px 10px; min-height: 22px;
    }}
    QDialog#settings QComboBox QAbstractItemView {{
        background: {c['side_btn']}; color: {c['side_text']};
        selection-background-color: {c['side_hover']}; border: 1px solid {c['side_hover']};
    }}
    QDialog#settings QCheckBox {{ color: {c['side_text']}; spacing: 8px; }}
    QDialog#settings QSlider::groove:horizontal {{ height: 6px; background: {c['side_hover']}; border-radius: 3px; }}
    QDialog#settings QSlider::sub-page:horizontal {{ background: {c['accent']}; border-radius: 3px; }}
    QDialog#settings QSlider::handle:horizontal {{
        background: {c['accent_hover']}; width: 16px; margin: -5px 0; border-radius: 8px;
    }}
    QDialog#settings QLineEdit {{
        background: {c['side_btn']}; color: {c['side_text']};
        border: 1px solid {c['side_hover']}; border-radius: 8px; padding: 6px 10px; min-height: 22px;
    }}
    QDialog#settings QListWidget {{
        background: {c['side_btn']}; color: {c['side_text']}; outline: 0;
        border: 1px solid {c['side_hover']}; border-radius: 8px; padding: 4px;
    }}
    QDialog#settings QListWidget::item {{ padding: 6px 8px; border-radius: 6px; }}
    QDialog#settings QListWidget::item:hover {{ background: {c['side_hover']}; }}
    QDialog#settings QTabWidget::pane {{ border: none; top: -1px; }}
    QDialog#settings QTabBar::tab {{
        background: transparent; color: {c['side_muted']}; padding: 8px 18px; border: none;
        border-bottom: 2px solid transparent; font-weight: 600;
    }}
    QDialog#settings QTabBar::tab:selected {{ color: {c['accent_hover']}; border-bottom: 2px solid {c['accent']}; }}
    QDialog#settings QTabBar::tab:hover {{ color: {c['side_text']}; }}
    QDialog#settings QScrollArea, QDialog#settings QWidget#page {{ background: transparent; border: none; }}
    QDialog#settings QRadioButton {{ color: {c['side_text']}; spacing: 8px; padding: 4px 0; }}
    QDialog#settings QFrame#line {{ background: {c['side_hover']}; max-height: 1px; border: none; }}

    QLabel#toast {{
        background: {c['side_solid']}; color: {c['side_text']}; border: 1px solid {c['side_hover']};
        border-radius: 8px; padding: 8px 14px; font-size: 13px;
    }}
    QStatusBar {{ background: transparent; color: {c['muted']}; }}
    QStatusBar::item {{ border: none; }}
    QProgressBar {{ background: {c['track']}; border: none; border-radius: 3px; max-height: 6px; }}
    QProgressBar::chunk {{ background: {c['accent']}; border-radius: 3px; }}
    QProgressBar#readbar {{ background: {c['side_btn']}; }}
    """


def reader_css(c: dict, line_spacing: int = 165, justify: bool = False) -> str:
    """Estilo padrão do documento de texto: força a cor conforme o tema.

    line_spacing: altura da linha em % (120 a 220). justify: alinha o texto nas duas margens.
    """
    align = " text-align: justify;" if justify else ""
    return (
        f"body, p, div, span, li, td, th, blockquote, code, pre {{ color: {c['text']}; }}"
        f"p {{ margin-top: 0; margin-bottom: 16px; line-height: {line_spacing}%;{align} }}"
        f"li {{ margin-bottom: 6px; line-height: {max(100, line_spacing - 5)}%;{align} }}"
        f"h1, h2, h3, h4, h5, h6 {{ color: {c['text']}; margin-top: 26px; margin-bottom: 10px; }}"
        f"a {{ color: {c['accent']}; }}"
        f"hr {{ color: {c['track']}; }}"
        f"blockquote {{ color: {c['muted']}; margin-left: 18px; }}"
        f"pre, code {{ font-family: Consolas, 'DejaVu Sans Mono', monospace;"
        f" background-color: {c['track']}; }}"
    )
