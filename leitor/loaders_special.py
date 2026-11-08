"""Formatos técnicos e acadêmicos: DJVU e CAJ (sem Qt).

- DJVU: o PyMuPDF não abre DJVU. Usamos o `ddjvu` do DjVuLibre (programa gratuito) para converter em PDF numa
  pasta temporária e abrimos como páginas, como um PDF digitalizado.
- CAJ: formato fechado da CNKI. Se o arquivo for, por dentro, um PDF (acontece), abrimos direto. Os CAJ "de
  verdade" só abrem se o programa `caj2pdf` estiver instalado; senão avisamos como converter.
"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from . import toolrun
from .i18n import tr
from .loadbase import LoadResult

DJVU_TIMEOUT = 900        # livros grandes demoram; o usuário também pode cancelar
PDF_SIGNATURE_WINDOW = 4096


def _pdf_pages(pdf: Path, title: str, tmp: Path) -> LoadResult:
    import fitz  # PyMuPDF
    with fitz.open(pdf) as doc:
        if doc.needs_pass:
            raise ValueError(tr("err.pdf_password"))
        count = doc.page_count
    if count == 0:
        raise ValueError(tr("err.pdf_no_pages"))
    return LoadResult("pdfpages", title, pdf_pages=count, pdf_path=str(pdf), tmpdir=str(tmp))


def _tail(proc) -> str:
    lines = (getattr(proc, "stderr", b"") or b"").decode("utf-8", "replace").strip().splitlines()
    return lines[-1] if lines else ""


def load_djvu(path: Path, should_stop=lambda: False, runner=toolrun.run, finder=toolrun.find_tool,
              to_pages=_pdf_pages) -> LoadResult:
    exe = finder("ddjvu")
    if not exe:
        raise ValueError(tr("err.djvu_no_tool"))
    tmp = Path(tempfile.mkdtemp(prefix="leitor_"))
    try:
        out = tmp / f"{path.stem}.pdf"
        try:
            proc = runner([exe, "-format=pdf", str(path), str(out)], timeout=DJVU_TIMEOUT, should_stop=should_stop)
        except TimeoutError as exc:
            raise ValueError(tr("err.tool_timeout")) from exc
        if proc.returncode != 0 or not out.is_file() or out.stat().st_size == 0:
            raise ValueError(tr("err.djvu_failed", err=_tail(proc) or path.name))
        return to_pages(out, path.stem, tmp)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise


def pdf_offset(head: bytes) -> int:
    """Posição de "%PDF-" no começo do arquivo (alguns CAJ trazem um cabeçalho antes), ou -1."""
    return head[:PDF_SIGNATURE_WINDOW].find(b"%PDF-")


def load_caj(path: Path, should_stop=lambda: False, runner=toolrun.run, finder=toolrun.find_tool,
             opener=None) -> LoadResult:
    from .loaders import load_pdf
    opener = opener or load_pdf
    with path.open("rb") as fh:
        offset = pdf_offset(fh.read(PDF_SIGNATURE_WINDOW))
    exe = finder("caj2pdf") if offset < 0 else None
    if offset < 0 and not exe:
        raise ValueError(tr("err.caj_unsupported"))

    tmp = Path(tempfile.mkdtemp(prefix="leitor_"))
    try:
        pdf = tmp / f"{path.stem}.pdf"
        if offset >= 0:
            with path.open("rb") as src, pdf.open("wb") as dst:
                src.seek(offset)
                shutil.copyfileobj(src, dst)
        else:
            try:
                proc = runner([exe, "convert", str(path), "-o", str(pdf)], timeout=DJVU_TIMEOUT, should_stop=should_stop)
            except TimeoutError as exc:
                raise ValueError(tr("err.tool_timeout")) from exc
            if proc.returncode != 0 or not pdf.is_file() or pdf.stat().st_size == 0:
                raise ValueError(tr("err.convert_failed", err=_tail(proc) or path.name))
        result = opener(pdf, should_stop)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    if result.kind == "pdfpages":
        result.tmpdir = str(tmp)            # as páginas são desenhadas a partir deste PDF: ele fica até fechar
    else:
        shutil.rmtree(tmp, ignore_errors=True)
    return result
