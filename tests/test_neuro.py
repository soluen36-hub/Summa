import tempfile
import unittest
from pathlib import Path

from leitor import neuro
from leitor.prefs import DEFAULT_PREFS, normalize_pref


class FontTests(unittest.TestCase):
    def test_find_font_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            for name in ("OpenDyslexic-Regular.otf", "opendyslexic-bold.TTF", "Outra.otf", "OpenDyslexic.txt"):
                (d / name).write_bytes(b"x")
            (d / "OpenDyslexic-Dir.otf").mkdir()
            names = [p.name for p in neuro.find_font_files([d, d / "nao_existe"])]
            self.assertEqual(names, ["OpenDyslexic-Regular.otf", "opendyslexic-bold.TTF"])
            self.assertEqual(neuro.find_font_files([]), [])

    def test_font_dirs(self):
        self.assertEqual(neuro.font_dirs(["/app"]), [Path("/app/assets/fonts")])

    def test_effective_family(self):
        avail = {"Georgia", "Arial"}
        self.assertEqual(neuro.effective_family("Georgia", False, avail), ("Georgia", True))
        self.assertEqual(neuro.effective_family("Georgia", True, avail), ("Georgia", False))   # sem a fonte
        self.assertEqual(neuro.effective_family("Georgia", True, avail | {"OpenDyslexic"}), ("OpenDyslexic", True))
        self.assertEqual(neuro.effective_family("Georgia", True, {"opendyslexic"}), ("opendyslexic", True))
        self.assertEqual(neuro.effective_family("Georgia", True, {"OpenDyslexic3"}), ("OpenDyslexic3", True))
        self.assertFalse(neuro.has_dyslexic(avail))
        self.assertTrue(neuro.has_dyslexic(["OpenDyslexicAlta"]))


class OverlayTests(unittest.TestCase):
    def test_colors_and_opacity(self):
        self.assertIsNone(neuro.overlay_rgba("none", 12))
        self.assertIsNone(neuro.overlay_rgba("verde-limao", 12))
        self.assertEqual(neuro.overlay_rgba("blue", 12), (168, 216, 255, 31))
        self.assertEqual(neuro.overlay_rgba("mint", 100)[3], 76)   # no máximo 30%
        self.assertEqual(neuro.overlay_rgba("pink", 0)[3], 13)     # no mínimo 5%
        self.assertEqual(neuro.overlay_rgba("pink", "lixo")[3], 31)

    def test_keys_match_labels(self):
        self.assertEqual(neuro.OVERLAY_KEYS[0], "none")
        for key in neuro.OVERLAY_KEYS[1:]:
            self.assertRegex(neuro.OVERLAY_COLORS[key][1], r"^#[0-9a-f]{6}$")


class RulerTests(unittest.TestCase):
    def test_band_stays_inside(self):
        r = neuro.RulerState()
        self.assertEqual(r.band(60, 600), (270, 60))           # sem mouse: no meio
        r.on_mouse(2)
        self.assertEqual(r.band(60, 600), (0, 60))
        r.on_mouse(599)
        self.assertEqual(r.band(60, 600), (540, 60))
        self.assertEqual(r.band(900, 600), (0, 600))           # faixa maior que a área

    def test_mouse_moves_ruler(self):
        r = neuro.RulerState()
        self.assertTrue(r.on_mouse(100))
        self.assertFalse(r.on_mouse(100))                      # parado: nada muda
        self.assertTrue(r.on_mouse(150))

    def test_keys_take_over_until_mouse_moves(self):
        r = neuro.RulerState()
        r.on_mouse(300)
        self.assertEqual(r.on_key(+1, 60, 600), 0)
        self.assertEqual(r.center, 330)                        # meia faixa para baixo
        self.assertFalse(r.on_mouse(301))                      # mouse parado (menos de 3 px): a régua fica
        self.assertEqual(r.center, 330)
        self.assertTrue(r.on_mouse(320))                       # mouse andou: volta ao mouse
        self.assertEqual(r.center, 320)

    def test_edges_ask_for_scroll(self):
        r = neuro.RulerState()
        r.on_mouse(560)
        self.assertEqual(r.on_key(+1, 60, 600), 30)            # passou do fim: rola e trava na borda
        self.assertEqual(r.center, 570)
        self.assertEqual(r.on_key(+1, 60, 600), 30)
        r.on_mouse(10)
        r.on_key(-1, 60, 600)
        self.assertEqual(r.on_key(-1, 60, 600), -30)
        self.assertEqual(r.center, 30)

    def test_tiny_view_does_not_crash(self):
        r = neuro.RulerState()
        self.assertEqual(r.band(56, 0)[1], 1)
        r.on_key(+1, 56, 0)
        r.on_key(-1, 56, 10)


class PrefTests(unittest.TestCase):
    def test_defaults_are_off(self):
        for key in ("dyslexic_font", "ruler_on"):
            self.assertIs(DEFAULT_PREFS[key], False)
        self.assertEqual(DEFAULT_PREFS["overlay_color"], "none")

    def test_normalize(self):
        self.assertIs(normalize_pref("ruler_on", "true"), True)
        self.assertIs(normalize_pref("dyslexic_font", "false"), False)
        self.assertEqual(normalize_pref("ruler_style", "focus"), "focus")
        self.assertEqual(normalize_pref("ruler_style", "x"), "band")
        self.assertEqual(normalize_pref("ruler_opacity", 5), neuro.RULER_OPACITY_MIN)
        self.assertEqual(normalize_pref("ruler_opacity", 500), neuro.RULER_OPACITY_MAX)
        self.assertEqual(normalize_pref("ruler_height", "x"), neuro.RULER_HEIGHT_DEFAULT)
        self.assertEqual(normalize_pref("overlay_color", "mint"), "mint")
        self.assertEqual(normalize_pref("overlay_color", None), "none")
        self.assertEqual(normalize_pref("overlay_opacity", 99), neuro.OVERLAY_OPACITY_MAX)

    def test_defaults_are_valid(self):
        for key in ("dyslexic_font", "ruler_on", "ruler_style", "ruler_opacity", "ruler_height",
                    "overlay_color", "overlay_opacity"):
            self.assertEqual(normalize_pref(key, DEFAULT_PREFS[key]), DEFAULT_PREFS[key], key)


if __name__ == "__main__":
    unittest.main()
