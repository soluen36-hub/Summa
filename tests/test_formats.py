import io
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

from leitor import formats, i18n, loaders, loaders_ebook, loaders_office, loaders_special, toolrun
from leitor.constants import supported_filter
from leitor.loaders_ebook import mobi_to_html, palmdoc_decompress

from .helpers import make_mobi, tiny_png

OFFICE = toolrun.find_tool("soffice")


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        i18n.set_language("pt")
        self.addCleanup(self._tmp.cleanup)
        self.addCleanup(i18n.set_language, "pt")

    def cleanup_result(self, res):
        import shutil
        if res.tmpdir:
            self.addCleanup(shutil.rmtree, res.tmpdir, True)


class RegistryTest(Base):
    def test_every_format_has_a_loader_and_back(self):
        self.assertEqual(sorted(formats.all_extensions()), sorted(loaders.LOADERS))

    def test_requested_extensions_present(self):
        for ext in (".mobi", ".azw3", ".fb2", ".docx", ".doc", ".rtf", ".md", ".html", ".chm",
                    ".djvu", ".caj", ".pptx", ".ppt"):
            self.assertIn(ext, loaders.LOADERS)

    def test_dialog_filter(self):
        flt = supported_filter()
        groups = flt.split(";;")
        self.assertTrue(groups[0].startswith("Livros (") and "*.mobi" in groups[0] and "*.pptx" in groups[0])
        self.assertIn("E-books (*.epub *.mobi", flt)
        for ext in formats.all_extensions():
            self.assertIn(f"*{ext}", groups[0])
        self.assertNotIn("filter.", flt)         # nenhum nome de chave sem traduzir
        i18n.set_language("ja")
        self.assertIn("電子書籍 (", supported_filter())

    def test_is_supported(self):
        self.assertTrue(formats.is_supported("C:/livros/A.MOBI"))
        self.assertFalse(formats.is_supported("a.exe"))
        self.assertFalse(formats.is_supported("semextensao"))

    def test_external_tools_listed(self):
        for ext in formats.NEEDS_EXTERNAL:
            self.assertIn(ext, loaders.LOADERS)


class Fb2Test(Base):
    FB2 = """<?xml version="1.0" encoding="utf-8"?>
<FictionBook xmlns="http://www.gribuser.ru/xml/fictionbook/2.0" xmlns:l="http://www.w3.org/1999/xlink">
<description><title-info><author><first-name>Machado</first-name><last-name>de Assis</last-name></author>
<book-title>Dom Casmurro</book-title><annotation><p>Um clássico.</p></annotation></title-info></description>
<body><title><p>Capítulo único</p></title>
<section><title><p>I</p></title><p>Era <emphasis>uma vez</emphasis> um <strong>bentinho</strong> &amp; amigos.</p><empty-line/>
<poem><stanza><v>verso um</v><v>verso dois</v></stanza></poem>
<cite><p>citação</p><text-author>Fulano</text-author></cite><p>Nota<a l:href="#n1" type="note">[1]</a></p></section></body>
<body name="notes"><section id="n1"><title><p>1</p></title><p>Texto da nota</p></section></body></FictionBook>"""

    def test_load(self):
        p = self.dir / "dom.fb2"
        p.write_text(self.FB2, encoding="utf-8")
        res = loaders.LOADERS[".fb2"](p)
        self.assertEqual(res.kind, "text")
        self.assertEqual(res.title, "Dom Casmurro")
        for piece in ("Machado de Assis", "Um clássico.", "<i>uma vez</i>", "<b>bentinho</b> &amp; amigos",
                      "verso um<br>verso dois", "<blockquote>", "Fulano", "Texto da nota", "<hr>"):
            self.assertIn(piece, res.html)
        self.assertLess(res.html.index("bentinho"), res.html.index("Texto da nota"))   # notas no fim

    def test_windows1251(self):
        p = self.dir / "ru.fb2"
        xml = self.FB2.replace("utf-8", "windows-1251").replace("Era", "Привет").replace("Capítulo único", "Глава")
        xml = xml.replace("Dom Casmurro", "Книга").replace("Machado", "Лев").replace("de Assis", "Толстой")
        xml = xml.replace("Um clássico.", "Классика").replace("citação", "цитата").replace("Nota", "Заметка")
        p.write_bytes(xml.encode("cp1251"))
        res = loaders_ebook.load_fb2(p)
        self.assertIn("Привет", res.html)
        self.assertEqual(res.title, "Книга")

    def test_invalid_and_empty(self):
        p = self.dir / "x.fb2"
        p.write_text("isso não é xml", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "FB2 válido"):
            loaders_ebook.load_fb2(p)
        p.write_text("<html><body/></html>", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "FB2 válido"):
            loaders_ebook.load_fb2(p)
        p.write_text('<FictionBook><description/><body><section/></body></FictionBook>', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "não tem texto"):
            loaders_ebook.load_fb2(p)

    def test_stop(self):
        p = self.dir / "dom.fb2"
        p.write_text(self.FB2, encoding="utf-8")
        with self.assertRaises(InterruptedError):
            loaders_ebook.load_fb2(p, lambda: True)


