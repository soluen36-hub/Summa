import re
import unittest
from pathlib import Path

from leitor.icons import ICON, TEXT_STYLE, with_icon
from leitor.palettes import (
    COLOR_KEYS, DERIVED_KEYS, DEFAULT_THEME, THEME_KEYS, THEMES, colors_for, contrast, migrate_legacy_theme,
    next_theme, normalize_theme,
)

HEX = re.compile(r"^#(?:[0-9a-f]{2}){3,4}$")   # #rrggbb ou #aarrggbb (com transparência)
ROOT = Path(__file__).resolve().parents[1] / "leitor"


class PaletteTests(unittest.TestCase):
    def test_four_themes_in_order(self):
        self.assertEqual(THEME_KEYS, ["light", "dark", "sepia", "green"])

    def test_every_theme_has_exactly_the_color_keys(self):
        for key, theme in THEMES.items():
            self.assertEqual(set(theme.colors), set(COLOR_KEYS), key)
            for name, value in theme.colors.items():
                self.assertRegex(value, HEX, f"{key}.{name}")

    def test_qss_only_uses_known_keys(self):
        used = set(re.findall(r"c\['(\w+)'\]", (ROOT / "theme.py").read_text(encoding="utf8")))
        used |= set(re.findall(r"c\[\"(\w+)\"\]", (ROOT / "widgets.py").read_text(encoding="utf8")))
        used |= set(re.findall(r"c\[\"(\w+)\"\]", (ROOT / "library.py").read_text(encoding="utf8")))
        self.assertTrue(used)
        self.assertLessEqual(used, set(COLOR_KEYS) | set(DERIVED_KEYS))

    def test_text_is_readable(self):
        for key, theme in THEMES.items():
            c = theme.colors
            checks = {
                "text/card": (c["text"], c["card"], 7.0),
                "muted/card": (c["muted"], c["card"], 4.5),
                "side_text/side": (c["side_text"], c["side"], 7.0),
                "side_muted/side": (c["side_muted"], c["side"], 4.5),
                "btn_text/accent": (c["btn_text"], c["accent"], 4.5),
                "accent/card": (c["accent"], c["card"], 4.5),  # links na tela inicial
                "side_text/side_btn": (c["side_text"], c["side_btn"], 4.5),
            }
            for name, (fg, bg, minimum) in checks.items():
                self.assertGreaterEqual(contrast(fg, bg), minimum, f"{key}: {name}")

    def test_themes_look_different(self):
        cards = {t.colors["card"] for t in THEMES.values()}
        self.assertEqual(len(cards), len(THEMES))

    def test_sepia_is_warm_and_green_is_green(self):
        r, g, b = (int(THEMES["sepia"].colors["card"][i:i + 2], 16) for i in (1, 3, 5))
        self.assertTrue(r > g > b)
        r, g, b = (int(THEMES["green"].colors["card"][i:i + 2], 16) for i in (1, 3, 5))
        self.assertTrue(g > r and g > b)

    def test_normalize_and_migrate(self):
        self.assertEqual(normalize_theme("sepia"), "sepia")
        for bad in (None, "", "rosa", 3, ["dark"]):
            self.assertEqual(normalize_theme(bad), DEFAULT_THEME)
        self.assertEqual(migrate_legacy_theme(True), "dark")
        self.assertEqual(migrate_legacy_theme("true"), "dark")
        self.assertEqual(migrate_legacy_theme(False), "light")
        self.assertEqual(migrate_legacy_theme("false"), "light")
        self.assertEqual(colors_for("lixo"), THEMES[DEFAULT_THEME].colors)

    def test_cycle_visits_all_and_returns(self):
        seen, key = [], "light"
        for _ in range(len(THEME_KEYS)):
            seen.append(key)
            key = next_theme(key)
        self.assertEqual(key, "light")
        self.assertEqual(sorted(seen), sorted(THEME_KEYS))
        self.assertEqual(next_theme("???"), "dark")  # desconhecido conta como o padrão


class IconTests(unittest.TestCase):
    def test_no_color_emoji(self):
        for name, glyph in ICON.items():
            for ch in glyph:
                self.assertFalse(0x1F000 <= ord(ch) <= 0x1FFFF, f"{name} é emoji")
                self.assertNotEqual(ord(ch), 0xFE0F, f"{name}: seletor de emoji")

    def test_emoji_capable_symbols_force_text_style(self):
        # ⚙ e ⌨ também existem como emoji colorido: precisam do seletor de texto
        self.assertTrue(ICON["settings"].endswith(TEXT_STYLE))
        self.assertTrue(ICON["shortcuts"].endswith(TEXT_STYLE))

    def test_each_theme_has_a_symbol(self):
        for key, theme in THEMES.items():
            self.assertEqual(theme.symbol, ICON["theme_" + key])

    def test_with_icon(self):
        self.assertEqual(with_icon("open", "Abrir"), ICON["open"] + "  Abrir")
        self.assertEqual(with_icon("open"), ICON["open"])

    def test_source_has_no_emoji_literals(self):
        pattern = re.compile("[\U0001F000-\U0001FFFF️]")
        for path in ROOT.glob("*.py"):
            self.assertIsNone(pattern.search(path.read_text(encoding="utf8")), path.name)


if __name__ == "__main__":
    unittest.main()
