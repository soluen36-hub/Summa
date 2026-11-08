import unittest

from leitor import colors as C


class ColorTests(unittest.TestCase):
    def test_parse_and_format_roundtrip(self):
        self.assertEqual(C.parse_color("#ff8000"), (255, 128, 0, 255))
        self.assertEqual(C.parse_color("#80ff8000"), (255, 128, 0, 128))   # alfa vem primeiro (formato do Qt)
        self.assertEqual(C.format_color(255, 128, 0), "#ff8000")
        self.assertEqual(C.format_color(255, 128, 0, 128), "#80ff8000")
        for text in ("#00000000", "#ffffff", "#12345678", "#abcdef"):
            self.assertEqual(C.format_color(*C.parse_color(text)), text)

    def test_parse_rejects_garbage(self):
        for bad in (None, 5, "", "red", "#fff", "#12345", "#gggggg", "ff8000", "#ff800000ff", ["#fff"]):
            self.assertIsNone(C.parse_color(bad), repr(bad))

    def test_format_clamps(self):
        self.assertEqual(C.format_color(300, -5, 0.4), "#ff0000")

    def test_normalize(self):
        self.assertEqual(C.normalize_color("#FF8000", "#000000"), "#ff8000")
        self.assertEqual(C.normalize_color("#FFFF8000", "#000000"), "#ff8000")   # alfa 255 vira opaca
        self.assertEqual(C.normalize_color("lixo", "#123456"), "#123456")

    def test_opacity_and_solid(self):
        self.assertEqual(C.with_opacity("#ff0000", 100), "#ff0000")
        self.assertEqual(C.with_opacity("#ff0000", 50), "#80ff0000")
        self.assertEqual(C.with_opacity("#80ff0000", 50), "#40ff0000")
        self.assertEqual(C.with_opacity("#ff0000", 0), "#00ff0000")
        self.assertEqual(C.with_opacity("#ff0000", 500), "#ff0000")      # limitado a 100
        self.assertEqual(C.solid("#ff0000", "#000000"), "#ff0000")
        self.assertEqual(C.solid("#80ff0000", "#000000"), "#800000")
        self.assertEqual(C.solid("#00ff0000", "#102030"), "#102030")     # totalmente transparente = o fundo
        self.assertEqual(C.alpha_percent("#80ff0000"), 50)
        self.assertEqual(C.alpha_percent("#ff0000"), 100)

    def test_qss_color(self):
        self.assertEqual(C.qss_color("#ff0000"), "#ff0000")
        self.assertEqual(C.qss_color("#80ff0000"), "rgba(255, 0, 0, 128)")
        self.assertEqual(C.qss_color("nao-e-cor"), "nao-e-cor")

    def test_contrast(self):
        self.assertAlmostEqual(C.contrast("#000000", "#ffffff"), 21.0, places=1)
        self.assertAlmostEqual(C.contrast("#777777", "#777777"), 1.0, places=2)
        self.assertEqual(C.contrast("#80000000", "#ffffff"), C.contrast("#000000", "#ffffff"))   # ignora alfa


if __name__ == "__main__":
    unittest.main()