class MobiTest(Base):
    HTML = ("<html><head><title>x</title></head><body><h1 id=\"a\">Capítulo 1</h1>"
            "<p>Olá, mundo! Ação e coração.</p><mbp:pagebreak/><p><b>Fim</b> <a filepos=0000123>link</a></p>"
            "<img recindex=\"00001\"/></body></html>")

    def load(self, **kw):
        p = make_mobi(self.dir / "livro.mobi", kw.pop("text", self.HTML), **kw)
        return loaders.LOADERS[".mobi"](p)

    def test_palmdoc_vectors(self):
        self.assertEqual(palmdoc_decompress(b"abc"), b"abc")
        self.assertEqual(palmdoc_decompress(b"\x03xyz"), b"xyz")                  # 1..8: cópia literal
        self.assertEqual(palmdoc_decompress(b"\xc1"), b" A")                      # >=0xC0: espaço + caractere
        self.assertEqual(palmdoc_decompress(b"abc\x80\x18"), b"abcabc")           # distância 3, comprimento 3
        self.assertEqual(palmdoc_decompress(b"abc\x80\x1b"), b"abcabcabc")        # distância 3, comprimento 6
        self.assertEqual(palmdoc_decompress(b"a\x80\x08"), b"aaaa")               # distância 1: repete o último byte
        self.assertEqual(palmdoc_decompress(b"\x80\x00"), b"")                    # distância inválida: ignorada
        self.assertEqual(palmdoc_decompress(b"ab\x80"), b"ab")                    # truncado: não quebra

    def test_load_compressed(self):
        res = self.load()
        self.assertEqual(res.kind, "text")
        self.assertEqual(res.title, "Livro de teste")
        self.assertIn("<h1>Capítulo 1</h1>", res.html)
        self.assertIn("Ação e coração", res.html)
        self.assertIn("<hr>", res.html)                       # quebra de página
        for gone in ("<img", "filepos", "mbp:", "<html", "<head", "<body", "recindex", ' id='):
            self.assertNotIn(gone, res.html)
        self.assertIn("<b>Fim</b>", res.html)

    def test_uncompressed_utf8_with_trailing_entries(self):
        res = self.load(compression=1, encoding=65001, trailing=True, title="Título ç")
        self.assertIn("Ação e coração", res.html)
        self.assertNotIn("JUNK", res.html)
        self.assertEqual(res.title, "Título ç")

    def test_trailing_entries_with_compression(self):
        res = self.load(trailing=True)
        self.assertNotIn("JUNK", res.html)
        self.assertIn("Olá, mundo!", res.html)

    def test_long_book_many_records(self):
        text = "<html><body>" + "".join(f"<p>Parágrafo número {i} com acentuação.</p>" for i in range(600)) + "</body></html>"
        res = self.load(text=text)
        self.assertIn("Parágrafo número 0 ", res.html)
        self.assertIn("Parágrafo número 599 ", res.html)
        self.assertEqual(res.html.count("<p>"), 600)

    def test_title_from_exth(self):
        res = self.load(exth={503: "Título do EXTH".encode("cp1252"), 100: b"Autor"})
        self.assertEqual(res.title, "Título do EXTH")

    def test_kf8_joint_file_uses_new_text(self):
        res = self.load(text="<html><body><p>texto antigo MOBI6</p></body></html>",
                        kf8_after="<html><head/><body aid=\"1\"><div aid=\"2\"><p>texto novo KF8 çã</p></div></body></html>",
                        title="Misto")
        self.assertIn("texto novo KF8 çã", res.html)
        self.assertNotIn("antigo", res.html)
        self.assertEqual(res.title, "Misto")

    def test_plain_palmdoc_text(self):
        res = self.load(text="Primeiro parágrafo.\n\nSegundo.")
        self.assertIn("<p>Primeiro parágrafo.</p>", res.html)

    def test_drm_and_unsupported_compression(self):
        with self.assertRaisesRegex(ValueError, "DRM"):
            self.load(crypto=2)
        with self.assertRaisesRegex(ValueError, "HUFF"):
            self.load(compression=17480)

    def test_invalid_files(self):
        p = self.dir / "x.mobi"
        for data in (b"", b"nada a ver" * 20, b"\0" * 59 + b"BOOKMOBI" + b"\0" * 100):
            p.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "MOBI/AZW válido"):
                loaders.LOADERS[".mobi"](p)

    def test_empty_book(self):
        with self.assertRaisesRegex(ValueError, "texto legível"):
            self.load(text="<html><body><p> </p></body></html>")

    def test_stop(self):
        p = make_mobi(self.dir / "l.azw3", self.HTML)
        with self.assertRaises(InterruptedError):
            loaders.LOADERS[".azw3"](p, lambda: True)

    def test_markup_cleaning(self):
        out = mobi_to_html('<p class="x" style="color:red">a<font size=3 face=Arial>b</font></p><a></a>')
        self.assertEqual(out, "<p>a<font>b</font></p>")


