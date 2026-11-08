import shutil
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

from leitor import loaders
from tests.helpers import tiny_png


class LooksScannedTest(unittest.TestCase):
    def test_no_text_is_scanned(self):
        self.assertTrue(loaders.looks_scanned(0, 12))

    def test_nearly_empty_ocr_layer_is_scanned(self):
        # 223 páginas com só um número de página cada (~3 caracteres)
        self.assertTrue(loaders.looks_scanned(223 * 3, 223))

    def test_normal_text_is_not_scanned(self):
        self.assertFalse(loaders.looks_scanned(1800 * 10, 10))

    def test_zero_pages_examined_does_not_crash(self):
        self.assertTrue(loaders.looks_scanned(0, 0))


@unittest.skipUnless(find_spec("fitz"), "PyMuPDF não instalado")
class PdfModesTest(unittest.TestCase):
    def setUp(self):
        import fitz
        self.dir = Path(tempfile.mkdtemp(prefix="leitor_test_"))
        self.addCleanup(shutil.rmtree, self.dir, True)

        doc = fitz.open()
        for i in range(3):
            doc.new_page().insert_text((72, 72), "Texto de verdade nesta pagina. " * 8 + str(i))
        self.text_pdf = self.dir / "texto.pdf"
        doc.save(str(self.text_pdf))
        doc.close()

        doc = fitz.open()  # "digitalizado": só imagens, sem camada de texto
        for _ in range(15):
            page = doc.new_page()
            page.insert_image(fitz.Rect(50, 50, 300, 400), stream=tiny_png(w=40, h=60))
        self.scan_pdf = self.dir / "scan.pdf"
        doc.save(str(self.scan_pdf))
        doc.close()

    def test_text_pdf_opens_as_text(self):
        res = loaders.load_pdf(self.text_pdf)
        self.assertEqual(res.kind, "text")
        self.assertEqual(res.pdf_pages, 3)

    def test_scanned_pdf_opens_as_pages(self):
        res = loaders.load_pdf(self.scan_pdf)
        self.assertEqual((res.kind, res.pdf_pages), ("pdfpages", 15))
        self.assertEqual(res.pdf_path, str(self.scan_pdf))

    def test_force_pages_on_text_pdf(self):
        res = loaders.load_pdf(self.text_pdf, force_pages=True)
        self.assertEqual(res.kind, "pdfpages")

    def test_natural_size_is_in_96_dpi_pixels(self):
        from leitor.pdfpages import PdfPageSource
        src = PdfPageSource(str(self.scan_pdf))
        try:
            w, h = src.natural_size(0)
            self.assertAlmostEqual(w, 595 * 96 / 72, delta=3)   # página padrão do PyMuPDF: A4 (595 x 842 pt)
            self.assertGreater(h, w)
            with self.assertRaises(IndexError):
                src.natural_size(99)
        finally:
            src.close()

    def test_page_source_renders_requested_width(self):
        from leitor.pdfpages import PdfPageSource
        src = PdfPageSource(str(self.scan_pdf))
        try:
            self.assertEqual(src.count, 15)
            page = src.render(0, 600)
            self.assertAlmostEqual(page.width, 600, delta=2)
            self.assertGreater(page.height, page.width)  # página em pé (A4/Letter)
            self.assertGreaterEqual(page.stride, page.width * 3)
            self.assertEqual(len(page.samples), page.stride * page.height)
            with self.assertRaises(IndexError):
                src.render(99, 600)
        finally:
            src.close()
        src.close()  # fechar duas vezes é inofensivo


if __name__ == "__main__":
    unittest.main()
