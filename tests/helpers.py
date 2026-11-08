"""Arquivos de exemplo gerados em memória para os testes."""
import struct
import zipfile
import zlib
from pathlib import Path


def tiny_png(color=(200, 30, 30), w=4, h=6) -> bytes:
    """PNG RGB válido, sem depender de nenhuma biblioteca de imagem."""
    raw = b"".join(b"\x00" + bytes(color) * w for _ in range(h))

    def chunk(tag: bytes, data: bytes) -> bytes:
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def make_cbz(path: Path, names: list[str]) -> Path:
    """CBZ onde cada imagem tem uma cor diferente (a ordem de `names` é a ordem de gravação)."""
    with zipfile.ZipFile(path, "w") as z:
        for i, name in enumerate(names):
            z.writestr(name, tiny_png(color=(i * 20 % 256, 50, 90)))
    return path


def make_epub_with_cover(path: Path) -> Path:
    """ePub mínimo (só o zip) com capa declarada no estilo EPUB 2."""
    container = (
        '<?xml version="1.0"?><container version="1.0" '
        'xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
        '<rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>'
        "</rootfiles></container>"
    )
    opf = (
        '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="2.0">'
        '<metadata><meta name="cover" content="img1"/></metadata><manifest>'
        '<item id="img0" href="images/outra.png" media-type="image/png"/>'
        '<item id="img1" href="images/capa%20livro.png" media-type="image/png"/>'
        "</manifest></package>"
    )
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("META-INF/container.xml", container)
        z.writestr("OEBPS/content.opf", opf)
        z.writestr("OEBPS/images/outra.png", tiny_png((1, 2, 3)))
        z.writestr("OEBPS/images/capa livro.png", tiny_png((9, 9, 9)))
    return path


# ---------------------------------------------------------------- MOBI / AZW3 de teste
def palmdoc_compress_literal(data: bytes) -> bytes:
    """Compressão PalmDOC mínima (só literais): serve para testar a descompressão e os formatos do arquivo."""
    out = bytearray()
    i = 0
    while i < len(data):
        b = data[i]
        if b == 0 or 0x09 <= b <= 0x7F:
            out.append(b)
            i += 1
        else:                                   # 0x01..0x08 + n bytes copiados tal como estão
            chunk = bytearray()
            while i < len(data) and len(chunk) < 8 and not (data[i] == 0 or 0x09 <= data[i] <= 0x7F):
                chunk.append(data[i])
                i += 1
            out.append(len(chunk))
            out += chunk
    return bytes(out)


def _record0(compression, text_len, nrec, *, encoding=1252, version=6, crypto=0, extra_flags=0,
             exth=None, title="Livro de teste") -> bytes:
    mobi_len = 232
    name = title.encode("utf-8" if encoding == 65001 else "cp1252")
    exth_block = b""
    if exth:
        recs = b"".join(struct.pack(">II", k, 8 + len(v)) + v for k, v in exth.items())
        size = 12 + len(recs)
        pad = (-size) % 4
        exth_block = b"EXTH" + struct.pack(">II", size + pad, len(exth)) + recs + b"\0" * pad
    header = bytearray(mobi_len)
    header[0:4] = b"MOBI"
    struct.pack_into(">I", header, 4, mobi_len)
    struct.pack_into(">I", header, 12, encoding)
    struct.pack_into(">I", header, 20, version)
    full_off = 16 + mobi_len + len(exth_block)
    struct.pack_into(">I", header, 0x54 - 16, full_off)
    struct.pack_into(">I", header, 0x58 - 16, len(name))
    struct.pack_into(">I", header, 0x80 - 16, 0x40 if exth else 0)
    struct.pack_into(">H", header, 0xF2 - 16, extra_flags)
    palm = struct.pack(">HHIHHHH", compression, 0, text_len, nrec, 4096, crypto, 0)
    return palm + bytes(header) + exth_block + name + b"\0\0"


def make_mobi(path: Path, text: str, *, compression=2, encoding=1252, crypto=0, trailing=False,
              exth=None, title="Livro de teste", kf8_after: str | None = None) -> Path:
    """MOBI de teste. `trailing` acrescenta, em cada registro de texto, entradas extras que devem ser ignoradas.
    `kf8_after` cria um arquivo misto: o texto KF8 vem depois de um registro BOUNDARY."""
    def text_records(body: str, enc: int | None = None):
        raw = body.encode("utf-8" if (enc or encoding) == 65001 else "cp1252")
        chunks = [raw[i:i + 4096] for i in range(0, len(raw), 4096)] or [b""]
        recs = []
        for ch in chunks:
            data = palmdoc_compress_literal(ch) if compression == 2 else ch
            if trailing:
                data += b"JUNK!" + bytes([0x86])      # entrada de 6 bytes no total (5 de dados + este byte de tamanho, com o bit de início)
            recs.append(data)
        return raw, recs

    flags = 2 if trailing else 0
    raw, recs = text_records(text)
    rec0 = _record0(compression, len(raw), len(recs), encoding=encoding, crypto=crypto, extra_flags=flags,
                    exth=exth, title=title)
    records = [rec0] + recs
    if kf8_after is not None:
        raw8, recs8 = text_records(kf8_after, 65001)
        base = len(records) + 1                           # depois do BOUNDARY
        records[0] = _record0(compression, len(raw), len(recs), encoding=encoding, extra_flags=flags,
                              exth={121: struct.pack(">I", base), 503: title.encode()}, title=title)
        rec0_8 = _record0(compression, len(raw8), len(recs8), encoding=65001, version=8, extra_flags=flags, title=title)
        records += [b"BOUNDARY", rec0_8] + recs8
    header = bytearray(78)
    header[60:68] = b"BOOKMOBI"
    struct.pack_into(">H", header, 76, len(records))
    offset = 78 + 8 * len(records) + 2
    table = bytearray()
    for rec in records:
        table += struct.pack(">I", offset) + b"\0\0\0\0"
        offset += len(rec)
    path.write_bytes(bytes(header) + bytes(table) + b"\0\0" + b"".join(records))
    return path
