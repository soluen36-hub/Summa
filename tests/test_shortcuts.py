import unittest

from leitor import shortcuts


class ShortcutsHtmlTest(unittest.TestCase):
    def test_every_row_is_listed_and_escaped(self):
        out = shortcuts.shortcuts_html([("A & B", [("Ctrl+<", "faz <b>algo</b>")])])
        self.assertIn("A &amp; B", out)
        self.assertIn("Ctrl+&lt;", out)
        self.assertIn("faz &lt;b&gt;algo&lt;/b&gt;", out)
        self.assertNotIn("<b>algo</b>", out)

    def test_default_sections_mention_the_main_shortcuts(self):
        out = shortcuts.shortcuts_html()
        for key in ("Ctrl+O", "F11", "Ctrl+G", "Ctrl+0", "Ctrl+2", "Ctrl+1", "Shift+R", "F1", "Cmd"):
            self.assertIn(key, out)

    def test_no_empty_entries_and_no_duplicate_keys_inside_a_section(self):
        for title, rows in shortcuts.SECTIONS:
            self.assertTrue(title)
            keys = [k for k, _ in rows]
            self.assertEqual(len(keys), len(set(keys)), title)
            for k, what in rows:
                self.assertTrue(k.strip() and what.strip(), (title, k))


if __name__ == "__main__":
    unittest.main()
