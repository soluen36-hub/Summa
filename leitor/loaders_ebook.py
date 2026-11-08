"""E-books da Amazon e FictionBook: MOBI, AZW, AZW3, PRC e FB2 (sem Qt).

Os dois são lidos por código próprio, sem biblioteca extra:
- FB2 é XML; vira HTML com títulos, citações, poemas e as notas de rodapé no fim.
- MOBI/AZW3 é um banco PalmDB com o texto em registros comprimidos (PalmDOC). Lemos o texto e a marcação,
  sem imagens. Arquivos "KF8" (AZW3) e os mistos MOBI+KF8 (o texto novo vem depois de um registro BOUNDARY)
  também funcionam. Livros com DRM da Amazon não abrem; avisamos.
"""
from __future__ import annotations

import html
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

from .i18n import tr
from .loadbase import _INLINE_ATTRS, _TAG, LoadResult, _text_to_html


def _visible(markup: str) -> bool:
    return bool(re.sub(r"<[^>]+>|&\w+;|&#\d+;|\s", "", markup))


# --------------------------------------------------------------------------
# FB2
# --------------------------------------------------------------------------
def _local(tag) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


_INLINE_TAGS = {"emphasis": "i", "strong": "b", "strikethrough": "s", "sub": "sub", "sup": "sup", "code": "code"}


def _inline(el) -> str:
    """Texto de um parágrafo com negrito, itálico etc. (as imagens do FB2 não são mostradas)."""
    out = [html.escape(el.text or "")]
    for child in el:
        name = _local(child.tag)
        if name == "image":
            inner = ""
        else:
            inner = _inline(child)
            tag = _INLINE_TAGS.get(name)
            if tag:
                inner = f"<{tag}>{inner}</{tag}>"
        out.append(inner + html.escape(child.tail or ""))
    return "".join(out)


def _fb2_block(el, depth: int, out: list[str]) -> None:
    name = _local(el.tag)
    if name == "section":
        for child in el:
            _fb2_block(child, depth + 1, out)
    elif name == "title":
        level = min(max(depth, 1) + 1, 5)
        lines = [_inline(p) for p in el if _local(p.tag) == "p"] or [_inline(el)]
        out.append(f"<h{level}>{'<br>'.join(x for x in lines if x.strip())}</h{level}>")
    elif name == "p":
        out.append(f"<p>{_inline(el)}</p>")
    elif name == "subtitle":
        out.append(f"<p><b>{_inline(el)}</b></p>")
    elif name == "empty-line":
        out.append("<br>")
    elif name in ("epigraph", "cite", "annotation"):
        inner: list[str] = []
        for child in el:
            _fb2_block(child, depth, inner)
        out.append(f"<blockquote>{''.join(inner)}</blockquote>")
    elif name == "text-author":
        out.append(f"<p align=\"right\"><i>{_inline(el)}</i></p>")
    elif name == "poem":
        for child in el:
            _fb2_block(child, depth, out)
    elif name == "stanza":
        lines = [_inline(v) for v in el if _local(v.tag) == "v"]
        out.append(f"<p>{'<br>'.join(lines)}</p>")
    elif name == "table":
        rows = []
        for tr_el in el:
            cells = "".join(f"<td>{_inline(c)}</td>" for c in tr_el)
            rows.append(f"<tr>{cells}</tr>")
        out.append(f"<table border=\"1\" cellspacing=\"0\" cellpadding=\"4\">{''.join(rows)}</table>")