class TitleTest(unittest.TestCase):
    def test_useful_title(self):
        for junk in ("Word Document", "Document1", "Microsoft Word - a.doc", "Untitled", "  ", None, "PowerPoint Presentation"):
            self.assertEqual(loaders_office.useful_title(junk, "arq"), "arq", junk)
        self.assertEqual(loaders_office.useful_title(" Relatório  anual ", "arq"), "Relatório anual")


class DocxTest(Base):
    def build(self):
        import docx
        d = docx.Document()
        d.core_properties.title = "Relatório"
        d.add_heading("Título principal", 0)
        d.add_heading("Seção um", 1)
        p = d.add_paragraph("Texto com ")
        p.add_run("negrito").bold = True
        p.add_run(" e ")
        p.add_run("itálico").italic = True
        d.add_paragraph("item A", style="List Bullet")
        d.add_paragraph("item B", style="List Bullet")
        d.add_paragraph("passo 1", style="List Number")
        t = d.add_table(rows=2, cols=2)
        t.cell(0, 0).text, t.cell(0, 1).text, t.cell(1, 0).text, t.cell(1, 1).text = "a", "b", "c", "d"
        d.add_paragraph("depois da tabela & <tag>")
        d.add_picture(io.BytesIO(tiny_png(w=40, h=30)), width=None)
        path = self.dir / "r.docx"
        d.save(path)
        return path

    def test_structure(self):
        res = loaders.LOADERS[".docx"](self.build())
        self.cleanup_result(res)
        self.assertEqual(res.title, "Relatório")
        h = res.html
        for piece in ("<h1>Título principal</h1>", "<h2>Seção um</h2>", "<b>negrito</b>", "<i>itálico</i>",
                      "<ul><li>item A</li><li>item B</li></ul>", "<ol><li>passo 1</li></ol>",
                      "<td>a</td><td>b</td>", "depois da tabela &amp; &lt;tag&gt;"):
            self.assertIn(piece, h)
        self.assertLess(h.index("item B"), h.index("passo 1"))
        self.assertLess(h.index("<table"), h.index("depois da tabela"))

    def test_image_saved_and_referenced(self):
        res = loaders.LOADERS[".docx"](self.build())
        self.cleanup_result(res)
        self.assertTrue(res.tmpdir)
        imgs = list(Path(res.tmpdir).iterdir())
        self.assertEqual(len(imgs), 1)
        self.assertIn(imgs[0].as_uri(), res.html)
        self.assertIn('width="40"', res.html)

    def test_invalid_and_empty(self):
        p = self.dir / "x.docx"
        p.write_bytes(b"nao e zip")
        with self.assertRaisesRegex(ValueError, "DOCX válido"):
            loaders_office.load_docx(p)
        import docx
        docx.Document().save(p)
        with self.assertRaisesRegex(ValueError, "não tem texto"):
            loaders_office.load_docx(p)

    def test_stop(self):
        with self.assertRaises(InterruptedError):
            loaders_office.load_docx(self.build(), lambda: True)


