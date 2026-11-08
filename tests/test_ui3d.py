import math
import unittest

from leitor import colors, gallery as g, palettes, projection as pj, shelf as sh


class ProjectionTests(unittest.TestCase):
    def test_flat_quad_is_the_rectangle(self):
        q = pj.project_quad(10, 20, 100, 150, 0, 800)
        self.assertEqual([tuple(round(c, 6) for c in p) for p in q], [(-40, -55), (60, -55), (60, 95), (-40, 95)])

    def test_yaw_pushes_one_edge_away(self):
        tl, tr, br, bl = pj.project_quad(0, 0, 100, 150, 40, 800)
        left_h, right_h = bl[1] - tl[1], br[1] - tr[1]
        self.assertGreater(left_h, 150)                    # yaw > 0: borda esquerda mais perto, maior
        self.assertLess(right_h, 150)                      # a direita mais longe, menor
        self.assertLess(tr[0] - tl[0], 100)                # e a largura encurta
        m = pj.project_quad(0, 0, 100, 150, -40, 800)
        self.assertAlmostEqual(m[2][1] - m[1][1], left_h)  # espelhado: a borda direita é a que fica maior
        self.assertAlmostEqual(m[0][0], -tr[0])

    def test_push_shrinks_and_never_flips(self):
        far = pj.project_quad(0, 0, 100, 150, 0, 800, push=400)
        self.assertAlmostEqual(far[1][0] - far[0][0], 100 * 800 / 1200)
        pj.project_quad(0, 0, 100, 150, 80, 100, push=-5000)       # câmera dentro da capa: não explode
        self.assertTrue(all(math.isfinite(c) for p in pj.project_quad(0, 0, 100, 150, 89, 50) for c in p))

    def test_box_faces_visibility(self):
        f0 = pj.box_faces(0, 0, 30, 100, 150, 0, 800)
        self.assertIsNone(f0["cover"])
        self.assertIsNotNone(f0["spine"])
        f90 = pj.box_faces(0, 0, 30, 100, 150, 90, 800)
        self.assertIsNone(f90["spine"])
        self.assertIsNotNone(f90["cover"])
        f45 = pj.box_faces(0, 0, 30, 100, 150, 45, 800)
        spine, cover = f45["spine"], f45["cover"]
        self.assertEqual(spine[1], cover[0])               # compartilham a aresta (sem fresta entre as faces)
        self.assertEqual(spine[2], cover[3])
        self.assertLess(spine[0][0], cover[1][0])          # lombada à esquerda da capa
        self.assertGreater(pj.quad_area(cover), pj.quad_area(spine))

    def test_box_base_stays_on_the_floor(self):
        for yaw in (0, 20, 50, 80):
            for quad in pj.box_faces(100, 300, 30, 100, 150, yaw, 800).values():
                if quad:
                    self.assertAlmostEqual(quad[2][1], 300)
                    self.assertAlmostEqual(quad[3][1], 300)

    def test_point_in_quad(self):
        q = pj.project_quad(0, 0, 100, 150, 40, 800)
        self.assertTrue(pj.point_in_quad(0, 0, q))
        self.assertFalse(pj.point_in_quad(200, 0, q))
        self.assertFalse(pj.point_in_quad(0, 120, q))
        self.assertTrue(pj.point_in_quad(0, 0, list(reversed(q))))      # sentido contrário também vale

    def test_perspective_coeffs_map_corners(self):
        dst = [(10, 5), (110, 20), (120, 160), (0, 150)]
        src = [(0, 0), (200, 0), (200, 300), (0, 300)]
        a, b, c, d, e, f, gg, h = pj.perspective_coeffs(dst, src)
        for (x, y), (u, v) in zip(dst, src):
            den = gg * x + h * y + 1
            self.assertAlmostEqual((a * x + b * y + c) / den, u, places=6)
            self.assertAlmostEqual((d * x + e * y + f) / den, v, places=6)
        with self.assertRaises(ValueError):
            pj.perspective_coeffs([(0, 0)] * 4, src)

    def test_qt_matrix_maps_a_cover_onto_its_quad(self):
        src = [(0, 0), (190, 0), (190, 285), (0, 285)]
        for yaw in (0, 35, -58):
            dst = pj.project_quad(400, 300, 190, 285, yaw, 900, 60)
            m = pj.qt_matrix(src, dst)
            for (x, y), (ex, ey) in zip(src, dst):
                px, py = pj.apply_qt_matrix(m, x, y)
                self.assertAlmostEqual(px, ex, places=5)
                self.assertAlmostEqual(py, ey, places=5)
            cx, cy = pj.apply_qt_matrix(m, 95, 142.5)                       # o centro da capa cai dentro do quadrilátero
            self.assertTrue(pj.point_in_quad(cx, cy, dst))

    def test_qt_matrix_mirror_for_reflection(self):
        src = [(0, 0), (100, 0), (100, 150), (0, 150)]
        quad = pj.project_quad(0, 0, 100, 150, 30, 800)
        mirrored = [(x, 2 * 200 - y) for x, y in quad]                      # espelho em torno do chão (y = 200)
        m = pj.qt_matrix(src, mirrored)
        _x, y_top = pj.apply_qt_matrix(m, 50, 0)
        _x, y_bottom = pj.apply_qt_matrix(m, 50, 150)
        self.assertGreater(y_top, y_bottom)                                 # o topo da capa fica embaixo no reflexo

    def test_smoothstep_and_clamp(self):
        self.assertEqual((pj.smoothstep(-1), pj.smoothstep(0.5), pj.smoothstep(2)), (0.0, 0.5, 1.0))
        self.assertEqual(pj.clamp(5, 0, 3), 3)


