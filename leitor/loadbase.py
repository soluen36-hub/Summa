"""Pedaços comuns a todos os leitores de arquivo: resultado, limpeza de HTML e decodificação de texto (sem Qt)."""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field

# --------------------------------------------------------------------------
# Leitura dos arquivos (roda na thread de segundo plano)
# --------------------------------------------------------------------------
@dataclass
class LoadResult:
    kind: str                       # "text", "comic" ou "pdfpages" (PDF aberto como imagens)
    title: str
    html: str = ""                  # kind == "text"
    pdf_pages: int = 0              # só para PDF
    pdf_path: str = ""              # kind == "pdfpages": arquivo de onde as páginas são desenhadas
    pages: list = field(default_factory=list)  # kind == "comic": caminhos das imagens
    tmpdir: str = ""                # pasta temporária das imagens (apagada depois)


_TAG = re.compile(r"<[^>]+>")
# Atributos que fixam cor, fonte ou tamanho e atrapalham o tema e o A+/A−
_INLINE_ATTRS = re.compile(
    r"""\s(?:style|class|color|bgcolor|face|size|width|height)\s*=\s*(?:"[^"]*"|'[^']*')""",
    re.I,
)


def _text_to_html(text: str) -> str:
    paragraphs = re.split(r"\n\s*\n", text.replace("\r\n", "\n"))
    return "".join(
        f"<p>{html.escape(p.strip()).replace(chr(10), '<br>')}</p>"
        for p in paragraphs if p.strip()
    )


def _clean_epub_html(content: str) -> str:
    m = re.search(r"<body[^>]*>(.*)</body>", content, re.S | re.I)
    body = m.group(1) if m else content
    body = re.sub(r"<(script|style|svg)\b.*?</\1>", "", body, flags=re.S | re.I)
    body = re.sub(r"<(img|image|link|meta)\b[^>]*>", "", body, flags=re.I)
    # remove estilos embutidos só dentro das tags (nunca no texto)
    return _TAG.sub(lambda t: _INLINE_ATTRS.sub("", t.group(0)), body)


def _natural_key(name: str):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]


def _decode_text(raw: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")