class PptxTest(Base):
    def build(self):
        from pptx import Presentation
        from pptx.util import Inches
        prs = Presentation()
        prs.core_properties.title = "Aula"
        s1 = prs.slides.add_slide(prs.slide_layouts[0])
        s1.shapes.title.text = "Abertura"
        s1.placeholders[1].text = "Subtítulo"
        s2 = prs.slides.add_slide(prs.slide_layouts[1])
        s2.shapes.title.text = "Tópicos"
        tf = s2.placeholders[1].text_frame
        tf.text = "primeiro"
        tf.add_paragraph().text = "segundo"
        tf.paragraphs[1].level = 1
        s2.notes_slide.notes_text_frame.text = "lembrar do exemplo"
        s3 = prs.slides.add_slide(prs.slide_layouts[5])
        s3.shapes.title.text = "Dados"
        s3.shapes.add_picture(io.BytesIO(tiny_png(w=20, h=20)), Inches(1), Inches(2))
        tbl = s3.shapes.add_table(1, 2, Inches(1), Inches(4), Inches(4), Inches(1)).table
        tbl.cell(0, 0).text, tbl.cell(0, 1).text = "x", "y"
        box = s3.shapes.add_textbox(Inches(1), Inches(6), Inches(2), Inches(1))
        box.text_frame.text = "caixa & texto"
        path = self.dir / "a.pptx"
        prs.save(path)
        return path

    def test_structure(self):
        res = loaders.LOADERS[".pptx"](self.build())
        self.cleanup_result(res)
        h = res.html
        self.assertEqual((res.title, res.pdf_pages), ("Aula", 3))
        for piece in ("— Slide 1 —", "— Slide 3 —", "<h2>Abertura</h2>", "<i>Subtítulo</i>", "<h2>Tópicos</h2>",
                      "<li>primeiro</li>", "<li>&nbsp;&nbsp;&nbsp;&nbsp;segundo</li>", "Notas: lembrar do exemplo",
                      "<td>x</td><td>y</td>", "caixa &amp; texto", "<img src="):
            self.assertIn(piece, h)
        self.assertLess(h.index("— Slide 2 —"), h.index("Tópicos"))
        # o marcador é reconhecido pela barra de progresso da janela
        from leitor.constants import PAGE_RE
        self.assertTrue(PAGE_RE.match("— Slide 3 —"))

    def test_marker_follows_language(self):
        i18n.set_language("de")
        res = loaders_office.load_pptx(self.build())
        self.cleanup_result(res)
        self.assertIn("— Folie 2 —", res.html)

    def test_picture_file(self):
        res = loaders_office.load_pptx(self.build())
        self.cleanup_result(res)
        self.assertEqual(len(list(Path(res.tmpdir).iterdir())), 1)

    def test_invalid_and_empty(self):
        p = self.dir / "x.pptx"
        p.write_bytes(b"lixo")
        with self.assertRaisesRegex(ValueError, "PPTX válido"):
            loaders_office.load_pptx(p)
        from pptx import Presentation
        Presentation().save(p)
        with self.assertRaisesRegex(ValueError, "nem imagens"):
            loaders_office.load_pptx(p)