class PoseTests(unittest.TestCase):
    def test_focus_is_flat_and_front(self):
        p = g.item_pose(0)
        self.assertEqual((p.x, p.yaw, p.push, p.alpha, p.shade), (0.0, 0.0, 0.0, 1.0, 1.0))

    def test_symmetry_and_monotony(self):
        for d in (0.3, 1, 2.5):
            a, b = g.item_pose(d), g.item_pose(-d)
            self.assertAlmostEqual(a.x, -b.x)
            self.assertAlmostEqual(a.yaw, -b.yaw)
            self.assertEqual((a.push, a.alpha, a.shade), (b.push, b.alpha, b.shade))
        xs = [g.item_pose(d / 4).x for d in range(0, 24)]
        self.assertEqual(xs, sorted(xs))
        self.assertLess(g.item_pose(1).shade, g.item_pose(0.5).shade)
        self.assertLess(g.item_pose(2).shade, g.item_pose(1).shade)

    def test_neighbors_face_the_center(self):
        self.assertLess(g.item_pose(1).yaw, 0)             # direita: borda direita mais perto (yaw negativo)
        self.assertGreater(g.item_pose(-1).yaw, 0)
        self.assertEqual(abs(g.item_pose(1).yaw), g.GalleryParams().max_yaw)

    def test_fade_far_away(self):
        p = g.GalleryParams()
        self.assertEqual(g.item_pose(p.fade_start).alpha, 1.0)
        self.assertEqual(g.item_pose(p.fade_start + p.fade_len + 1).alpha, 0.0)
        self.assertTrue(0 < g.item_pose(p.fade_start + p.fade_len / 2).alpha < 1)

    def test_no_overlap_gap_is_continuous(self):
        """A capa não "salta" de lugar quando d passa por 1 (início do trecho linear)."""
        a, b = g.item_pose(0.999).x, g.item_pose(1.001).x
        self.assertAlmostEqual(a, b, delta=1.0)

    def test_scaled_keeps_proportions(self):
        p = g.GalleryParams().scaled(g.GalleryParams().cover_h / 2)
        self.assertAlmostEqual(p.cover_w, g.GalleryParams().cover_w / 2)
        self.assertAlmostEqual(p.focal, g.GalleryParams().focal / 2)
        self.assertEqual(p.max_yaw, g.GalleryParams().max_yaw)

    def test_visible_indices_far_to_near(self):
        self.assertEqual(g.visible_indices(0, 0), [])
        v = g.visible_indices(10, 30, 2)
        self.assertEqual(set(v), {8, 9, 10, 11, 12})
        self.assertEqual(v[-1], 10)                         # o foco é desenhado por último
        self.assertEqual(g.visible_indices(0.5, 3, 5)[-1] in (0, 1), True)
        self.assertEqual(sorted(g.visible_indices(0, 100, 3)), [0, 1, 2, 3])
        self.assertEqual(g.nearest_index(1.6, 5), 2)
        self.assertEqual((g.nearest_index(-3, 5), g.nearest_index(9, 5), g.nearest_index(1, 0)), (0, 4, 0))


