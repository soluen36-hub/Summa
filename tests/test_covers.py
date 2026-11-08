import os
import shutil
import tempfile
import unittest
from pathlib import Path

from leitor import covers
from tests.helpers import make_cbz, make_epub_with_cover, tiny_png


class CoversTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="leitor_test_"))
        self.addCleanup(shutil.rmtree, self.dir, True)

    def test_cover_key_changes_when_file_changes(self):
        f = self.dir / "a.txt"
        f.write_text("um")
        k1 = covers.cover_key(str(f))
        self.assertEqual(k1, covers.cover_key(str(f)))
        f.write_text("dois dois")
        os.utime(f, ns=(1, 1))
        self.assertNotEqual(k1, covers.cover_key(str(f)))

    def test_comic_cover_is_first_page_in_natural_order(self):
        cbz = make_cbz(self.dir / "hq.cbz", ["pag10.png", "pag2.png"])
        import zipfile
        with zipfile.ZipFile(cbz) as z:
            expected = z.read("pag2.png")
        self.assertEqual(covers.extract_cover_bytes(cbz), expected)

    def test_epub_cover_via_meta_cover_and_url_encoded_href(self):
        epub = make_epub_with_cover(self.dir / "l.epub")
        self.assertEqual(covers.extract_cover_bytes(epub), tiny_png((9, 9, 9)))

    def test_formats_without_cover_return_none(self):
        f = self.dir / "a.txt"
        f.write_text("x")
        self.assertIsNone(covers.extract_cover_bytes(f))

    def test_prune_keeps_only_known_keys(self):
        for name in ("aaa.jpg", "bbb.jpg", "ccc.none", "bbb.tmp.jpg", "outro.txt"):
            (self.dir / name).write_bytes(b"x")
        removed = covers.prune_cover_cache(self.dir, {"aaa"})
        self.assertEqual(removed, 3)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["aaa.jpg", "outro.txt"])

    def test_prune_missing_dir_is_harmless(self):
        self.assertEqual(covers.prune_cover_cache(self.dir / "nao_existe", set()), 0)


if __name__ == "__main__":
    unittest.main()