class HtmlTest(Base):
    def test_clean_and_title(self):
        (self.dir / "img").mkdir()
        (self.dir / "img" / "foto 1.png").write_bytes(tiny_png(w=30, h=30))
        page = self.dir / "p.html"
        page.write_bytes(("<!DOCTYPE html><html><head><meta charset=\"windows-1252\"><title> Minha  página </title>"
                          "<style>p{color:red}</style><script>alert(1)</script></head>"
                          "<body onload=\"x()\"><h1 class=\"t\" style=\"color:red\">Ação</h1>"
                          "<p onclick=\"evil()\">Texto <a href=\"javascript:alert(1)\">mau</a> <a href=\"http://x.y\">bom</a></p>"
                          "<img src=\"img/foto%201.png\"><img src=\"http://tracker/x.gif\"><img src=\"data:image/png;base64,AA\">"
                          "<img src=\"../fora.png\"><form><input></form><!-- comentário --></body></html>").encode("cp1252"))
        res = loaders.LOADERS[".html"](page)
        h = res.html
        self.assertEqual(res.title, "Minha página")
        self.assertIn("<h1>Ação</h1>", h)
        for gone in ("alert", "onclick", "onload", "javascript", "style", "tracker", "data:image", "fora.png",
                     "<form", "comentário", "<script"):
            self.assertNotIn(gone, h)
        self.assertIn('href="http://x.y"', h)
        self.assertEqual(h.count("<img"), 1)
        self.assertIn((self.dir / "img" / "foto 1.png").resolve().as_uri().replace(" ", "%20"), h)

    def test_charsets(self):
        self.assertEqual(loaders_office.decode_web_bytes("<p>é</p>".encode("utf-16")), "<p>é</p>")
        self.assertEqual(loaders_office.decode_web_bytes('<meta charset="iso-8859-1"><p>é</p>'.encode("latin-1")),
                         '<meta charset="iso-8859-1"><p>é</p>')
        self.assertEqual(loaders_office.decode_web_bytes('<?xml version="1.0" encoding="gbk"?><p>中文</p>'.encode("gbk")),
                         '<?xml version="1.0" encoding="gbk"?><p>中文</p>')
        self.assertEqual(loaders_office.decode_web_bytes(b"<p>caf\xc3\xa9</p>"), "<p>café</p>")
        self.assertEqual(loaders_office.decode_web_bytes(b'<meta charset="inventado"><p>caf\xc3\xa9</p>'),
                         '<meta charset="inventado"><p>café</p>')

    def test_xhtml_and_empty(self):
        p = self.dir / "a.xhtml"
        p.write_text('<?xml version="1.0"?><html xmlns="x"><body><p>oi</p></body></html>', encoding="utf-8")
        self.assertEqual(loaders_office.load_html(p).html, "<p>oi</p>")
        p.write_text("<html><body><script>1</script></body></html>", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "texto legível"):
            loaders_office.load_html(p)

    def test_fragment_without_body(self):
        self.assertEqual(loaders_office.clean_web_html("<p>solto</p>"), "<p>solto</p>")


