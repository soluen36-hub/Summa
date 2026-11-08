import math
import unittest

from leitor import flipmath as F
from leitor.projection import quad_area


class ProgressTests(unittest.TestCase):
    def test_progress(self):
        self.assertEqual(F.progress(0), 0.0)
        self.assertAlmostEqual(F.progress(F.DURATION_MS / 2), 0.5)
        self.assertEqual(F.progress(F.DURATION_MS), 1.0)
        self.assertEqual(F.progress(99999), 1.0)
        self.assertEqual(F.progress(-50), 0.0)
        for bad in (None, "x", float("nan")):
            self.assertEqual(F.progress(bad), 1.0, bad)       # valor estranho termina a animação, nunca trava
        self.assertEqual(F.progress(10, 0), 1.0)              # duração zero


class AngleTests(unittest.TestCase):
    def test_forward_goes_up_backward_goes_down(self):
        self.assertEqual(F.flip_angle(0.0, +1), 0.0)
        self.assertEqual(F.flip_angle(1.0, +1), 90.0)
        self.assertEqual(F.flip_angle(0.0, -1), 90.0)
        self.assertEqual(F.flip_angle(1.0, -1), 0.0)
        self.assertAlmostEqual(F.flip_angle(0.5, +1), 45.0)
        self.assertAlmostEqual(F.flip_angle(0.5, -1), 45.0)
        values = [F.flip_angle(i / 20, +1) for i in range(21)]
        self.assertEqual(values, sorted(values))              # sempre crescente
        self.assertEqual(F.flip_angle(2.0, +1), 90.0)         # fora do intervalo é limitado

    def test_edge_on(self):
        self.assertFalse(F.is_edge_on(60))
        self.assertTrue(F.is_edge_on(90))


class QuadTests(unittest.TestCase):
    def test_flat_page_is_the_rectangle(self):
        quad = F.page_quad(800, 600, 0)
        for (x, y), (ex, ey) in zip(quad, ((0, 0), (800, 0), (800, 600), (0, 600))):
            self.assertAlmostEqual(x, ex)
            self.assertAlmostEqual(y, ey)

    def test_hinge_stays_and_right_edge_comes_closer(self):
        w, h = 800, 600
        flat, turned = F.page_quad(w, h, 0), F.page_quad(w, h, 50)
        self.assertAlmostEqual(turned[0][0], 0.0)             # a borda esquerda (lombada) não sai do lugar
        self.assertAlmostEqual(turned[3][0], 0.0)
        self.assertAlmostEqual(turned[0][1], flat[0][1])
        self.assertLess(turned[1][0], flat[1][0])              # a borda direita vai para a esquerda...
        self.assertLess(turned[1][1], flat[1][1])              # ...e, mais perto de quem lê, fica maior (sobe no topo)
        self.assertGreater(turned[2][1], flat[2][1])           # (e desce embaixo)

    def test_area_shrinks_to_nothing(self):
        areas = [quad_area(F.page_quad(800, 600, a)) for a in (0, 30, 60, 85, 90)]
        self.assertAlmostEqual(areas[0], 800 * 600)
        self.assertLess(areas[4], 1e-6)                        # de lado: sem largura
        self.assertLess(areas[3], areas[0])

    def test_never_degenerate_before_edge_on(self):
        for angle in range(0, int(F.EDGE_ON) + 1):
            quad = F.page_quad(1000, 700, angle)
            self.assertTrue(all(math.isfinite(c) for pt in quad for c in pt), angle)
            self.assertGreater(quad_area(quad), 1.0, angle)

    def test_angle_is_clamped(self):
        self.assertEqual(F.page_quad(100, 100, 500), F.page_quad(100, 100, 90))
        self.assertEqual(F.page_quad(100, 100, -5), F.page_quad(100, 100, 0))


class ShadeTests(unittest.TestCase):
    def test_shade_grows_with_angle(self):
        self.assertEqual(F.shade_alpha(0), 0)
        self.assertEqual(F.shade_alpha(90), F.MAX_SHADE)
        values = [F.shade_alpha(a) for a in range(0, 91, 10)]
        self.assertEqual(values, sorted(values))
        self.assertTrue(all(0 <= v <= 255 for v in values))

    def test_cast_shadow(self):
        self.assertEqual(F.cast_alpha(0), 0)
        self.assertEqual(F.cast_alpha(90), F.MAX_CAST)
        self.assertTrue(all(0 <= F.cast_alpha(a) <= 255 for a in range(-10, 120)))


class GapTests(unittest.TestCase):
    def test_gap_is_shorter_than_the_animation(self):
        self.assertLess(F.MIN_GAP_MS, F.DURATION_MS)


class ShouldAnimateTests(unittest.TestCase):
    def test_rules(self):
        ok = dict(enabled=True, old_index=3, new_index=4, visible=True, busy=False, has_page=True)
        self.assertTrue(F.should_animate(**ok))
        self.assertTrue(F.should_animate(**{**ok, "new_index": 2}))                 # voltar também
        self.assertFalse(F.should_animate(**{**ok, "enabled": False}))              # desligada
        self.assertFalse(F.should_animate(**{**ok, "new_index": 9}))                # salto de várias páginas
        self.assertFalse(F.should_animate(**{**ok, "new_index": 3}))                # mesma página
        self.assertFalse(F.should_animate(**{**ok, "visible": False}))              # leitura fora da tela
        self.assertFalse(F.should_animate(**{**ok, "busy": True}))                  # virada em curso
        self.assertFalse(F.should_animate(**{**ok, "has_page": False}))             # nada na tela ainda


if __name__ == "__main__":
    unittest.main()
