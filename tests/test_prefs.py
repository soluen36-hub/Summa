import unittest

from leitor.prefs import DEFAULT_PREFS, FONT_FAMILIES, font_stack, normalize_pref


class NormalizePrefTest(unittest.TestCase):
    def test_ints_are_clamped(self):
        self.assertEqual(normalize_pref("font_size", 500), 32)
        self.assertEqual(normalize_pref("font_size", -3), 9)
        self.assertEqual(normalize_pref("line_spacing", 10), 120)
        self.assertEqual(normalize_pref("text_width", 99999), 1100)

    def test_ints_accept_numeric_strings(self):
        self.assertEqual(normalize_pref("font_size", "15"), 15)

    def test_invalid_values_become_default(self):
        self.assertEqual(normalize_pref("font_size", "abc"), DEFAULT_PREFS["font_size"])
        self.assertEqual(normalize_pref("text_width", None), DEFAULT_PREFS["text_width"])
        self.assertEqual(normalize_pref("font_family", "Fonte Inexistente"), DEFAULT_PREFS["font_family"])
        self.assertEqual(normalize_pref("font_family", ""), DEFAULT_PREFS["font_family"])

    def test_pdf_mode_only_accepts_known_values(self):
        self.assertEqual(normalize_pref("pdf_mode", "pages"), "pages")
        self.assertEqual(normalize_pref("pdf_mode", "auto"), "auto")
        self.assertEqual(normalize_pref("pdf_mode", "qualquer"), "auto")
        self.assertEqual(normalize_pref("pdf_mode", None), "auto")

    def test_page_fit_only_accepts_known_modes(self):
        for mode in ("width", "page", "actual", "custom"):
            self.assertEqual(normalize_pref("page_fit", mode), mode)
        self.assertEqual(normalize_pref("page_fit", "esticar"), "width")
        self.assertEqual(normalize_pref("page_fit", None), "width")

    def test_page_zoom_is_clamped_and_sanitized(self):
        self.assertEqual(normalize_pref("page_zoom", 1.25), 1.25)
        self.assertEqual(normalize_pref("page_zoom", "2.0"), 2.0)
        self.assertEqual(normalize_pref("page_zoom", 99), 8.0)
        self.assertEqual(normalize_pref("page_zoom", 0.0001), 0.1)
        for bad in (float("nan"), float("inf"), "abc", None):
            self.assertEqual(normalize_pref("page_zoom", bad), 1.0, bad)

    def test_font_family_in_list_is_kept(self):
        self.assertEqual(normalize_pref("font_family", "Verdana"), "Verdana")

    def test_bools_from_qsettings_strings(self):
        self.assertTrue(normalize_pref("justify", "true"))
        self.assertFalse(normalize_pref("justify", "false"))
        self.assertTrue(normalize_pref("justify", 1))
        self.assertFalse(normalize_pref("justify", 0))

    def test_theme(self):
        self.assertEqual(normalize_pref("theme", "sepia"), "sepia")
        for bad in (None, "", "rosa", 1, True):
            self.assertEqual(normalize_pref("theme", bad), "light", bad)

    def test_unknown_key_raises(self):
        with self.assertRaises(KeyError):
            normalize_pref("nao_existe", 1)

    def test_defaults_are_already_valid(self):
        for key, value in DEFAULT_PREFS.items():
            self.assertEqual(normalize_pref(key, value), value, key)

    def test_default_font_is_offered_in_the_list(self):
        self.assertIn(DEFAULT_PREFS["font_family"], FONT_FAMILIES)


class FontStackTest(unittest.TestCase):
    def test_chosen_font_first_and_no_duplicates(self):
        stack = font_stack("Verdana")
        self.assertEqual(stack[0], "Verdana")
        self.assertEqual(len(stack), len(set(stack)))
        self.assertEqual(font_stack("Georgia")[0], "Georgia")
        self.assertEqual(font_stack("Georgia").count("Georgia"), 1)
        self.assertEqual(stack[-1], "serif")


if __name__ == "__main__":
    unittest.main()