def load_fb2(path: Path, should_stop=lambda: False) -> LoadResult:
    try:
        root = ET.fromstring(path.read_bytes())
    except ET.ParseError as exc:
        raise ValueError(tr("err.fb2_invalid")) from exc
    if _local(root.tag) != "FictionBook":
        raise ValueError(tr("err.fb2_invalid"))

    title = path.stem
    head: list[str] = []
    info = next((e for d in root if _local(d.tag) == "description" for e in d if _local(e.tag) == "title-info"), None)
    if info is not None:
        for e in info:
            name = _local(e.tag)
            if name == "book-title" and (e.text or "").strip():
                title = e.text.strip()
                head.append(f"<h1>{html.escape(title)}</h1>")
            elif name == "author":
                parts = [(c.text or "").strip() for c in e if _local(c.tag) in ("first-name", "middle-name", "last-name")]
                name_text = " ".join(p for p in parts if p)
                if name_text:
                    head.append(f"<p><i>{html.escape(name_text)}</i></p>")
            elif name == "annotation":
                _fb2_block(e, 0, head)

    bodies = [b for b in root if _local(b.tag) == "body"]
    main = [b for b in bodies if b.get("name") != "notes"]
    notes = [b for b in bodies if b.get("name") == "notes"]
    out = list(head)
    for body in main:
        for child in body:
            if should_stop():
                raise InterruptedError
            _fb2_block(child, 0, out)
    if notes:
        out.append("<hr>")
        for body in notes:
            for child in body:
                _fb2_block(child, 0, out)
    markup = "".join(out)
    if not _visible("".join(x for x in out if not x.startswith("<h1>"))):
        raise ValueError(tr("err.fb2_empty"))
    return LoadResult("text", title, html=markup)


# --------------------------------------------------------------------------
# MOBI / AZW3
# --------------------------------------------------------------------------
def palmdoc_decompress(data: bytes) -> bytes:
    """Compressão LZ77 do PalmDOC (compressão 2 dos arquivos MOBI)."""
    out = bytearray()
    i, n = 0, len(data)
    while i < n:
        c = data[i]
        i += 1
        if c == 0 or 0x09 <= c <= 0x7F:
            out.append(c)
        elif c <= 0x08:                         # copia c bytes tal como estão
            out += data[i:i + c]
            i += c
        elif c >= 0xC0:                         # espaço + caractere
            out.append(0x20)
            out.append(c ^ 0x80)
        else:                                   # 0x80..0xBF: cópia de trecho anterior
            if i >= n:
                break
            pair = (c << 8) | data[i]
            i += 1
            dist, length = (pair >> 3) & 0x7FF, (pair & 7) + 3
            if dist == 0 or dist > len(out):
                continue                        # dado corrompido: ignora o trecho
            for _ in range(length):
                out.append(out[-dist])
    return bytes(out)


def _trailing_size(rec: bytes, flags: int) -> int:
    """Quantos bytes no fim do registro não são texto (entradas extras indicadas por `flags`)."""
    size = len(rec)
    total = 0
    bits = flags >> 1
    while bits:
        if bits & 1 and size - total > 0:
            pos, shift, value = size - total, 0, 0
            while True:                         # inteiro de tamanho variável, lido de trás para frente
                byte = rec[pos - 1]
                value |= (byte & 0x7F) << shift
                shift += 7
                pos -= 1
                if byte & 0x80 or shift >= 28 or pos == 0:
                    break
            total += value
        bits >>= 1
    if flags & 1 and size - total > 0:          # sobra de caractere multibyte
        total += (rec[size - total - 1] & 3) + 1
    return min(total, size)


def _u16(b: bytes, o: int) -> int:
    return struct.unpack_from(">H", b, o)[0] if o + 2 <= len(b) else 0


def _u32(b: bytes, o: int) -> int:
    return struct.unpack_from(">I", b, o)[0] if o + 4 <= len(b) else 0


class _Palm:
    """Banco PalmDB: lista de registros dentro do arquivo."""

    def __init__(self, data: bytes):
        if len(data) < 80 or data[60:68] not in (b"BOOKMOBI", b"TEXtREAd"):
            raise ValueError(tr("err.mobi_invalid"))
        self.data = data
        count = _u16(data, 76)
        offsets = [_u32(data, 78 + 8 * i) for i in range(count)]
        if count == 0 or any(o > len(data) for o in offsets) or offsets != sorted(offsets):
            raise ValueError(tr("err.mobi_invalid"))
        self.offsets = offsets + [len(data)]
        self.count = count

    def rec(self, i: int) -> bytes:
        return self.data[self.offsets[i]:self.offsets[i + 1]]


def _exth(rec0: bytes, mobi_len: int) -> dict[int, bytes]:
    pos = 16 + mobi_len
    if rec0[pos:pos + 4] != b"EXTH":
        return {}
    n = _u32(rec0, pos + 8)
    pos += 12
    out: dict[int, bytes] = {}
    for _ in range(min(n, 500)):
        if pos + 8 > len(rec0):
            break
        kind, length = _u32(rec0, pos), _u32(rec0, pos + 4)
        if length < 8:
            break
        out.setdefault(kind, rec0[pos + 8:pos + length])
        pos += length
    return out


