import shutil
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

from leitor import loaders
from tests.helpers import make_cbz


class TempDirCase(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="leitor_test_"))
        self.addCleanup(shutil.rmtree, self.dir, True)

    def write(self, name: str, content, mode="w") -> Path:
        p = self.dir / name
        if mode == "wb":
            p.write_bytes(content)
        else:
            p.write_text(content, encoding="utf-8")
        return p


class HelpersTest(unittest.TestCase):
    def test_natural_sort(self):
        names = ["pag10.jpg", "pag2.jpg", "pag1.jpg"]
        self.assertEqual(sorted(names, key=loaders._natural_key), ["pag1.jpg", "pag2.jpg", "pag10.jpg"])

    def test_text_to_html_escapes_and_splits(self):
        out = loaders._text_to_html("a < b\nlinha 2\n\nsegundo")
        self.assertEqual(out, "<p>a &lt; b<br>linha 2</p><p>segundo</p>")

    def test_decode_falls_back_to_cp1252(self):
        self.assertEqual(loaders._decode_text("ação".encode("cp1252")), "ação")
        self.assertEqual(loaders._decode_text("ação".encode("utf-8")), "ação")

    def test_clean_epub_html_removes_inline_style_but_keeps_text(self):
        html = '<html><body><p style="color:red" class="x">olá <img src="a.png"></p><script>x()</script></body></html>'
        out = loaders._clean_epub_html(html)
        self.assertIn("olá", out)
        self.assertNotIn("style", out)
        self.assertNotIn("script", out)
        self.assertNotIn("<img", out)


class TxtTest(TempDirCase):
    def test_load_txt(self):
        res = loaders.load_txt(self.write("livro.txt", "Capítulo 1\n\nTexto."))
        self.assertEqual((res.kind, res.title), ("text", "livro"))
        self.assertIn("<p>Capítulo 1</p>", res.html)

    def test_empty_txt_raises(self):
        with self.assertRaises(ValueError):
            loaders.load_txt(self.write("vazio.txt", "  \n "))


@unittest.skipUnless(find_spec("markdown"), "biblioteca markdown não instalada")
class MarkdownTest(TempDirCase):
    def test_title_and_front_matter(self):
        res = loaders.load_markdown(self.write("a.md", "---\nautor: x\n---\n# Meu Livro\n\ntexto"))
        self.assertEqual(res.title, "Meu Livro")
        self.assertNotIn("autor", res.html)

    def test_title_falls_back_to_file_name(self):
        res = loaders.load_markdown(self.write("sem_titulo.md", "só texto"))
        self.assertEqual(res.title, "sem_titulo")

    def test_two_space_nested_lists(self):
        res = loaders.load_markdown(self.write("l.md", "- a\n  - b\n"))
        self.assertEqual(res.html.count("<ul>"), 2)

    def test_images_become_alt_text(self):
        res = loaders.load_markdown(self.write("i.md", "![Capa do livro](c.png)"))
        self.assertIn("[Capa do livro]", res.html)
        self.assertNotIn("<img", res.html)


@unittest.skipUnless(find_spec("striprtf"), "biblioteca striprtf não instalada")
class RtfTest(TempDirCase):
    def test_load_rtf(self):
        res = loaders.load_rtf(self.write("a.rtf", r"{\rtf1\ansi Ola mundo}"))
        self.assertIn("Ola mundo", res.html)

    def test_invalid_rtf(self):
        with self.assertRaises(ValueError):
            loaders.load_rtf(self.write("b.rtf", "isto não é rtf"))


class ComicTest(TempDirCase):
    def test_cbz_pages_in_natural_order_and_junk_ignored(self):
        cbz = make_cbz(self.dir / "hq.cbz", [
            "pag10.png", "pag2.png", "pag1.png", "__MACOSX/pag0.png", ".oculto.png", "leia-me.txt", "pasta/",
        ])
        res = loaders.load_comic(cbz)
        self.addCleanup(shutil.rmtree, res.tmpdir, True)
        self.assertEqual(res.kind, "comic")
        self.assertEqual(len(res.pages), 3)
        self.assertEqual([Path(p).name for p in res.pages], ["00000.png", "00001.png", "00002.png"])
        self.assertTrue(all(Path(p).is_file() for p in res.pages))

    def test_cbz_without_images_raises_and_cleans_tmp(self):
        cbz = make_cbz(self.dir / "vazio.cbz", ["leia-me.txt"])
        before = set(Path(tempfile.gettempdir()).glob("leitor_*"))
        with self.assertRaises(ValueError):
            loaders.load_comic(cbz)
        after = set(Path(tempfile.gettempdir()).glob("leitor_*"))
        self.assertEqual(before, after)

    def test_stop_request_interrupts(self):
        cbz = make_cbz(self.dir / "hq.cbz", ["1.png", "2.png"])
        with self.assertRaises(InterruptedError):
            loaders.load_comic(cbz, should_stop=lambda: True)


@unittest.skipUnless(find_spec("fitz"), "PyMuPDF não instalado")
class PdfTest(TempDirCase):
    def test_pdf_text_and_pages(self):
        import fitz
        doc = fitz.open()
        for i in range(2):
            doc.new_page().insert_text((72, 72), f"Texto da pagina {i + 1}")
        pdf = self.dir / "a.pdf"
        doc.save(str(pdf))
        doc.close()
        res = loaders.load_pdf(pdf)
        self.assertEqual(res.pdf_pages, 2)
        self.assertIn("— Página 2 —", res.html)
        self.assertIn("Texto da pagina 1", res.html)


class RegistryTest(unittest.TestCase):
    def test_every_supported_extension_has_a_loader(self):
        for ext in (".pdf", ".epub", ".txt", ".md", ".markdown", ".rtf", ".cbz", ".cbr"):
            self.assertIn(ext, loaders.LOADERS)


if __name__ == "__main__":
    unittest.main()