class PhysicsTests(unittest.TestCase):
    def run_until_rest(self, s, limit=5.0, dt=1 / 60):
        t, peak = 0.0, s.position
        while s.step(dt) and t < limit:
            t += dt
            peak = max(peak, s.position)
        return t, peak

    def test_reaches_target_without_overshoot(self):
        s = g.Scroller()
        s.go_to(5, 10)
        t, peak = self.run_until_rest(s)
        self.assertEqual(s.position, 5.0)
        self.assertLess(t, 2.0)
        self.assertLessEqual(peak, 5.0 + 1e-6)            # amortecimento crítico: não passa do alvo
        self.assertFalse(s.moving)

    def test_with_initial_velocity_still_settles(self):
        s = g.Scroller()
        s.velocity = 12.0
        s.go_to(3, 10)
        t, _ = self.run_until_rest(s)
        self.assertEqual(s.position, 3.0)
        self.assertLess(t, 3.0)

    def test_large_dt_is_safe(self):
        s = g.Scroller()
        s.go_to(8, 10)
        s.step(5.0)                                        # janela travou por 5 s
        self.assertTrue(0 <= s.position <= 8.0001)
        self.assertTrue(math.isfinite(s.position))

    def test_reduce_motion_jumps(self):
        s = g.Scroller(reduce_motion=True)
        s.go_to(7, 10)
        self.assertEqual((s.position, s.moving), (7.0, False))

    def test_target_is_clamped_and_integer(self):
        s = g.Scroller()
        s.go_to(99, 10)
        self.assertEqual(s.target, 9.0)
        s.go_to(-4, 10)
        self.assertEqual(s.target, 0.0)
        s.go_to(2.6, 10)
        self.assertEqual(s.target, 3.0)
        s.go_to(5, 0)
        self.assertEqual(s.target, 0.0)

    def test_dragging_freezes_the_spring(self):
        s = g.Scroller()
        s.go_to(5, 10)
        s.dragging = True
        self.assertTrue(s.step(0.1))
        self.assertEqual(s.position, 0.0)
        self.assertTrue(s.moving)

    def test_idle_is_not_moving(self):
        self.assertFalse(g.Scroller().moving)

    def test_drag_direction_and_rubber_band(self):
        self.assertAlmostEqual(g.drag_position(3, -140, 70, 10), 5.0)      # arrastar para a esquerda avança
        self.assertAlmostEqual(g.drag_position(3, 70, 70, 10), 2.0)
        self.assertLess(g.drag_position(0, 140, 70, 10), 0)                # esticou antes do começo...
        self.assertGreater(g.drag_position(0, 140, 70, 10), -2.0 * 0.4)    # ...com resistência
        self.assertAlmostEqual(g.drag_position(9, -70, 70, 10), 9 + g.RUBBER)
        self.assertEqual(g.drag_position(0, 50, 0, 3), g.drag_position(0, 50, 1.0, 3))     # largura zero não divide por zero
        self.assertTrue(math.isfinite(g.drag_position(5, 10, 70, 0)))                      # lista vazia

    def test_fling(self):
        self.assertEqual(g.fling_target(3.2, 0, 10), 3)
        self.assertEqual(g.fling_target(3.0, 8.0, 10), 5)                  # 8 capas/s por 0,25 s = +2
        self.assertEqual(g.fling_target(3.0, -8.0, 10), 1)
        self.assertEqual(g.fling_target(8.0, 50.0, 10), 9)                 # limitado ao fim
        self.assertEqual(g.fling_target(0, -50.0, 10), 0)
        self.assertLessEqual(g.fling_target(0, 1000.0, 100), g.MAX_THROW)

    def test_velocity_tracker(self):
        v = g.VelocityTracker()
        self.assertEqual(v.velocity(), 0.0)
        for i in range(10):
            v.add(i * 0.016, i * 0.05)                                      # 0,05 capa a cada 16 ms ≈ 3,1 capas/s
        self.assertAlmostEqual(v.velocity(), 0.05 / 0.016, places=2)
        v.add(5.0, 100.0)                                                   # pausa longa: amostras velhas caem
        v.add(5.016, 100.0)
        self.assertEqual(v.velocity(), 0.0)
        v.reset()
        self.assertEqual(v.velocity(), 0.0)