class ChmTest(Base):
    def extractor(self, files):
        def run(path, dest, should_stop=lambda: False):
            for name, content in files.items():
                f = dest / name
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
        return run

    FILES = {
        "b.htm": "<html><head><title>Capítulo B</title></head><body><p>texto B</p></body></html>",
        "a.htm": "<html><body><p>texto A</p><img src=\"img/f.png\"></body></html>",
        "c.htm": "<html><body><p>texto C</p></body></html>",
        "img/f.png": tiny_png(w=10, h=10),
        "#SYSTEM": b"x", "$WWKeywordLinks/x.htm": "<p>lixo</p>",
        "toc.hhc": '<UL><LI><OBJECT type="text/sitemap"><param name="Name" value="B"><param name="Local" value="B.htm#topo"></OBJECT>'
                   '<LI><OBJECT type="text/sitemap"><param name="Local" value="a.htm"></OBJECT></UL>',
        "p.hhp": "[OPTIONS]\r\nTitle=Manual do Usuário\r\n",
    }

    def test_toc_order_title_images(self):
        p = self.dir / "m.chm"
        p.write_bytes(b"ITSF")
        res = loaders_office.load_chm(p, extractor=self.extractor(self.FILES))
        self.cleanup_result(res)
        h = res.html
        self.assertEqual(res.title, "Manual do Usuário")
        self.assertLess(h.index("texto B"), h.index("texto A"))      # ordem do sumário
        self.assertLess(h.index("texto A"), h.index("texto C"))      # fora do sumário: depois
        self.assertNotIn("lixo", h)
        self.assertEqual(h.count("<img"), 1)
        self.assertTrue(Path(res.tmpdir).is_dir())                   # imagens ficam até fechar o livro

    def test_title_falls_back_to_first_page(self):
        files = {k: v for k, v in self.FILES.items() if k != "p.hhp"}
        res = loaders_office.load_chm(self.dir / "m.chm", extractor=self.extractor(files))
        self.cleanup_result(res)
        self.assertEqual(res.title, "Capítulo B")

    def test_empty_cleans_tmp(self):
        made = []
        orig = tempfile.mkdtemp
        tempfile.mkdtemp = lambda *a, **k: (made.append(orig(*a, **k)) or made[-1])
        try:
            with self.assertRaisesRegex(ValueError, "páginas legíveis"):
                loaders_office.load_chm(self.dir / "m.chm", extractor=self.extractor({"x.txt": "nada"}))
        finally:
            tempfile.mkdtemp = orig
        self.assertFalse(os.path.exists(made[0]))

    def test_no_tool_message(self):
        with self.assertRaisesRegex(ValueError, "7-Zip"):
            loaders_office.extract_chm(self.dir / "m.chm", self.dir / "out", finder=lambda t: None)

    def test_extract_runs_7z_then_falls_back(self):
        calls = []

        def finder(name):
            return {"7z": "/x/7z", "extract_chmLib": "/x/ecl"}.get(name)

        def runner(cmd, timeout, should_stop):
            calls.append(cmd[0])
            if cmd[0] == "/x/ecl":
                (self.dir / "out" / "a.htm").write_text("<p>a</p>")
            return None
        loaders_office.extract_chm(self.dir / "m.chm", self.dir / "out", runner=runner, finder=finder)
        self.assertEqual(calls, ["/x/7z", "/x/ecl"])

    def test_timeout_becomes_message(self):
        def runner(cmd, timeout, should_stop):
            raise TimeoutError
        with self.assertRaisesRegex(ValueError, "demorou demais"):
            loaders_office.extract_chm(self.dir / "m.chm", self.dir / "out", runner=runner, finder=lambda t: "/x/7z")


class LegacyOfficeTest(Base):
    def test_no_libreoffice(self):
        p = self.dir / "a.doc"
        p.write_bytes(b"x")
        with self.assertRaisesRegex(ValueError, r"\.doc precisam do LibreOffice"):
            loaders_office.load_doc(p, finder=lambda t: None)
        with self.assertRaisesRegex(ValueError, r"\.ppt precisam do LibreOffice"):
            loaders_office.load_ppt(self.dir / "a.ppt", finder=lambda t: None)

    def test_doc_falls_back_to_antiword(self):
        p = self.dir / "a.doc"
        p.write_bytes(b"x")
        seen = []

        def runner(cmd, timeout, should_stop):
            seen.append(cmd)
            return type("P", (), {"returncode": 0, "stdout": "Olá, doc.\n\nSegundo.".encode(), "stderr": b""})()
        res = loaders_office.load_doc(p, runner=runner, finder=lambda t: "/x/antiword" if t == "antiword" else None)
        self.assertIn("<p>Olá, doc.</p>", res.html)
        self.assertEqual(seen[0][:3], ["/x/antiword", "-m", "UTF-8.txt"])

    def test_conversion_failure_message(self):
        p = self.dir / "a.ppt"
        p.write_bytes(b"x")
        runner = lambda cmd, timeout, should_stop: type("P", (), {"returncode": 1, "stderr": b"\nboom\n"})()  # noqa: E731
        with self.assertRaisesRegex(ValueError, "converter.*boom"):
            loaders_office.load_ppt(p, runner=runner, finder=lambda t: "/x/soffice")

    def test_command_line_uses_private_profile(self):
        p = self.dir / "a.ppt"
        p.write_bytes(b"x")
        seen = []

        def runner(cmd, timeout, should_stop):
            seen.append(cmd)
            raise TimeoutError
        with self.assertRaisesRegex(ValueError, "demorou demais"):
            loaders_office.load_ppt(p, runner=runner, finder=lambda t: "/x/soffice")
        cmd = seen[0]
        self.assertIn("--headless", cmd)
        self.assertTrue(any(c.startswith("-env:UserInstallation=file:") for c in cmd))
        self.assertEqual(cmd[cmd.index("--convert-to") + 1], "pptx")

    @unittest.skipUnless(OFFICE, "LibreOffice não instalado")
    def test_real_doc_and_ppt_through_libreoffice(self):
        import subprocess
        import docx
        from pptx import Presentation
        d = docx.Document()
        d.add_heading("Documento antigo", 1)
        d.add_paragraph("Conteúdo do arquivo DOC com acentuação.")
        d.save(self.dir / "velho.docx")
        prs = Presentation()
        s = prs.slides.add_slide(prs.slide_layouts[1])
        s.shapes.title.text = "Slide antigo"
        s.placeholders[1].text = "ponto único"
        prs.save(self.dir / "velho.pptx")
        for src, fmt in (("velho.docx", "doc"), ("velho.pptx", "ppt")):
            subprocess.run([OFFICE, "-env:UserInstallation=" + (self.dir / "prof").as_uri(), "--headless",
                            "--convert-to", fmt, "--outdir", str(self.dir), str(self.dir / src)],
                           check=True, capture_output=True, timeout=240)
        doc = loaders.LOADERS[".doc"](self.dir / "velho.doc")
        self.assertIn("Conteúdo do arquivo DOC com acentuação.", doc.html)
        self.assertIn("Documento antigo", doc.html)
        self.assertEqual(doc.title, "velho")
        ppt = loaders.LOADERS[".ppt"](self.dir / "velho.ppt")
        self.cleanup_result(ppt)
        self.assertIn("Slide antigo", ppt.html)
        self.assertIn("ponto único", ppt.html)
        self.assertEqual(ppt.pdf_pages, 1)


