"""PDF desenhado página por página (para PDFs digitalizados ou quando o usuário prefere ver as páginas).

Sem Qt: devolve os pixels crus de cada página; quem desenha na tela é o ComicView.
Cada página só é renderizada quando é mostrada, então abrir um PDF de 500 páginas é instantâneo.
Use sempre na mesma thread (a da interface).
"""
from __future__ import annotations

from dataclasses import dataclass

from .i18n import tr

MAX_RENDER_WIDTH = 9000  # trava de segurança (o limite de pixels por página fica em viewmath.cap_scale)
POINTS_TO_PIXELS = 96 / 72  # 100% = 96 dpi, como nos leitores de PDF do Windows


@dataclass
class RenderedPage:
    width: int
    height: int
    stride: int      # bytes por linha
    samples: bytes   # RGB, 8 bits por canal


class PdfPageSource:
    def __init__(self, path: str):
        import fitz  # PyMuPDF

        self._doc = fitz.open(path)
        if self._doc.needs_pass:
            self._doc.close()
            raise ValueError(tr("err.pdf_password"))
        self.count = self._doc.page_count
        self._sizes: dict[int, tuple[float, float]] = {}
        if self.count == 0:
            self._doc.close()
            raise ValueError(tr("err.pdf_no_pages"))

    def natural_size(self, index: int) -> tuple[float, float]:
        """Tamanho da página em 100% (pixels lógicos), sem rotação."""
        if not 0 <= index < self.count:
            raise IndexError(index)
        size = self._sizes.get(index)
        if size is None:
            rect = self._doc[index].rect
            size = (max(1.0, rect.width * POINTS_TO_PIXELS), max(1.0, rect.height * POINTS_TO_PIXELS))
            self._sizes[index] = size
        return size

    def render(self, index: int, width_px: int) -> RenderedPage:
        """Desenha a página `index` (0 = primeira) com `width_px` pixels de largura."""
        import fitz

        if not 0 <= index < self.count:
            raise IndexError(index)
        width_px = max(100, min(int(width_px), MAX_RENDER_WIDTH))
        page = self._doc[index]
        zoom = width_px / max(1.0, page.rect.width)
        pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)  # sempre RGB
        return RenderedPage(pix.width, pix.height, pix.stride, bytes(pix.samples))

    def page_size(self, index: int) -> tuple[float, float]:
        """Tamanho natural da página em pixels a 96 dpi (100% de zoom), já considerando a rotação do PDF."""
        rect = self._doc[index].rect
        return rect.width * 96 / 72, rect.height * 96 / 72

    def close(self):
        doc, self._doc = getattr(self, "_doc", None), None
        if doc is not None:
            doc.close()