class PaletteTests(unittest.TestCase):
    def test_gallery_is_dark_in_every_theme(self):
        for key in palettes.ALL_THEME_KEYS:
            pal = g.gallery_palette(palettes.resolve(key))
            for name, value in pal.items():
                self.assertRegex(value, r"^#[0-9a-f]{6}$", f"{key}:{name}")
            self.assertLess(colors.luminance(pal["bg_top"]), 0.04, key)
            self.assertLess(colors.luminance(pal["floor"]), colors.luminance(pal["bg_bottom"]) + 0.01, key)
            self.assertGreaterEqual(colors.contrast(pal["text"], pal["bg_bottom"]), 7.0, key)
            self.assertGreaterEqual(colors.contrast(pal["muted"], pal["bg_bottom"]), 4.5, key)

    def test_keeps_theme_hue(self):
        sepia = colors.parse_color(g.gallery_palette(palettes.resolve("sepia"))["bg_bottom"])
        green = colors.parse_color(g.gallery_palette(palettes.resolve("green"))["bg_bottom"])
        self.assertGreater(sepia[0], sepia[2])             # sépia: mais vermelho que azul
        self.assertGreater(green[1], green[0])             # verde: mais verde que vermelho

    def test_follows_colorblind_filter_and_transparent_panels(self):
        plain = g.gallery_palette(palettes.resolve("dark"))
        filtered = g.gallery_palette(palettes.resolve("dark", None, 100, "deuteranopia", 1.0))
        self.assertNotEqual(plain["accent"], filtered["accent"])
        faded = g.gallery_palette(palettes.resolve("dark", None, 40))        # painéis translúcidos (#aarrggbb)
        for value in faded.values():
            self.assertRegex(value, r"^#[0-9a-f]{6}$")

    def test_custom_theme(self):
        custom = {"bg": "#e6102030", "text": "#ffffff", "accent": "#ff8800"}
        pal = g.gallery_palette(palettes.resolve("custom", custom))
        self.assertGreater(colors.parse_color(pal["accent"])[0], 200)