class DjvuCajTest(Base):
    OK = type("P", (), {"returncode": 0, "stderr": b""})

    def test_djvu_no_tool(self):
        with self.assertRaisesRegex(ValueError, "DjVuLibre"):
            loaders_special.load_djvu(self.dir / "a.djvu", finder=lambda t: None)

    def test_djvu_success_keeps_pdf_until_closed(self):
        src = self.dir / "livro.djvu"
        src.write_bytes(b"AT&TFORM")
        seen = {}

        def runner(cmd, timeout, should_stop):
            seen["cmd"] = cmd
            Path(cmd[-1]).write_bytes(b"%PDF-1.4 x")
            return self.OK()

        def to_pages(pdf, title, tmp):
            from leitor.loadbase import LoadResult
            return LoadResult("pdfpages", title, pdf_pages=7, pdf_path=str(pdf), tmpdir=str(tmp))
        res = loaders_special.load_djvu(src, runner=runner, finder=lambda t: "/x/ddjvu", to_pages=to_pages)
        self.cleanup_result(res)
        self.assertEqual(seen["cmd"][:2], ["/x/ddjvu", "-format=pdf"])
        self.assertEqual((res.kind, res.title, res.pdf_pages), ("pdfpages", "livro", 7))
        self.assertTrue(Path(res.pdf_path).is_file())

    def test_djvu_failure_cleans_up(self):
        made = []
        orig = tempfile.mkdtemp
        tempfile.mkdtemp = lambda *a, **k: (made.append(orig(*a, **k)) or made[-1])
        try:
            runner = lambda cmd, timeout, should_stop: type("P", (), {"returncode": 1, "stderr": b"x\nCorrompido"})()  # noqa: E731
            with self.assertRaisesRegex(ValueError, "converter este DJVU: Corrompido"):
                loaders_special.load_djvu(self.dir / "a.djvu", runner=runner, finder=lambda t: "/x/ddjvu")
        finally:
            tempfile.mkdtemp = orig
        self.assertFalse(os.path.exists(made[0]))

    def test_djvu_empty_output_is_failure(self):
        runner = lambda cmd, timeout, should_stop: self.OK()  # noqa: E731   (não criou o PDF)
        with self.assertRaisesRegex(ValueError, "converter este DJVU"):
            loaders_special.load_djvu(self.dir / "a.djvu", runner=runner, finder=lambda t: "/x/ddjvu")

    def test_caj_that_is_a_pdf(self):
        src = self.dir / "artigo.caj"
        src.write_bytes(b"CAJ-HEADER\x00\x01" + b"%PDF-1.5\nconteudo")
        got = {}

        def opener(pdf, should_stop):
            from leitor.loadbase import LoadResult
            got["head"] = Path(pdf).read_bytes()[:8]
            got["name"] = Path(pdf).name
            return LoadResult("pdfpages", "artigo", pdf_pages=3, pdf_path=str(pdf))
        res = loaders_special.load_caj(src, opener=opener)
        self.cleanup_result(res)
        self.assertEqual(got["head"], b"%PDF-1.5")                    # cabeçalho extra cortado
        self.assertEqual(got["name"], "artigo.pdf")
        self.assertTrue(Path(res.pdf_path).is_file() and res.tmpdir)  # PDF fica para desenhar as páginas

    def test_caj_text_result_removes_tmp(self):
        src = self.dir / "a.caj"
        src.write_bytes(b"%PDF-1.4 x")
        kept = []

        def opener(pdf, should_stop):
            from leitor.loadbase import LoadResult
            kept.append(Path(pdf).parent)
            return LoadResult("text", "a", html="<p>x</p>")
        res = loaders_special.load_caj(src, opener=opener)
        self.assertEqual(res.kind, "text")
        self.assertFalse(kept[0].exists())

    def test_caj_proprietary_without_tool(self):
        src = self.dir / "a.caj"
        src.write_bytes(b"HN" + b"\x00" * 200)
        with self.assertRaisesRegex(ValueError, "caj2pdf"):
            loaders_special.load_caj(src, finder=lambda t: None)

    def test_caj_proprietary_with_caj2pdf(self):
        src = self.dir / "a.caj"
        src.write_bytes(b"HN" + b"\x00" * 200)

        def runner(cmd, timeout, should_stop):
            self.assertEqual(cmd[:2], ["/x/caj2pdf", "convert"])
            Path(cmd[-1]).write_bytes(b"%PDF-1.4 ok")
            return self.OK()

        def opener(pdf, should_stop):
            from leitor.loadbase import LoadResult
            return LoadResult("pdfpages", "a", pdf_pages=1, pdf_path=str(pdf))
        res = loaders_special.load_caj(src, runner=runner, finder=lambda t: "/x/caj2pdf", opener=opener)
        self.cleanup_result(res)
        self.assertEqual(res.pdf_pages, 1)