def mobi_text(data: bytes, should_stop=lambda: False) -> tuple[str, str]:
    """(marcação do livro, título). Levanta ValueError (com mensagem do idioma) se não for possível ler."""
    palm = _Palm(data)
    base = 0
    title = ""
    for _ in range(2):                          # 2ª volta: arquivo misto, lê o KF8 depois do BOUNDARY
        rec0 = palm.rec(base)
        compression, text_len, nrec, crypto = _u16(rec0, 0), _u32(rec0, 4), _u16(rec0, 8), _u16(rec0, 12)
        flags, exth, encoding, name = 0, {}, 1252, ""
        if rec0[16:20] == b"MOBI":
            mobi_len = _u32(rec0, 20)
            encoding = _u32(rec0, 28)
            if mobi_len >= 0xE4 and len(rec0) >= 0xF4:
                flags = _u16(rec0, 0xF2)
            if _u32(rec0, 0x80) & 0x40:
                exth = _exth(rec0, mobi_len)
            off, length = _u32(rec0, 0x54), _u32(rec0, 0x58)
            name = rec0[off:off + length].decode("utf-8" if encoding == 65001 else "cp1252", "replace") if off else ""
        enc = "utf-8" if encoding == 65001 else "cp1252"
        if not title:
            title = (exth.get(503) or b"").decode(enc, "replace").strip() or name.strip()
        boundary = int.from_bytes(exth.get(121, b""), "big") if base == 0 and exth.get(121) else 0
        if base == 0 and 0 < boundary < palm.count and palm.rec(boundary)[16:20] == b"MOBI":
            base = boundary
            continue
        break

    if crypto:
        raise ValueError(tr("err.mobi_drm"))
    if compression not in (1, 2):
        raise ValueError(tr("err.mobi_compression"))
    last = min(base + nrec, palm.count - 1)
    parts = []
    for i in range(base + 1, last + 1):
        if should_stop():
            raise InterruptedError
        rec = palm.rec(i)
        rec = rec[:len(rec) - _trailing_size(rec, flags)]
        parts.append(palmdoc_decompress(rec) if compression == 2 else rec)
    raw = b"".join(parts)
    if text_len:
        raw = raw[:text_len]
    text = raw.decode(enc, "replace").replace("\x00", "")
    return text, title


_MOBI_ATTRS = re.compile(
    r"""\s(?:filepos|recindex|aid|id|href|name|lang|xml:lang|xmlns(?::\w+)?|epub:type|color|bgcolor|face|size|"""
    r"""width|height|style|class)\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>/]+)""",
    re.I,
)


def mobi_to_html(text: str) -> str:
    """Marcação de um MOBI/KF8 vira HTML simples: sem imagens, estilos nem ligações internas."""
    if not re.search(r"<(p|br|div|h[1-6]|body|html)\b", text, re.I):
        return _text_to_html(text)                      # PalmDOC antigo: texto puro
    text = re.sub(r"<head\b.*?</head>", "", text, flags=re.S | re.I)
    text = re.sub(r"<(style|script|title|guide)\b.*?</\1\s*>", "", text, flags=re.S | re.I)
    text = re.sub(r"<mbp:pagebreak\b[^>]*>", "<hr>", text, flags=re.I)
    text = re.sub(r"</?mbp:[^>]*>", "", text, flags=re.I)
    text = re.sub(r"<(?:img|image|link|meta)\b[^>]*>", "", text, flags=re.I)
    text = re.sub(r"</?(?:html|head|body)\b[^>]*>", "", text, flags=re.I)
    text = _TAG.sub(lambda t: _MOBI_ATTRS.sub("", _INLINE_ATTRS.sub("", t.group(0))), text)
    text = re.sub(r"<a\s*>(\s*)</a>", r"\1", text, flags=re.I)
    return text


def load_mobi(path: Path, should_stop=lambda: False) -> LoadResult:
    text, title = mobi_text(path.read_bytes(), should_stop)
    markup = mobi_to_html(text)
    if not _visible(markup):
        raise ValueError(tr("err.mobi_empty"))
    return LoadResult("text", title or path.stem, html=markup)


__all__ = ["load_fb2", "load_mobi", "mobi_text", "mobi_to_html", "palmdoc_decompress"]