class ShelfTests(unittest.TestCase):
    def test_spine_width_is_stable_and_in_range(self):
        for key in ("a", "Divina Comédia", "x" * 300, ""):
            w = sh.spine_width(key)
            self.assertEqual(w, sh.spine_width(key))
            self.assertTrue(sh.SPINE_MIN <= w <= sh.SPINE_MAX)
        self.assertGreater(len({sh.spine_width(str(i)) for i in range(30)}), 10)    # variam de livro para livro

    def test_layout_fits_and_orders(self):
        keys = [f"livro {i}" for i in range(5)]
        slots, hidden = sh.layout_books(keys, 600)
        self.assertEqual((len(slots), hidden), (5, 0))
        for a, b in zip(slots, slots[1:]):
            self.assertLess(a.x + a.width, b.x + 1e-6)                              # sem sobreposição
            self.assertGreater(b.x, a.x)
        last = slots[-1]
        self.assertLessEqual(last.x + last.width + sh.max_pull_extra(), 600 + 1e-6)   # sobra espaço para o livro puxado

    def test_layout_shrinks_then_cuts(self):
        keys = [f"v{i}" for i in range(20)]
        slots, hidden = sh.layout_books(keys, 420)
        self.assertEqual(len(slots) + hidden, 20)
        self.assertGreater(hidden, 0)
        self.assertGreaterEqual(min(s.width for s in slots), sh.SPINE_MIN * 0.7 - 0.01)
        self.assertLessEqual(slots[-1].x + slots[-1].width, 420 - sh.max_pull_extra() + 1e-6)

    def test_layout_edge_cases(self):
        self.assertEqual(sh.layout_books([], 500), ([], 0))
        self.assertEqual(sh.layout_books(["a", "b"], 10), ([], 2))                  # sem espaço nenhum: nada quebra
        slots, hidden = sh.layout_books([str(i) for i in range(40)], 5000)
        self.assertEqual(len(slots), sh.MAX_BOOKS)
        self.assertEqual(hidden, 40 - sh.MAX_BOOKS)                                  # os cortados pelo limite contam

    def test_pulled_geometry(self):
        yaw, lift, fwd, left, extra = sh.pulled_geometry(30, 0.0)
        self.assertEqual((yaw, lift, fwd, extra), (0.0, 0.0, 0.0, 0.0))
        self.assertAlmostEqual(left, -15.0)                                   # parado: só a lombada, centrada
        yaw, lift, fwd, left, extra = sh.pulled_geometry(30, 1.0)
        self.assertEqual((yaw, lift, fwd), (sh.PULL_YAW, sh.PULL_LIFT, sh.PULL_FORWARD))
        self.assertGreater(extra, sh.cover_width() * 0.4)                     # a capa aparece ao lado da lombada
        self.assertLess(extra, sh.cover_width() * 1.2)
        half = sh.pulled_geometry(30, 0.5)
        self.assertTrue(0 < half[0] < sh.PULL_YAW and 0 < half[4] < extra)
        grows = [sh.pulled_geometry(30, t / 10)[4] for t in range(11)]
        self.assertEqual(grows, sorted(grows))                                # abre aos poucos, sem recuar
        self.assertGreaterEqual(sh.max_pull_extra(), sh.pulled_geometry(sh.SPINE_MIN, 1.0)[4])

    def test_neighbors(self):
        self.assertEqual(sh.neighbor_shift(2, 3, 60.0), 0.0)                  # à esquerda: parado
        self.assertEqual(sh.neighbor_shift(3, 3, 60.0), 0.0)
        self.assertEqual(sh.neighbor_shift(4, 3, 60.0), 60.0)                 # à direita: abre espaço
        self.assertEqual(sh.neighbor_shift(4, None, 60.0), 0.0)

    def test_anchor_keeps_left_edge_in_place(self):
        """Com o desvio, a borda esquerda da lombada fica onde estava, em qualquer momento do puxar."""
        for t in (0.0, 0.3, 1.0):
            _y, _l, _f, left, _e = sh.pulled_geometry(30, t)
            slot_left = 200.0
            cx = slot_left - left
            faces = sh.projection.box_faces(cx, 0, 30, sh.cover_width(), sh.BOOK_H, sh.pulled_geometry(30, t)[0],
                                            sh.FOCAL, sh.pulled_geometry(30, t)[2])
            xs = [pt[0] for face in faces.values() if face for pt in face]
            self.assertAlmostEqual(min(xs), slot_left, places=6)

    def test_text_color_has_contrast(self):
        for rgb in ((255, 255, 255), (0, 0, 0), (200, 30, 30), (240, 220, 90), (20, 40, 90), (128, 128, 128)):
            fg = sh.readable_on(rgb)
            lum_a, lum_b = sh.relative_luminance(rgb), sh.relative_luminance(fg)
            ratio = (max(lum_a, lum_b) + 0.05) / (min(lum_a, lum_b) + 0.05)
            self.assertGreaterEqual(ratio, 4.5, rgb)

    def test_shade_and_fallback(self):
        self.assertEqual(sh.shade((100, 100, 100), 0.5), (50, 50, 50))
        self.assertEqual(sh.shade((100, 100, 100), 1.0), (100, 100, 100))
        self.assertTrue(all(c > 100 for c in sh.shade((100, 100, 100), 1.5)))
        self.assertEqual(sh.shade((250, 250, 250), 3), (255, 255, 255))
        self.assertEqual(sh.fallback_spine_rgb("x"), sh.fallback_spine_rgb("x"))
        self.assertNotEqual(sh.fallback_spine_rgb("x"), sh.fallback_spine_rgb("y"))


if __name__ == "__main__":
    unittest.main()
