"""Extração de capas dos livros (sem Qt).
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

from .constants import THUMB_W
from .loaders import _comic_image_names, _open_rar


# --------------------------------------------------------------------------
# Capas: extração da primeira página e miniaturas em cache (segundo plano)
# --------------------------------------------------------------------------
def cover_key(path: str) -> str:
    """Muda quando o arquivo muda (data/tamanho), então a capa é refeita sozinha."""
    st = os.stat(path)
    return hashlib.sha1(f"{path}|{st.st_mtime_ns}|{st.st_size}".encode("utf-8")).hexdigest()[:20]


def _cover_bytes_pdf(path: Path) -> bytes | None:
    import fitz  # PyMuPDF

    with fitz.open(path) as doc:
        if doc.page_count == 0:
            return None
        page = doc[0]
        zoom = THUMB_W / max(1.0, page.rect.width)
        pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
        return pix.tobytes("png")


def _cover_bytes_epub(path: Path) -> bytes | None:
    """Lê só o necessário do zip: container.xml -> OPF -> imagem da capa (sem carregar o livro todo)."""
    import posixpath
    import urllib.parse
    import xml.etree.ElementTree as ET
    import zipfile

    opf_ns = "{http://www.idpf.org/2007/opf}"
    with zipfile.ZipFile(path) as z:
        container = ET.fromstring(z.read("META-INF/container.xml"))
        rootfile = next(
            el.get("full-path") for el in container.iter() if el.tag.endswith("rootfile")
        )
        opf = ET.fromstring(z.read(rootfile))
        base = posixpath.dirname(rootfile)

        manifest = {it.get("id"): it for it in opf.iter(opf_ns + "item")}
        is_image = lambda it: (it.get("media-type") or "").startswith("image/")  # noqa: E731

        href = None
        for it in manifest.values():  # EPUB 3: properties="cover-image"
            if "cover-image" in (it.get("properties") or "").split() and is_image(it):
                href = it.get("href")
                break
        if not href:  # EPUB 2: <meta name="cover" content="id-da-imagem">
            for meta in opf.iter(opf_ns + "meta"):
                if meta.get("name") == "cover":
                    it = manifest.get(meta.get("content"))
                    if it is not None and is_image(it):
                        href = it.get("href")
                        break
        if not href:  # último recurso: imagem com "cover" no nome, ou a primeira imagem
            imgs = [it.get("href") for it in manifest.values() if is_image(it)]
            named = [h for h in imgs if "cover" in h.lower() or "capa" in h.lower()]
            href = (named or imgs or [None])[0]
        if not href:
            return None
        full = posixpath.normpath(posixpath.join(base, urllib.parse.unquote(href)))
        return z.read(full)


def _cover_bytes_comic(path: Path) -> bytes | None:
    import zipfile

    if zipfile.is_zipfile(path):
        archive = zipfile.ZipFile(path)
    else:
        archive, _external = _open_rar(path)
    try:
        names = _comic_image_names(archive)
        return archive.read(names[0]) if names else None
    finally:
        close = getattr(archive, "close", None)
        if callable(close):
            close()


def extract_cover_bytes(path: Path) -> bytes | None:
    ext = path.suffix.lower()
    if ext == ".pdf":
        return _cover_bytes_pdf(path)
    if ext == ".epub":
        return _cover_bytes_epub(path)
    if ext in (".cbz", ".cbr"):
        return _cover_bytes_comic(path)
    return None


def prune_cover_cache(cache_dir: Path, keep_keys: set[str]) -> int:
    """Apaga miniaturas (.jpg), marcas ".none" e temporários que não pertencem a nenhum livro da estante.

    Devolve quantos arquivos foram removidos. Nunca levanta erro: é só uma faxina.
    """
    removed = 0
    try:
        files = list(Path(cache_dir).iterdir())
    except OSError:
        return 0
    for f in files:
        if not f.is_file() or f.suffix not in (".jpg", ".none"):
            continue
        if f.name.split(".")[0] in keep_keys:
            continue
        try:
            f.unlink()
            removed += 1
        except OSError:
            pass
    return removed
