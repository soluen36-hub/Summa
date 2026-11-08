import ast
import json
import re
import tempfile
import unittest
from pathlib import Path

from leitor import i18n

ROOT = Path(__file__).resolve().parent.parent / "leitor"
LANGS = ("pt", "en", "ja", "de", "es", "fr", "it", "ko", "zh")


class Restore(unittest.TestCase):
    def setUp(self):
        self._saved = i18n.current()

    def tearDown(self):
        i18n.set_language(self._saved)


class CatalogTests(Restore):
    def test_all_languages_present_in_order(self):
        self.assertEqual(i18n.codes()[:len(LANGS)], list(LANGS))

    def test_same_keys_as_source(self):
        source = set(i18n.table("pt"))
        for code in LANGS:
            keys = set(i18n.table(code))
            self.assertEqual(source - keys, set(), f"{code}: faltam chaves")
            self.assertEqual(keys - source, set(), f"{code}: chaves a mais")

    def test_placeholders_match(self):
        source = i18n.table("pt")
        for code in LANGS:
            for key, text in i18n.table(code).items():
                self.assertEqual(i18n.placeholders(text), i18n.placeholders(source[key]), f"{code}:{key}")

    def test_no_empty_text_and_names(self):
        for code in LANGS:
            t = i18n.table(code)
            self.assertTrue(t["_name"].strip() and t["_english"].strip(), code)
            for key, text in t.items():
                self.assertTrue(text.strip(), f"{code}:{key} vazio")

    def test_translated_not_copied_from_portuguese(self):
        """Textos longos iguais ao português em outro idioma indicam tradução esquecida."""
        pt = i18n.table("pt")
        same = {}
        for code in LANGS[1:]:
            t = i18n.table(code)
            same[code] = [k for k, v in t.items() if v == pt[k] and len(v) > 30]
        for code, keys in same.items():
            self.assertEqual(keys, [], code)

    def test_no_emoji(self):
        emoji = re.compile("[\U0001F000-\U0001FAFF☀-➿️]")
        for code in LANGS:
            for key, text in i18n.table(code).items():
                self.assertIsNone(emoji.search(text), f"{code}:{key}")

    def test_languages_list(self):
        langs = {c: (n, e) for c, n, e in i18n.languages()}
        self.assertEqual(langs["ja"][0], "日本語")
        self.assertEqual(langs["ko"][0], "한국어")
        self.assertEqual(langs["zh"][0], "简体中文")
        self.assertEqual(langs["de"][1], "German")

    def test_keys_used_in_code_exist(self):
        """Toda chamada tr("chave") / trn("chave", n) no código aponta para uma chave que existe."""
        table = i18n.table("pt")
        missing = []
        for path in sorted(ROOT.glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    name = getattr(node.func, "id", getattr(node.func, "attr", ""))
                    if name in ("tr", "trn") and node.args and isinstance(node.args[0], ast.Constant) \
                            and isinstance(node.args[0].value, str):
                        key = node.args[0].value
                        ok = (key in table) if name == "tr" else any(f"{key}.{f}" in table for f in ("one", "other"))
                        if not ok:
                            missing.append(f"{path.name}:{node.lineno} {key}")
        self.assertEqual(missing, [])

    def test_unused_keys(self):
        """Chaves que nenhum código usa (tradução sobrando). Chaves montadas com f-string entram por prefixo."""
        used, prefixes = set(), set()
        for path in sorted(ROOT.glob("*.py")):
            src = path.read_text(encoding="utf-8")
            for lit in re.findall(r"""["']([a-z]+\.[\w.]*)["']""", src):
                (prefixes if lit.endswith(".") else used).add(lit)
            prefixes |= set(re.findall(r"""f["']([a-z]+\.)\{""", src))
        unused = []
        for key in i18n.table("pt"):
            if key.startswith("_"):
                continue
            base = re.sub(r"\.(one|other)$", "", key)
            if base in used or key in used or any(key.startswith(p) for p in prefixes):
                continue
            unused.append(key)
        self.assertEqual(unused, [])


class LookupTests(Restore):
    def test_tr_and_format(self):
        i18n.set_language("en")
        self.assertEqual(i18n.tr("common.cancel"), "Cancel")
        i18n.set_language("pt")
        self.assertEqual(i18n.tr("common.cancel"), "Cancelar")
        self.assertEqual(i18n.tr("coisa.que.nao.existe"), "coisa.que.nao.existe")

    def test_bad_placeholder_does_not_crash(self):
        i18n.set_language("pt")
        self.assertEqual(i18n.tr("lib.items.other", wrong=1), "{n} itens")   # sem o marcador {n}: devolve o texto cru
        self.assertEqual(i18n.tr("common.cancel", x=1), "Cancelar")

    def test_unknown_language_keeps_portuguese(self):
        self.assertEqual(i18n.set_language("xx"), "pt")
        self.assertEqual(i18n.set_language(None), "pt")
        self.assertEqual(i18n.set_language("ja"), "ja")

    def test_plurals(self):
        i18n.set_language("pt")
        self.assertEqual([i18n.trn("lib.items", n) for n in (0, 1, 2)], ["0 item", "1 item", "2 itens"])
        i18n.set_language("en")
        self.assertEqual([i18n.trn("lib.items", n) for n in (0, 1, 2)], ["0 items", "1 item", "2 items"])
        i18n.set_language("ja")
        self.assertEqual(i18n.trn("lib.items", 1), "1 件")
        self.assertEqual(i18n.trn("lib.items", 5), "5 件")
        i18n.set_language("fr")
        self.assertEqual(i18n.plural_form("fr", 0), "one")
        self.assertEqual(i18n.plural_form("en", 0), "other")

    def test_fallback_chain(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "pt.json").write_text(json.dumps({"_name": "P", "a": "A-pt", "b": "B-pt", "c": "C-pt"}), encoding="utf-8")
            (d / "en.json").write_text(json.dumps({"_name": "E", "a": "A-en", "b": "B-en"}), encoding="utf-8")
            (d / "xx.json").write_text(json.dumps({"_name": "X", "a": "A-xx"}), encoding="utf-8")
            (d / "bad.json").write_text("{nao é json", encoding="utf-8")
            old_dir, old_tables = i18n.LOCALES_DIR, dict(i18n._tables)
            try:
                i18n.LOCALES_DIR = d
                i18n._tables.clear()
                i18n.set_language("xx")
                self.assertEqual((i18n.tr("a"), i18n.tr("b"), i18n.tr("c")), ("A-xx", "B-en", "C-pt"))
                self.assertEqual(i18n.table("bad"), {})
                self.assertIn("xx", i18n.codes())
            finally:
                i18n.LOCALES_DIR = old_dir
                i18n._tables.clear()
                i18n._tables.update(old_tables)

    def test_detect(self):
        self.assertEqual(i18n.detect("pt_BR"), "pt")
        self.assertEqual(i18n.detect("pt-PT"), "pt")
        self.assertEqual(i18n.detect("ja_JP"), "ja")
        self.assertEqual(i18n.detect("zh_CN"), "zh")
        self.assertEqual(i18n.detect("zh-Hans-CN"), "zh")
        self.assertEqual(i18n.detect("ko_KR.UTF-8"), "ko")
        self.assertEqual(i18n.detect("de"), "de")
        self.assertEqual(i18n.detect("ru_RU"), "en")
        self.assertEqual(i18n.detect(""), "en")
        self.assertEqual(i18n.detect(None), "en")

    def test_normalize(self):
        self.assertEqual(i18n.normalize("fr"), "fr")
        self.assertEqual(i18n.normalize("klingon"), "")
        self.assertEqual(i18n.normalize(None), "")


if __name__ == "__main__":
    unittest.main()
