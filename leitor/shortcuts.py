"""Lista de atalhos do teclado mostrada na janela de ajuda (F1). Sem Qt.

Fonte única: ao criar um atalho novo, acrescente a linha aqui (e o texto nos arquivos de idioma)
e ele aparece na ajuda. Cada linha é (teclas, chave do texto); as teclas podem trazer os marcadores
{or}, {space} e {drag}, trocados pelas palavras do idioma ativo.
"""
from __future__ import annotations

import html

from .i18n import tr

SECTIONS: list[tuple[str, list[tuple[str, str]]]] = [
    ("sc.sec_general", [
        ("Ctrl+O", "sc.open"),
        ("Ctrl+L", "sc.library"),
        ("Ctrl+F", "sc.search"),
        ("Ctrl+D", "sc.theme"),
        ("Ctrl+,", "sc.settings"),
        ("F11", "sc.fullscreen"),
        ("Ctrl+B", "sc.sidebar"),
        ("Ctrl+R", "sc.ruler"),
        ("F1", "sc.help"),
    ]),
    ("sc.sec_pages", [
        ("→  {or}  N", "sc.next_page"),
        ("←  {or}  P", "sc.prev_page"),
        ("{space}  {or}  Page Down", "sc.scroll_down"),
        ("Shift+{space}  {or}  Page Up", "sc.scroll_up"),
        ("Home  /  End", "sc.first_last"),
        ("Ctrl+G", "sc.goto"),
        ("Ctrl+0", "sc.fit_page"),
        ("Ctrl+2", "sc.fit_width"),
        ("Ctrl+1", "sc.actual_size"),
        ("Z", "sc.toggle_fit"),
        ("Ctrl++  /  Ctrl+-", "sc.zoom"),
        ("R  /  Shift+R", "sc.rotate"),
        ("↑  ↓", "sc.arrows"),
        ("{drag}", "sc.drag"),
    ]),
    ("sc.sec_text", [
        ("Ctrl++  /  Ctrl+-", "sc.font_size"),
        ("Ctrl+0", "sc.font_default"),
        ("Ctrl+G", "sc.goto_pdf"),
    ]),
]


def keys_text(template: str) -> str:
    """Teclas com as palavras do idioma ativo ('Shift+{space}  {or}  Page Up')."""
    return (template.replace("{or}", tr("sc.or")).replace("{space}", tr("sc.space"))
            .replace("{drag}", tr("sc.drag_key")))


def shortcuts_html(sections=SECTIONS) -> str:
    """Tabela HTML com os atalhos (textos escapados), pronta para uma caixa de mensagem.

    Em `sections`, títulos e descrições são chaves de tradução; texto que não for uma chave aparece como está.
    """
    parts = []
    for title, rows in sections:
        parts.append(f"<p style='margin:10px 0 4px 0'><b>{html.escape(tr(title))}</b></p>")
        parts.append("<table cellspacing='0' cellpadding='3'>")
        for keys, what in rows:
            parts.append(
                f"<tr><td style='padding-right:18px'><code>{html.escape(keys_text(keys))}</code></td>"
                f"<td>{html.escape(tr(what))}</td></tr>"
            )
        parts.append("</table>")
    parts.append(f"<p style='margin-top:10px'><i>{html.escape(tr('sc.mac_note'))}</i></p>")
    return "".join(parts)
