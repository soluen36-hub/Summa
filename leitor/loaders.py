"""Leitura dos arquivos (sem dependência de Qt: pode ser testada e usada em qualquer thread).
"""
from __future__ import annotations

import html
import re
import shutil
import sys
import tempfile
from pathlib import Path

from .constants import IMAGE_EXTS
from .i18n import tr


from .loadbase import (  # noqa: F401  (reexportados: o resto do programa e os testes importam daqui)
    LoadResult, _clean_epub_html, _decode_text, _natural_key, _text_to_html,
)


def load_txt(path: Path, should_stop=lambda: False) -> LoadResult:
    text = _decode_text(path.read_bytes())
    if not text.strip():
        raise ValueError(tr("err.txt_empty"))
    return LoadResult("text", path.stem, html=_text_to_html(text))


_FRONT_MATTER = re.compile(r"\A---[ \t]*\n.*?\n---[ \t]*\n", re.S)
_MD_TITLE = re.compile(r"^ {0,3}#[ \t]+(.+?)[ \t]*#*[ \t]*$", re.M)
_LIST_LINE = re.compile(r"^( +)(?:[-*+]|\d+[.)])[ \t]")


def _img_to_alt(match) -> str:
    alt = re.search(r'alt\s*=\s*"([^"]*)"', match.group(0), re.I)
    return f"<em>[{alt.group(1)}]</em>" if alt and alt.group(1).strip() else ""


def _fix_two_space_lists(text: str) -> str:
    """O Python-Markdown exige 4 espaços para listas aninhadas; muitos .md usam 2.
    Só converte quando o documento realmente usa recuo de 2 espaços (fora de blocos de código)."""
    lines = text.split("\n")
    in_fence, found = False, False
    kinds = []
    for line in lines:
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            kinds.append(None)
            continue
        m = None if in_fence else _LIST_LINE.match(line)
        kinds.append(m)
        if m and len(m.group(1)) == 2:
            found = True
    if not found:
        return text
    return "\n".join(
        (" " * (len(m.group(1)) * 2) + line.lstrip(" ")) if m else line
        for line, m in zip(lines, kinds)
    )


def load_markdown(path: Path, should_stop=lambda: False) -> LoadResult:
    try:
        import markdown
    except ImportError as exc:
        raise ValueError(tr("err.md_missing_lib")) from exc

    text = _decode_text(path.read_bytes())
    if not text.strip():
        raise ValueError(tr("err.md_empty"))
    text = _FRONT_MATTER.sub("", text, count=1)  # remove o cabeçalho YAML (--- ... ---)
    m = _MD_TITLE.search(text)
    title = re.sub(r"[*_`]", "", m.group(1)) if m else path.stem
    text = _fix_two_space_lists(text)

    body = markdown.markdown(text, extensions=["extra", "sane_lists"])
    body = re.sub(r"<img\b[^>]*>", _img_to_alt, body, flags=re.I)  # imagens viram [texto alt]
    body = _clean_epub_html(body)  # remove scripts/estilos embutidos para o tema valer
    body = body.replace("<table>", '<table border="1" cellspacing="0" cellpadding="6">')
    return LoadResult("text", title, html=body)


def load_rtf(path: Path, should_stop=lambda: False) -> LoadResult:
    try:
        from striprtf.striprtf import rtf_to_text
    except ImportError as exc:
        raise ValueError(tr("err.rtf_missing_lib")) from exc

    raw = path.read_bytes().decode("latin-1")  # 1 byte = 1 caractere; o striprtf trata os escapes
    if not raw.lstrip().startswith("{\\rtf"):
        raise ValueError(tr("err.rtf_invalid"))
    try:
        text = rtf_to_text(raw, encoding="cp1252", errors="ignore")
    except TypeError:  # versões antigas do striprtf não têm esses parâmetros
        text = rtf_to_text(raw)
    if not text.strip():
        raise ValueError(tr("err.rtf_empty"))
    return LoadResult("text", path.stem, html=_text_to_html(text))


MIN_CHARS_PER_PAGE = 25   # abaixo disso, em média, o PDF é tratado como digitalizado
EARLY_SCAN_PAGES = 12     # se as primeiras páginas não têm texto algum, nem varre o resto


def looks_scanned(total_chars: int, pages_examined: int) -> bool:
    """True quando o PDF tem pouco ou nenhum texto (digitalizado, só imagens ou OCR quase vazio)."""
    return total_chars < MIN_CHARS_PER_PAGE * max(1, pages_examined)


def load_pdf(path: Path, should_stop=lambda: False, force_pages: bool = False) -> LoadResult:
    """PDF com texto vira texto reflowável; PDF digitalizado (ou force_pages) abre como páginas em imagem."""
    import fitz  # PyMuPDF (importado aqui para a janela abrir mais rápido)

    parts, total_chars, examined = [], 0, 0
    with fitz.open(path) as doc:
        if doc.needs_pass:
            raise ValueError(tr("err.pdf_password"))
        title = (doc.metadata or {}).get("title") or path.stem
        page_count = doc.page_count
        if page_count == 0:
            raise ValueError(tr("err.pdf_no_pages"))
        paged = LoadResult("pdfpages", title, pdf_pages=page_count, pdf_path=str(path))
        if force_pages:
            return paged
        page_word = html.escape(tr("pdf.page_marker"))
        for i, page in enumerate(doc, start=1):
            if should_stop():
                raise InterruptedError
            examined = i
            paras = []
            for block in page.get_text("blocks", sort=True):
                if block[6] == 0:  # 0 = bloco de texto
                    t = " ".join(block[4].split())
                    if t:
                        paras.append(f"<p>{html.escape(t)}</p>")
                        total_chars += len(t)
            parts.append(f'<p align="center"><small>— {page_word} {i} —</small></p>')
            parts.extend(paras)
            if i == EARLY_SCAN_PAGES and total_chars == 0 and page_count > i:
                break  # claramente digitalizado: não perde tempo com o resto
    if looks_scanned(total_chars, examined):
        return paged
    return LoadResult("text", title, html="".join(parts), pdf_pages=page_count)


