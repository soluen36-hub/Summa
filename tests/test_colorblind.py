import unittest

from leitor import colorblind as cb

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None


class MatrixTests(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(cb.KINDS, ("none", "protanopia", "deuteranopia", "tritanopia"))
        from leitor import i18n
        for kind in cb.KINDS:
            self.assertIn(f"colorblind.{kind}", i18n.table("pt"))

    def test_none_is_identity(self):
        self.assertEqual(cb.correction_matrix("none"), cb.IDENTITY)
        self.assertEqual(cb.correction_matrix("qualquer"), cb.IDENTITY)
        self.assertFalse(cb.is_active("none", 1.0))
        self.assertFalse(cb.is_active("protanopia", 0))
        self.assertTrue(cb.is_active("protanopia", 0.5))

    def test_rows_sum_to_one_so_grays_stay_gray(self):
        for kind in cb.SIMULATE:
            for matrix in (cb.SIMULATE[kind], cb.correction_matrix(kind), cb.correction_matrix(kind, 0.4),
                           cb.simulation_matrix(kind, 0.7)):
                for row in matrix:
                    self.assertAlmostEqual(sum(row), 1.0, places=3, msg=kind)
            for gray in (0, 64, 128, 200, 255):
                self.assertEqual(cb.transform_rgb((gray, gray, gray), kind), (gray, gray, gray), kind)

    def test_strength_blends_between_identity_and_full(self):
        for kind in cb.SIMULATE:
            self.assertEqual(cb.correction_matrix(kind, 0), cb.IDENTITY)
            full, half = cb.correction_matrix(kind, 1.0), cb.correction_matrix(kind, 0.5)
            for i in range(3):
                for j in range(3):
                    mid = (cb.IDENTITY[i][j] + full[i][j]) / 2
                    self.assertAlmostEqual(half[i][j], mid, places=9)

    def test_strength_normalization(self):
        self.assertEqual(cb.normalize_strength(100), 1.0)
        self.assertEqual(cb.normalize_strength(50), 0.5)
        self.assertEqual(cb.normalize_strength(0.25), 0.25)
        self.assertEqual(cb.normalize_strength(-3), 0.0)
        for bad in (None, "x", float("nan"), float("inf")):
            self.assertEqual(cb.normalize_strength(bad), 1.0, bad)

    def test_the_filter_moves_the_confusing_color(self):
        # vermelho puro: quem tem protanopia o vê escuro e confundido com verde/marrom; a correção
        # acrescenta verde e azul para o vermelho se diferenciar de um vermelho "apagado"
        red = cb.transform_rgb((255, 0, 0), "protanopia")
        self.assertEqual(red[0], 255)
        self.assertGreater(red[1], 50)
        self.assertGreater(red[2], 50)
        # verde puro na deuteranopia ganha azul/vermelho de apoio; azul puro na tritanopia ganha verde
        self.assertEqual(cb.transform_rgb((0, 255, 0), "deuteranopia")[1], 185)
        blue = cb.transform_rgb((0, 0, 255), "tritanopia")
        self.assertEqual(blue[2], 255)
        self.assertGreater(blue[0], 100)

    def test_simulation_collapses_red_and_green_for_protanopia(self):
        red = cb.transform_rgb((255, 0, 0), "protanopia", matrix=cb.simulation_matrix("protanopia"))
        green = cb.transform_rgb((0, 255, 0), "protanopia", matrix=cb.simulation_matrix("protanopia"))
        self.assertEqual(red[1], 29)
        # sem filtro, vermelho tem G/R = 0 e verde tem R = 0; simulados, os dois viram o mesmo tom
        # amarronzado (G/R quase igual), diferindo só no brilho: é isso que o daltônico confunde
        self.assertAlmostEqual(red[1] / red[0], green[1] / green[0], delta=0.1)

    def test_transform_color_keeps_alpha_and_ignores_garbage(self):
        out = cb.transform_color("#80ff0000", "protanopia")
        self.assertTrue(out.startswith("#80"))
        self.assertEqual(cb.transform_color("#ff0000", "none"), "#ff0000")
        self.assertEqual(cb.transform_color("lixo", "protanopia"), "lixo")
        self.assertEqual(cb.transform_color("#ff0000", "protanopia", 0), "#ff0000")

    def test_matrix12_layout(self):
        m = cb.matrix12("protanopia")
        self.assertEqual(len(m), 12)
        self.assertEqual((m[3], m[7], m[11]), (0.0, 0.0, 0.0))   # coluna de deslocamento zerada
        self.assertEqual(m[0:3], cb.correction_matrix("protanopia")[0])


@unittest.skipIf(Image is None, "Pillow não instalado")
class PillowTests(unittest.TestCase):
    def test_image_matches_per_pixel_math(self):
        img = Image.new("RGB", (4, 1))
        pixels = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (120, 130, 140)]
        img.putdata(pixels)
        for kind in cb.SIMULATE:
            out = list(cb.apply_pil(img, kind, 1.0).getdata())
            for got, rgb in zip(out, pixels):
                want = cb.transform_rgb(rgb, kind)
                for g, w in zip(got, want):
                    self.assertLessEqual(abs(g - w), 1, (kind, rgb, got, want))

    def test_no_filter_returns_same_image(self):
        img = Image.new("RGB", (2, 2), (10, 20, 30))
        self.assertIs(cb.apply_pil(img, "none"), img)
        self.assertIs(cb.apply_pil(img, "tritanopia", 0), img)

    def test_handles_other_modes_and_big_images(self):
        rgba = Image.new("RGBA", (50, 50), (200, 10, 10, 255))
        out = cb.apply_pil(rgba, "deuteranopia", 0.5)
        self.assertEqual(out.mode, "RGB")
        big = Image.new("RGB", (1600, 2400), (200, 10, 10))
        self.assertEqual(cb.apply_pil(big, "protanopia").size, (1600, 2400))


if __name__ == "__main__":
    unittest.main()