class ToolRunTest(Base):
    def test_run_and_output(self):
        proc = toolrun.run([sys.executable, "-c", "import sys; print('ola'); sys.stderr.write('err')"])
        self.assertEqual((proc.returncode, proc.stdout.strip(), proc.stderr), (0, b"ola", b"err"))

    def test_timeout_and_cancel(self):
        slow = [sys.executable, "-c", "import time; time.sleep(30)"]
        with self.assertRaises(TimeoutError):
            toolrun.run(slow, timeout=0.3)
        with self.assertRaises(InterruptedError):
            toolrun.run(slow, timeout=30, should_stop=lambda: True)

    def test_find_tool_in_default_folder(self):
        folder = self.dir / "7-Zip"
        folder.mkdir()
        (folder / "7z.exe").write_bytes(b"")
        old_path, os.environ["PATH"] = os.environ["PATH"], ""
        old_dirs, toolrun.candidate_dirs = toolrun.candidate_dirs, lambda tool, platform=None, env=None: [str(folder)]
        try:
            self.assertEqual(toolrun.find_tool("7z"), str(folder / "7z.exe"))
            self.assertIsNone(toolrun.find_tool("ddjvu"))
        finally:
            os.environ["PATH"] = old_path
            toolrun.candidate_dirs = old_dirs

    def test_candidate_dirs(self):
        env = {"ProgramFiles": r"C:\PF", "ProgramFiles(x86)": r"C:\PF86"}
        self.assertEqual(toolrun.candidate_dirs("soffice", "win32", env),
                         [r"C:\PF\LibreOffice\program", r"C:\PF86\LibreOffice\program"])
        self.assertEqual(toolrun.candidate_dirs("7z", "win32", {}), [])        # variável ausente: ignora
        self.assertEqual(toolrun.candidate_dirs("soffice", "darwin"), ["/Applications/LibreOffice.app/Contents/MacOS"])
        self.assertEqual(toolrun.candidate_dirs("soffice", "linux"), [])


if __name__ == "__main__":
    unittest.main()
