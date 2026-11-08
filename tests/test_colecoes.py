import json
import unittest

from leitor import colecoes as C

LIB = {
    "/l/Vol 10.cbr": {"title": "Vol 10", "progress": 0.0},
    "/l/Vol 2.cbr": {"title": "Vol 2", "progress": 1.0},
    "/l/Vol 1.cbr": {"title": "Vol 1", "progress": 0.5},
    "/l/Solto.pdf": {"title": "Solto", "progress": 0.2},
}


class CollectionTests(unittest.TestCase):
    def test_clean_name(self):
        self.assertEqual(C.clean_name("  O   Justiceiro \n"), "O Justiceiro")
        self.assertEqual(C.clean_name(None), "")
        self.assertEqual(C.clean_name("   "), "")
        self.assertEqual(len(C.clean_name("x" * 500)), C.MAX_NAME)

    def test_normalize_garbage(self):
        for bad in (None, 3, "não é json", "{}", "[1, 2]", [None, "x", {"name": ""}], b"\xff"):
            self.assertEqual(C.normalize(bad), [], repr(bad))

    def test_normalize_repairs(self):
        raw = [
            {"id": "a", "name": " Saga ", "books": ["/x", "/x", 5, "", "/y"]},
            {"id": "a", "name": "Outra", "books": ["/y", "/z"]},   # id repetido; /y já está na primeira
            {"name": "Sem id", "books": "não é lista"},
        ]
        cols = C.normalize(json.dumps(raw))
        self.assertEqual([c["name"] for c in cols], ["Saga", "Outra", "Sem id"])
        self.assertEqual(cols[0]["books"], ["/x", "/y"])
        self.assertEqual(cols[1]["books"], ["/z"])
        self.assertEqual(len({c["id"] for c in cols}), 3)
        self.assertEqual(cols[2]["books"], [])
        self.assertEqual(C.normalize(C.dumps(cols)), cols)  # ida e volta

    def test_create_moves_books_and_never_mutates(self):
        base, a = C.create([], "A", ["/1", "/2"])
        snapshot = json.dumps(base)
        new, b = C.create(base, "B", ["/2", "/3", "/3"])
        self.assertEqual(json.dumps(base), snapshot)
        self.assertEqual(C.find(new, a)["books"], ["/1"])
        self.assertEqual(C.find(new, b)["books"], ["/2", "/3"])
        self.assertEqual(C.collection_of(new, "/2")["id"], b)
        self.assertIsNone(C.collection_of(new, "/9"))

    def test_create_requires_name_and_makes_names_unique(self):
        with self.assertRaises(ValueError):
            C.create([], "   ")
        cols, _ = C.create([], "Saga")
        cols, _ = C.create(cols, "saga")
        cols, _ = C.create(cols, "SAGA")
        self.assertEqual([c["name"] for c in cols], ["Saga", "saga (2)", "SAGA (3)"])

    def test_update_rename_and_books(self):
        cols, a = C.create([], "A", ["/1"])
        cols, b = C.create(cols, "B", ["/2"])
        cols = C.update(cols, a, name="B")  # nome já existe → ganha número, não some
        self.assertEqual(C.find(cols, a)["name"], "B (2)")
        cols = C.update(cols, a, name="A", paths=["/2", "/1"])
        self.assertEqual(C.find(cols, a)["books"], ["/2", "/1"])
        self.assertEqual(C.find(cols, b)["books"], [])
        with self.assertRaises(ValueError):
            C.update(cols, a, name=" ")
        self.assertEqual(C.update(cols, "nada", name="X"), cols)

    def test_add_remove_delete(self):
        cols, a = C.create([], "A", ["/1"])
        cols, b = C.create(cols, "B")
        cols = C.add_book(cols, b, "/1")  # muda de coleção
        self.assertEqual(C.find(cols, a)["books"], [])
        self.assertEqual(C.find(cols, b)["books"], ["/1"])
        cols = C.remove_book(cols, "/1")
        self.assertIsNone(C.collection_of(cols, "/1"))
        cols = C.delete(cols, a)
        self.assertIsNone(C.find(cols, a))
        self.assertEqual(len(cols), 1)

    def test_members_natural_order_and_missing_books(self):
        col = {"id": "x", "name": "S", "books": ["/l/Vol 10.cbr", "/l/Vol 2.cbr", "/l/Vol 1.cbr", "/l/sumiu.cbr"]}
        self.assertEqual(C.members(col, LIB), ["/l/Vol 1.cbr", "/l/Vol 2.cbr", "/l/Vol 10.cbr"])

    def test_loose(self):
        cols, _ = C.create([], "S", ["/l/Vol 1.cbr"])
        self.assertEqual(C.loose(list(LIB), cols), ["/l/Vol 10.cbr", "/l/Vol 2.cbr", "/l/Solto.pdf"])

    def test_progress_and_texts(self):
        col = {"id": "x", "name": "S", "books": ["/l/Vol 1.cbr", "/l/Vol 2.cbr", "/l/fantasma"]}
        self.assertAlmostEqual(C.progress(col, LIB), 0.75)  # só conta quem existe
        self.assertEqual(C.read_text(C.progress(col, LIB)), "Lido 75%")
        self.assertEqual(C.read_text(1.0), "Lido 100%")
        self.assertEqual(C.read_text(7), "Lido 100%")
        self.assertEqual(C.read_text(-1), "Lido 0%")
        self.assertEqual(C.progress({"id": "x", "name": "S", "books": []}, LIB), 0.0)
        self.assertEqual([C.volumes_text(n) for n in (0, 1, 3)], ["vazia", "1 volume", "3 volumes"])


if __name__ == "__main__":
    unittest.main()
