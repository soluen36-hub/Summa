import math
import unittest

from leitor import viewmath as vm


class RotatedSizeTest(unittest.TestCase):
    def test_quarter_turns_swap_sides(self):
        self.assertEqual(vm.rotated_size(100, 200, 0), (100, 200))
        self.assertEqual(vm.rotated_size(100, 200, 90), (200, 100))
        self.assertEqual(vm.rotated_size(100, 200, 180), (100, 200))
        self.assertEqual(vm.rotated_size(100, 200, 270), (200, 100))


class FitScaleTest(unittest.TestCase):
    def test_width_fills_view_width(self):
        self.assertAlmostEqual(vm.fit_scale("width", 1000, 1500, 1200, 800), 1.2)

    def test_page_fits_the_tighter_side(self):
        # janela larga e baixa: a altura manda
        self.assertAlmostEqual(vm.fit_scale("page", 1000, 1500, 1200, 800), 800 / 1500)
        # janela estreita e alta: a largura manda
        self.assertAlmostEqual(vm.fit_scale("page", 1000, 1500, 500, 3000), 0.5)

    def test_actual_is_always_one(self):
        self.assertEqual(vm.fit_scale("actual", 1000, 1500, 10, 10), 1.0)

    def test_custom_is_clamped(self):
        self.assertEqual(vm.fit_scale("custom", 1000, 1500, 1200, 800, custom=50), vm.ZOOM_MAX)
        self.assertEqual(vm.fit_scale("custom", 1000, 1500, 1200, 800, custom=0.001), vm.ZOOM_MIN)
        self.assertEqual(vm.fit_scale("custom", 1000, 1500, 1200, 800, custom=1.5), 1.5)

    def test_custom_with_garbage_is_one(self):
        for bad in (float("nan"), float("inf"), 0.0, -2.0):
            self.assertEqual(vm.fit_scale("custom", 100, 100, 100, 100, custom=bad), 1.0)

    def test_small_images_can_be_enlarged_but_not_absurdly(self):
        self.assertAlmostEqual(vm.fit_scale("width", 100, 100, 1200, 800), 12.0)
        self.assertEqual(vm.fit_scale("width", 10, 10, 1200, 800), vm.MAX_FIT_SCALE)

    def test_degenerate_sizes_do_not_crash(self):
        self.assertEqual(vm.fit_scale("page", 0, 100, 800, 600), 1.0)
        self.assertEqual(vm.fit_scale("width", 100, 100, 0, 600), 1.0)


class CapScaleTest(unittest.TestCase):
    def test_small_pages_are_untouched(self):
        self.assertEqual(vm.cap_scale(2.0, 1000, 1500, 1.0), 2.0)

    def test_huge_zoom_is_reduced_to_the_pixel_budget(self):
        scale = vm.cap_scale(8.0, 2000, 3000, 1.0)
        self.assertLess(scale, 8.0)
        self.assertLessEqual(2000 * scale * 3000 * scale, vm.MAX_RENDER_PIXELS * 1.0001)

    def test_high_dpi_counts_physical_pixels(self):
        scale = vm.cap_scale(3.0, 2000, 3000, 2.0)
        self.assertLessEqual((2000 * scale * 2) * (3000 * scale * 2), vm.MAX_RENDER_PIXELS * 1.0001)


class NextZoomTest(unittest.TestCase):
    def test_steps_between_levels(self):
        self.assertEqual(vm.next_zoom(1.0, +1), 1.25)
        self.assertEqual(vm.next_zoom(1.0, -1), 0.85)

    def test_from_a_fit_scale_goes_to_the_next_level(self):
        self.assertEqual(vm.next_zoom(0.5333, +1), 0.64)
        self.assertEqual(vm.next_zoom(0.5333, -1), 0.50)

    def test_limits(self):
        self.assertEqual(vm.next_zoom(vm.ZOOM_MAX, +1), vm.ZOOM_MAX)
        self.assertEqual(vm.next_zoom(vm.ZOOM_MIN, -1), vm.ZOOM_MIN)
        self.assertEqual(vm.next_zoom(50.0, +1), vm.ZOOM_MAX)
        self.assertEqual(vm.next_zoom(0.001, -1), vm.ZOOM_MIN)

    def test_levels_are_sorted_and_inside_limits(self):
        self.assertEqual(list(vm.ZOOM_LEVELS), sorted(vm.ZOOM_LEVELS))
        self.assertEqual(vm.ZOOM_LEVELS[0], vm.ZOOM_MIN)
        self.assertEqual(vm.ZOOM_LEVELS[-1], vm.ZOOM_MAX)

    def test_repeated_zoom_in_always_progresses_until_the_end(self):
        scale, seen = 0.1, []
        for _ in range(40):
            new = vm.next_zoom(scale, +1)
            if new == scale:
                break
            seen.append(new)
            scale = new
        self.assertEqual(scale, vm.ZOOM_MAX)
        self.assertEqual(seen, sorted(set(seen)))


class ZoomLabelTest(unittest.TestCase):
    def test_labels(self):
        self.assertEqual(vm.zoom_label("page", 0.5), "Zoom: Ajustar na Página")
        self.assertEqual(vm.zoom_label("width", 1.2), "Zoom: Ajustar à Largura")
        self.assertEqual(vm.zoom_label("custom", 1.25), "Zoom: 125%")
        self.assertEqual(vm.zoom_label("actual", 1.0), "Zoom: 100%")


class SpaceActionTest(unittest.TestCase):
    def test_scrolls_most_of_a_screen_then_turns_the_page(self):
        self.assertEqual(vm.space_action(0, 2000, 800, True), ("scroll", 720))
        self.assertEqual(vm.space_action(1500, 2000, 800, True), ("scroll", 2000))
        self.assertEqual(vm.space_action(2000, 2000, 800, True), ("page", 1))

    def test_backwards(self):
        self.assertEqual(vm.space_action(2000, 2000, 800, False), ("scroll", 1280))
        self.assertEqual(vm.space_action(300, 2000, 800, False), ("scroll", 0))
        self.assertEqual(vm.space_action(0, 2000, 800, False), ("page", -1))

    def test_page_that_fits_the_window_turns_immediately(self):
        self.assertEqual(vm.space_action(0, 0, 800, True), ("page", 1))
        self.assertEqual(vm.space_action(0, 0, 800, False), ("page", -1))

    def test_tiny_viewport_still_moves(self):
        action, value = vm.space_action(0, 100, 0, True)
        self.assertEqual(action, "scroll")
        self.assertGreaterEqual(value, 1)

    def test_reading_a_tall_page_reaches_the_end_in_a_finite_number_of_presses(self):
        value, presses = 0, 0
        while presses < 100:
            action, amount = vm.space_action(value, 5000, 800, True)
            if action == "page":
                break
            value, presses = amount, presses + 1
        self.assertEqual(action, "page")
        self.assertLess(presses, 100)


class ScrollFractionTest(unittest.TestCase):
    def test_fraction(self):
        self.assertEqual(vm.scroll_fraction(0, 0), 0.0)
        self.assertEqual(vm.scroll_fraction(50, 100), 0.5)
        self.assertEqual(vm.scroll_fraction(500, 100), 1.0)
        self.assertEqual(vm.scroll_fraction(-5, 100), 0.0)
        self.assertTrue(math.isfinite(vm.scroll_fraction(1, 0)))


if __name__ == "__main__":
    unittest.main()
