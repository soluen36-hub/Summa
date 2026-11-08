import unittest

from leitor import busca


class BuscaTests(unittest.TestCase):
    def test_fold(self):
        self.assertEqual(busca.fold("  Ação   DIRETA "), "acao direta")
        self.assertEqual(busca.fold("Café Über"), "cafe uber")
        self.assertEqual(busca.fold(None), "")

    def test_terms(self):
        self.assertEqual(busca.terms("  "), [])
        self.assertEqual(busca.terms("Tao  Jeet"), ["tao", "jeet"])

    def test_matches(self):
        self.assertTrue(busca.matches("", "qualquer"))
        self.assertTrue(busca.matches("alice", "Alice's Adventures in Wonderland"))
        self.assertTrue(busca.matches("ALICE wonder", "Alice's Adventures in Wonderland"))   # todas as palavras
        self.assertFalse(busca.matches("alice jeet", "Alice's Adventures in Wonderland"))
        self.assertTrue(busca.matches("acao", "Ação e Reação"))                              # sem acento
        self.assertTrue(busca.matches("ação", "acao"))
        self.assertTrue(busca.matches("vol 1", "x", "Marvel Vol 1"))                          # vários textos
        self.assertFalse(busca.matches("x", None))

    def test_filter_library(self):
        lib = {
            "/l/Marvel Knights - 01.cbz": {"title": "Marvel Knights - Justiceiro - 01"},
            "/l/arquivo_estranho.pdf": {"title": "Bruce Lee - O Tao do Jeet Kune Do"},
            "/l/sem_titulo.epub": {},
        }
        self.assertEqual(list(busca.filter_library(lib, "tao")), ["/l/arquivo_estranho.pdf"])
        self.assertEqual(list(busca.filter_library(lib, "ESTRANHO")), ["/l/arquivo_estranho.pdf"])   # nome do arquivo
        self.assertEqual(list(busca.filter_library(lib, "sem titulo")), ["/l/sem_titulo.epub"])                # palavras soltas dentro do nome do arquivo
        self.assertEqual(list(busca.filter_library(lib, "sem_titulo")), ["/l/sem_titulo.epub"])
        self.assertEqual(list(busca.filter_library(lib, "")), list(lib))
        self.assertEqual(list(busca.filter_library(lib, "   ")), list(lib))
        self.assertEqual(busca.filter_library(lib, "zzz"), {})
        self.assertIsNot(busca.filter_library(lib, ""), lib)                                          # cópia


if __name__ == "__main__":
    unittest.main()