def load_epub(path: Path, should_stop=lambda: False) -> LoadResult:
    import ebooklib
    from ebooklib import epub

    book = epub.read_epub(str(path), options={"ignore_ncx": True})
    meta = book.get_metadata("DC", "title")
    title = meta[0][0] if meta else path.stem

    # Ordem de leitura = lombada (spine); se vier vazia, usa todos os documentos
    items = []
    for entry in book.spine:
        item_id = entry[0] if isinstance(entry, tuple) else entry
        item = book.get_item_with_id(item_id)
        if item is not None and item.get_type() == ebooklib.ITEM_DOCUMENT:
            items.append(item)
    if not items:
        items = list(book.get_items_of_type(ebooklib.ITEM_DOCUMENT))

    chapters = []
    for item in items:
        content = item.get_content().decode("utf-8", errors="replace")
        cleaned = _clean_epub_html(content)
        if re.sub(r"<[^>]+>|\s", "", cleaned):  # ignora capítulos sem texto
            chapters.append(cleaned)
    if not chapters:
        raise ValueError(tr("err.epub_empty"))
    return LoadResult("text", title, html="<hr>".join(chapters))


def _open_rar(path: Path):
    """Abre um RAR sem depender de programas instalados no sistema.

    1º) unrar2-cffi: a biblioteca UnRAR já vem embutida no pacote (basta o pip).
    2º) plano B, só para plataformas sem pacote pronto: a biblioteca `rarfile`, se estiver
        instalada, que usa UnRAR/unar/bsdtar do sistema.
    Devolve (arquivo, usa_ferramenta_externa).
    """
    embedded_error = None
    try:
        from unrar.cffi import rarfile as embedded
    except ImportError as exc:
        embedded, embedded_error = None, exc
    if embedded is not None:
        return embedded.RarFile(str(path)), False
    try:
        import rarfile as external
    except ImportError as exc:
        raise ValueError(tr(
            "err.cbr_loader", error=embedded_error, python=sys.executable, version=sys.version.split()[0],
        )) from exc
    return external.RarFile(str(path)), True


def _comic_image_names(archive) -> list[str]:
    """Nomes das imagens de um CBZ/CBR, em ordem natural (pag2 antes de pag10)."""
    names = [
        n for n in archive.namelist()
        if not n.endswith(("/", "\\"))
        and Path(n).suffix.lower() in IMAGE_EXTS
        and "__MACOSX" not in n
        and not Path(n).name.startswith(".")
    ]
    names.sort(key=_natural_key)
    return names


def load_comic(path: Path, should_stop=lambda: False) -> LoadResult:
    """CBZ (zip) e CBR (rar). O formato real é detectado pelo conteúdo, não pela extensão."""
    import zipfile

    try:
        if zipfile.is_zipfile(path):
            archive, external = zipfile.ZipFile(path), False
        else:
            archive, external = _open_rar(path)
    except ValueError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ValueError(tr("err.archive_bad", err=exc)) from exc

    tmp = Path(tempfile.mkdtemp(prefix="leitor_"))
    try:
        names = _comic_image_names(archive)
        if not names:
            raise ValueError(tr("err.no_images"))
        files = []
        for i, name in enumerate(names):
            if should_stop():
                raise InterruptedError
            # nome de destino próprio (nunca o do arquivo) evita gravar fora da pasta temporária
            dest = tmp / f"{i:05d}{Path(name).suffix.lower()}"
            dest.write_bytes(archive.read(name))
            files.append(str(dest))
    except Exception as exc:
        shutil.rmtree(tmp, ignore_errors=True)
        if external and type(exc).__name__ == "RarCannotExec":
            raise ValueError(tr("err.cbr_extract")) from exc
        raise
    finally:
        close = getattr(archive, "close", None)
        if callable(close):
            close()
    return LoadResult("comic", path.stem, pages=files, tmpdir=str(tmp))


from .loaders_ebook import load_fb2, load_mobi  # noqa: E402
from .loaders_office import load_chm, load_doc, load_docx, load_html, load_ppt, load_pptx  # noqa: E402
from .loaders_special import load_caj, load_djvu  # noqa: E402

LOADERS = {
    ".pdf": load_pdf,
    ".epub": load_epub, ".mobi": load_mobi, ".azw3": load_mobi, ".azw": load_mobi, ".prc": load_mobi,
    ".fb2": load_fb2,
    ".txt": load_txt, ".md": load_markdown, ".markdown": load_markdown, ".mdown": load_markdown,
    ".mkd": load_markdown, ".rtf": load_rtf,
    ".docx": load_docx, ".doc": load_doc,
    ".html": load_html, ".htm": load_html, ".xhtml": load_html, ".chm": load_chm,
    ".djvu": load_djvu, ".djv": load_djvu, ".caj": load_caj,
    ".pptx": load_pptx, ".ppt": load_ppt,
    ".cbz": load_comic, ".cbr": load_comic,
}
