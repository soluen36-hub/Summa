"""Formatos que o Summa abre, em um só lugar (sem Qt).

Daqui saem o filtro da janela "Abrir arquivo" e a lista que os testes conferem contra `loaders.LOADERS`.
Para aceitar uma extensão nova: acrescente-a ao grupo certo, escreva o leitor e registre-o em `loaders.LOADERS`.
"""
from __future__ import annotations

from pathlib import PurePath

# (chave do nome do grupo no idioma, extensões). A chave None é o nome fixo "PDF".
GROUPS: tuple[tuple[str | None, tuple[str, ...]], ...] = (
    (None, (".pdf",)),
    ("filter.ebooks", (".epub", ".mobi", ".azw3", ".azw", ".prc", ".fb2")),
    ("filter.text", (".txt", ".md", ".markdown", ".mdown", ".mkd", ".rtf")),
    ("filter.docs", (".docx", ".doc")),
    ("filter.web", (".html", ".htm", ".xhtml", ".chm")),
    ("filter.academic", (".djvu", ".djv", ".caj")),
    ("filter.slides", (".pptx", ".ppt")),
    ("filter.comics", (".cbz", ".cbr")),
)

SIDEBAR_SUMMARY = "PDF · EPUB · MOBI · DOCX · PPTX · HTML · CBZ · …"

# Formatos que dependem de um programa instalado no computador (o Summa avisa qual, se faltar).
NEEDS_EXTERNAL = {
    ".doc": "LibreOffice", ".ppt": "LibreOffice", ".chm": "7-Zip",
    ".djvu": "DjVuLibre", ".djv": "DjVuLibre",
}


def all_extensions() -> list[str]:
    return [ext for _key, exts in GROUPS for ext in exts]


def _pattern(exts) -> str:
    return " ".join(f"*{e}" for e in exts)


def filter_entries() -> list[tuple[str | None, str]]:
    """[(chave do rótulo ou None, "*.a *.b")]: o primeiro item reúne todos os formatos."""
    out: list[tuple[str | None, str]] = [("filter.books", _pattern(all_extensions()))]
    out += [(key, _pattern(exts)) for key, exts in GROUPS]
    return out


def is_supported(path) -> bool:
    return PurePath(str(path)).suffix.lower() in set(all_extensions())
