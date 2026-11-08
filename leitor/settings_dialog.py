"""Janela de configurações (link "Configurações" da tela inicial e Ctrl+,).

Três abas: **Geral** (aparência, leitura de texto, biblioteca), **Acessibilidade** (daltonismo, dislexia, régua de foco,
camada de cor) e **Idioma**. Ao trocar o idioma, a janela se reconstrói no novo idioma, na mesma aba.
Aplica as mudanças ao vivo: cada ajuste emite `changed(chave, valor)` depois de uma pequena pausa
(para o texto não ser recomposto a cada pixel do controle deslizante). A janela não grava nada:
quem decide o que fazer com os valores é a janela principal.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QImageReader
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel,
    QRadioButton, QScrollArea, QSlider, QSpinBox, QTabWidget, QVBoxLayout, QWidget,
)

from . import colorblind, i18n
from .constants import FONT_MAX, FONT_MIN
from .customcolor_dialog import CustomColorDialog
from .i18n import tr
from .icons import ICON
from . import neuro
from .palettes import THEMES
from .prefs import (
    BG_DIM_MAX, BG_DIM_MIN, DEFAULT_PREFS, FONT_FAMILIES, LINE_SPACING_MAX, LINE_SPACING_MIN,
    PANEL_OPACITY_MAX, PANEL_OPACITY_MIN, TEXT_WIDTH_MAX, TEXT_WIDTH_MIN,
)
from .widgets import AnimatedButton, notify

SWATCHES = ("#e53935", "#43a047", "#1e88e5", "#fb8c00", "#8e24aa", "#fdd835", "#00acc1", "#ec407a")  # amostra do filtro
TAB_GENERAL, TAB_ACCESSIBILITY, TAB_LANGUAGE = "general", "accessibility", "language"
TAB_ORDER = (TAB_GENERAL, TAB_ACCESSIBILITY, TAB_LANGUAGE)


def _image_filter() -> str:
    return f"{tr('filter.images')} (*.png *.jpg *.jpeg *.bmp *.webp);;{tr('filter.all_files')} (*)"


class SettingsDialog(QDialog):
    changed = Signal(str, object)        # chave da preferência, novo valor
    clear_cache_requested = Signal()
    open_cache_requested = Signal()
    open_fonts_requested = Signal()

    def __init__(self, parent, values: dict, tab: str = TAB_GENERAL):
        super().__init__(parent)
        self.setObjectName("settings")
        self.setMinimumWidth(520)
        self.resize(560, 700)
        self._loading = True
        self._values = dict(DEFAULT_PREFS, **values)
        self._pending: dict = {}
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(220)
        self._debounce.timeout.connect(self._flush)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 20)
        root.setSpacing(12)
        self.title_label = QLabel(objectName="settitle")
        root.addWidget(self.title_label)

        self.tabs = QTabWidget()
        self._pages: list[QWidget] = []
        root.addWidget(self.tabs, 1)

        # --- rodapé
        footer = QHBoxLayout()
        footer.setSpacing(8)
        self.btn_reset = AnimatedButton()
        self.btn_reset.clicked.connect(self.reset)
        self.btn_close = AnimatedButton(primary=True)
        self.btn_close.setMinimumWidth(120)
        self.btn_close.clicked.connect(self.accept)
        footer.addWidget(self.btn_reset)
        footer.addStretch(1)
        footer.addWidget(self.btn_close)
        root.addLayout(footer)

        self._rebuild()
        self.set_values(values)
        self.tabs.setCurrentIndex(TAB_ORDER.index(tab) if tab in TAB_ORDER else 0)

    # ---- (re)construção no idioma ativo
    def _rebuild(self):
        """Textos da janela e das abas no idioma ativo. Recria as abas (os valores ficam em `self._values`)."""
        self.setWindowTitle(tr("set.title"))
        self.title_label.setText(tr("set.title"))
        self.btn_reset.setText(tr("set.reset"))
        self.btn_close.setText(tr("common.close"))
        self.tabs.clear()
        for page in self._pages:
            page.deleteLater()
        self._pages = [
            self._scrolling(self._build_general()),
            self._scrolling(self._build_accessibility()),
            self._scrolling(self._build_language()),
        ]
        names = (tr("set.tab_general"), tr("set.tab_access"), f"{ICON['language']}  {tr('set.tab_language')}")
        for page, name in zip(self._pages, names):
            self.tabs.addTab(page, name)

    def _retranslate(self):
        """Depois de escolher outro idioma: refaz a janela inteira, na mesma aba, com os mesmos valores."""
        index = self.tabs.currentIndex()
        self._rebuild()
        self.tabs.setCurrentIndex(max(0, index))
        self.set_values(self._values)

    # ---- aba Geral
    def _build_general(self) -> QWidget:
        page, root = self._page()

        # Aparência: tema, cor personalizada e plano de fundo
        root.addWidget(self._section(tr("set.sec_appearance")))
        self.theme = QComboBox()
        for t in THEMES.values():
            self.theme.addItem(f"{t.symbol}  {tr('theme.' + t.key)}", t.key)
        self.theme.currentIndexChanged.connect(lambda _i: self._queue("theme", self.theme.currentData()))
        root.addLayout(self._row(tr("set.theme"), self.theme))

        self.btn_custom = AnimatedButton(tr("set.custom_color_button"))
        self.btn_custom.setToolTip(tr("set.custom_color_tip"))
        self.btn_custom.clicked.connect(self._open_custom_colors)
        root.addLayout(self._row(tr("set.custom_color"), self.btn_custom))

        self.btn_photo = AnimatedButton(tr("set.photo_button"))
        self.btn_photo.clicked.connect(self._choose_photo)
        self.btn_photo_clear = AnimatedButton(tr("common.remove"))
        self.btn_photo_clear.setMinimumWidth(100)
        self.btn_photo_clear.clicked.connect(self._clear_photo)
        root.addLayout(self._row(tr("set.background"), self.btn_photo, self.btn_photo_clear))
        self.photo_label = QLabel("", objectName="setvalue")
        self.photo_label.setWordWrap(True)
        root.addWidget(self.photo_label)

        self.dim, self.dim_value = self._slider(BG_DIM_MIN, BG_DIM_MAX, 5)
        self.dim.valueChanged.connect(lambda v: self._on_slider("bg_dim", v, self.dim_value, "{}%"))
        root.addLayout(self._row(tr("set.dim"), self.dim, self.dim_value))

        self.opacity, self.opacity_value = self._slider(PANEL_OPACITY_MIN, PANEL_OPACITY_MAX, 5)
        self.opacity.valueChanged.connect(lambda v: self._on_slider("panel_opacity", v, self.opacity_value, "{}%"))
        root.addLayout(self._row(tr("set.panel_opacity"), self.opacity, self.opacity_value))
        hint = QLabel(tr("set.panel_hint"), objectName="setvalue")
        hint.setWordWrap(True)
        root.addWidget(hint)

        # Leitura de texto
        root.addWidget(self._section(tr("set.sec_reading")))
        self.family = QComboBox()
        self.family.addItems(FONT_FAMILIES)
        self.family.currentTextChanged.connect(lambda t: self._queue("font_family", t))
        root.addLayout(self._row(tr("set.font"), self.family))

        self.size = QSpinBox()
        self.size.setRange(FONT_MIN, FONT_MAX)
        self.size.setSuffix(" pt")
        self.size.valueChanged.connect(lambda v: self._queue("font_size", v))
        root.addLayout(self._row(tr("set.font_size"), self.size))

        self.spacing, self.spacing_value = self._slider(LINE_SPACING_MIN, LINE_SPACING_MAX, 5)
        self.spacing.valueChanged.connect(lambda v: self._on_slider("line_spacing", v, self.spacing_value, "{}%"))
        root.addLayout(self._row(tr("set.line_spacing"), self.spacing, self.spacing_value))

        self.width_slider, self.width_value = self._slider(TEXT_WIDTH_MIN, TEXT_WIDTH_MAX, 20)
        self.width_slider.valueChanged.connect(
            lambda v: self._on_slider("text_width", v, self.width_value, "{} px"))
        root.addLayout(self._row(tr("set.column_width"), self.width_slider, self.width_value))

        self.justify = QCheckBox(tr("set.justify"))
        self.justify.toggled.connect(lambda on: self._queue("justify", on))
        root.addWidget(self.justify)

        self.pdf_mode = QComboBox()
        self.pdf_mode.addItem(tr("set.pdf_auto"), "auto")
        self.pdf_mode.addItem(tr("set.pdf_pages"), "pages")
        self.pdf_mode.currentIndexChanged.connect(lambda _i: self._queue("pdf_mode", self.pdf_mode.currentData()))
        root.addLayout(self._row(tr("set.pdfs"), self.pdf_mode))
        hint = QLabel(tr("set.pdf_hint"), objectName="setvalue")
        hint.setWordWrap(True)
        root.addWidget(hint)

        self.page_flip = QCheckBox(tr("set.page_flip"))
        self.page_flip.toggled.connect(lambda on: self._queue("page_flip", on))
        root.addWidget(self.page_flip)
        flip_hint = QLabel(tr("set.page_flip_hint"), objectName="setvalue")
        flip_hint.setWordWrap(True)
        root.addWidget(flip_hint)

        # Biblioteca
        root.addWidget(self._section(tr("set.sec_library")))
        self.shelf_view = QCheckBox(tr("set.shelf_view"))
        self.shelf_view.toggled.connect(lambda on: self._queue("shelf_view", on))
        root.addWidget(self.shelf_view)
        self.gallery_3d = QCheckBox(tr("set.gallery_3d"))
        self.gallery_3d.toggled.connect(lambda on: self._queue("gallery_3d", on))
        root.addWidget(self.gallery_3d)
        self.reduce_motion = QCheckBox(tr("set.reduce_motion"))
        self.reduce_motion.toggled.connect(lambda on: self._queue("reduce_motion", on))
        root.addWidget(self.reduce_motion)
        visual_hint = QLabel(tr("set.visual_hint"), objectName="setvalue")
        visual_hint.setWordWrap(True)
        root.addWidget(visual_hint)
        cache_row = QHBoxLayout()
        cache_row.setSpacing(8)
        btn_clear = AnimatedButton(tr("set.cache_clear"))
        btn_clear.clicked.connect(self.clear_cache_requested)
        btn_open = AnimatedButton(tr("set.cache_open"))
        btn_open.clicked.connect(self.open_cache_requested)
        cache_row.addWidget(btn_clear)
        cache_row.addWidget(btn_open)
        root.addLayout(cache_row)
        root.addStretch(1)
        return page

    # ---- aba Acessibilidade
    def _build_accessibility(self) -> QWidget:
        page, root = self._page()
        root.addWidget(self._section(tr("set.sec_colorblind")))
        intro = QLabel(tr("set.colorblind_intro"), objectName="setvalue")
        intro.setWordWrap(True)
        root.addWidget(intro)

        self.cb_group = QButtonGroup(self)
        self.cb_radios: dict[str, QRadioButton] = {}
        for kind in colorblind.KINDS:
            radio = QRadioButton(tr(f"colorblind.{kind}"))
            self.cb_group.addButton(radio)
            self.cb_radios[kind] = radio
            radio.toggled.connect(lambda on, k=kind: on and self._on_colorblind(k))
            root.addWidget(radio)

        self.cb_strength, self.cb_strength_value = self._slider(0, 100, 5)
        self.cb_strength.valueChanged.connect(
            lambda v: self._on_slider("colorblind_strength", v, self.cb_strength_value, "{}%"))
        root.addLayout(self._row(tr("set.strength"), self.cb_strength, self.cb_strength_value))

        root.addWidget(self._section(tr("set.sec_sample")))
        sample_hint = QLabel(tr("set.sample_hint"), objectName="setvalue")
        sample_hint.setWordWrap(True)
        root.addWidget(sample_hint)
        self.swatch_rows: list[list[QLabel]] = []
        for _ in range(2):
            row = QHBoxLayout()
            row.setSpacing(6)
            labels = []
            for _color in SWATCHES:
                chip = QLabel()
                chip.setFixedSize(46, 30)
                labels.append(chip)
                row.addWidget(chip)
            row.addStretch(1)
            root.addLayout(row)
            self.swatch_rows.append(labels)

        # ---- dislexia
        root.addWidget(self._section(tr("set.sec_dyslexia")))
        self.dys = QCheckBox(tr("set.dys_check"))
        self.dys.toggled.connect(lambda on: self._queue("dyslexic_font", on))
        root.addWidget(self.dys)
        self.dys_hint = QLabel("", objectName="setvalue")
        self.dys_hint.setWordWrap(True)
        root.addWidget(self.dys_hint)
        btn_fonts = AnimatedButton(tr("set.dys_folder"))
        btn_fonts.clicked.connect(self.open_fonts_requested)
        root.addWidget(btn_fonts)

        # ---- régua de foco (TDAH e dislexia)
        root.addWidget(self._section(tr("set.sec_ruler")))
        self.ruler_on = QCheckBox(tr("set.ruler_on"))
        self.ruler_on.toggled.connect(lambda on: self._queue("ruler_on", on))
        root.addWidget(self.ruler_on)
        self.ruler_style = QComboBox()
        self.ruler_style.addItem(tr("set.ruler_band"), "band")
        self.ruler_style.addItem(tr("set.ruler_focus"), "focus")
        self.ruler_style.currentIndexChanged.connect(lambda _i: self._queue("ruler_style", self.ruler_style.currentData()))
        root.addLayout(self._row(tr("set.ruler_style"), self.ruler_style))
        self.ruler_opacity, self.ruler_opacity_value = self._slider(neuro.RULER_OPACITY_MIN, neuro.RULER_OPACITY_MAX, 5)
        self.ruler_opacity.valueChanged.connect(
            lambda v: self._on_slider("ruler_opacity", v, self.ruler_opacity_value, "{}%"))
        root.addLayout(self._row(tr("set.opacity"), self.ruler_opacity, self.ruler_opacity_value))
        self.ruler_height, self.ruler_height_value = self._slider(neuro.RULER_HEIGHT_MIN, neuro.RULER_HEIGHT_MAX, 4)
        self.ruler_height.valueChanged.connect(
            lambda v: self._on_slider("ruler_height", v, self.ruler_height_value, "{} px"))
        root.addLayout(self._row(tr("set.ruler_height"), self.ruler_height, self.ruler_height_value))
        ruler_hint = QLabel(tr("set.ruler_hint"), objectName="setvalue")
        ruler_hint.setWordWrap(True)
        root.addWidget(ruler_hint)

        # ---- sobrecarga sensorial
        root.addWidget(self._section(tr("set.sec_tint")))
        tint_intro = QLabel(tr("set.tint_intro"), objectName="setvalue")
        tint_intro.setWordWrap(True)
        root.addWidget(tint_intro)
        self.tint = QComboBox()
        for key in neuro.OVERLAY_KEYS:
            self.tint.addItem(tr(f"overlay.{key}"), key)
        self.tint.currentIndexChanged.connect(lambda _i: self._on_tint())
        root.addLayout(self._row(tr("set.tint_color"), self.tint))
        self.tint_opacity, self.tint_opacity_value = self._slider(neuro.OVERLAY_OPACITY_MIN, neuro.OVERLAY_OPACITY_MAX, 1)
        self.tint_opacity.valueChanged.connect(
            lambda v: self._on_slider("overlay_opacity", v, self.tint_opacity_value, "{}%"))
        root.addLayout(self._row(tr("set.opacity"), self.tint_opacity, self.tint_opacity_value))
        root.addStretch(1)
        return page

    # ---- aba Idioma
    def _build_language(self) -> QWidget:
        page, root = self._page()
        root.addWidget(self._section(tr("set.sec_language")))
        intro = QLabel(tr("set.language_intro"), objectName="setvalue")
        intro.setWordWrap(True)
        root.addWidget(intro)
        self.lang_group = QButtonGroup(self)
        self.lang_radios: dict[str, QRadioButton] = {}
        for code, native, english in i18n.languages():
            label = native if native.casefold() == english.casefold() else f"{native}   ·   {english}"
            radio = QRadioButton(label)
            radio.setMinimumHeight(30)
            self.lang_group.addButton(radio)
            self.lang_radios[code] = radio
            radio.toggled.connect(lambda on, c=code: on and self._on_language(c))
            root.addWidget(radio)
        note = QLabel(tr("set.language_note"), objectName="setvalue")
        note.setWordWrap(True)
        root.addWidget(note)
        root.addStretch(1)
        return page

    def _on_language(self, code: str):
        if self._loading or code == i18n.current():
            return
        self._emit_now("language", code)         # a janela principal troca o idioma na hora
        QTimer.singleShot(0, self._retranslate)  # e esta janela se refaz (fora do sinal do botão que acabou de mudar)

    # ---- montagem
    def _page(self):
        page = QWidget(objectName="page")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 4, 8, 4)
        lay.setSpacing(12)
        return page, lay

    def _scrolling(self, page: QWidget) -> QScrollArea:
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        area.setWidget(page)
        return area

    def _section(self, text: str) -> QWidget:
        box = QFrame()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(6)
        lay.addWidget(QLabel(text, objectName="section"))
        line = QFrame(objectName="line")
        line.setFixedHeight(1)
        lay.addWidget(line)
        return box

    def _row(self, label: str, *widgets) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(12)
        name = QLabel(label)
        name.setMinimumWidth(150)
        row.addWidget(name)
        for i, w in enumerate(widgets):
            row.addWidget(w, 1 if i == 0 else 0)
        return row

    def _slider(self, lo: int, hi: int, step: int):
        slider = QSlider(Qt.Horizontal)
        slider.setRange(lo, hi)
        slider.setSingleStep(step)
        slider.setPageStep(step * 4)
        value = QLabel(objectName="setvalue")
        value.setMinimumWidth(56)
        value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        return slider, value

    # ---- ações da aba Geral
    def _open_custom_colors(self):
        keys = ("custom_bg", "custom_text", "custom_accent")
        current = {k: self._values.get(k, DEFAULT_PREFS[k]) for k in keys}
        current["theme"] = self.theme.currentData()
        dialog = CustomColorDialog(self, current)
        dialog.changed.connect(self._emit_now)
        dialog.exec()
        dialog.deleteLater()
        self._loading = True
        self.theme.setCurrentIndex(max(0, self.theme.findData(self._values.get("theme"))))
        self._loading = False

    def _choose_photo(self):
        start = str(Path(self._values["bg_image"]).parent) if self._values.get("bg_image") else str(Path.home())
        path, _ = QFileDialog.getOpenFileName(self, tr("set.photo_dialog"), start, _image_filter())
        if not path:
            return
        if not QImageReader(path).canRead():
            notify(self, "warning", tr("set.photo_bad_title"), tr("set.photo_bad_text"))
            return
        self._emit_now("bg_image", path)
        if int(self._values.get("panel_opacity", 100)) == 100:  # para a foto aparecer, afrouxa os painéis uma vez
            self._emit_now("panel_opacity", 80)
        self._update_photo_widgets()

    def _clear_photo(self):
        self._emit_now("bg_image", "")
        self._update_photo_widgets()

    def _update_photo_widgets(self):
        path = self._values.get("bg_image", "")
        self.photo_label.setText(tr("set.photo_name", name=Path(path).name) if path else tr("set.photo_none"))
        self.photo_label.setToolTip(path)
        self.btn_photo_clear.setEnabled(bool(path))
        self.dim.setEnabled(bool(path))
        self._loading = True
        self.opacity.setValue(int(self._values.get("panel_opacity", 100)))
        self.opacity_value.setText(f"{self.opacity.value()}%")
        self._loading = False

    # ---- ações da aba Acessibilidade
    def _on_colorblind(self, kind: str):
        if self._loading:
            return
        self.cb_strength.setEnabled(kind != "none")
        self._queue("colorblind", kind)
        self._values["colorblind"] = kind
        self._update_swatches()

    def _on_tint(self):
        if self._loading:
            return
        self._queue("overlay_color", self.tint.currentData())
        self.tint_opacity.setEnabled(self.tint.currentData() != "none")

    def _update_dys_hint(self):
        if self._values.get("dyslexic_available"):
            self.dys_hint.setText(tr("set.dys_found"))
        else:
            self.dys_hint.setText(tr("set.dys_missing"))

    def _update_swatches(self):
        kind = self._values.get("colorblind", "none")
        strength = self._values.get("colorblind_strength", 100)
        for color, top, bottom in zip(SWATCHES, self.swatch_rows[0], self.swatch_rows[1]):
            top.setStyleSheet(f"background: {color}; border-radius: 6px;")
            bottom.setStyleSheet(f"background: {colorblind.transform_color(color, kind, strength)}; border-radius: 6px;")

    # ---- valores
    def set_values(self, values: dict):
        """Atualiza os controles sem disparar `changed`."""
        self._loading = True
        self._values.update(values)
        v = self._values
        self.theme.setCurrentIndex(max(0, self.theme.findData(v["theme"])))
        self.family.setCurrentText(v["font_family"])
        self.size.setValue(int(v["font_size"]))
        self.spacing.setValue(int(v["line_spacing"]))
        self.spacing_value.setText(f"{self.spacing.value()}%")
        self.width_slider.setValue(int(v["text_width"]))
        self.width_value.setText(f"{self.width_slider.value()} px")
        self.justify.setChecked(bool(v["justify"]))
        for key in ("shelf_view", "gallery_3d", "reduce_motion"):
            getattr(self, key).setChecked(bool(v.get(key, False)))
        self.page_flip.setChecked(bool(v.get("page_flip", True)))
        self.pdf_mode.setCurrentIndex(1 if v["pdf_mode"] == "pages" else 0)
        self.dim.setValue(int(v["bg_dim"]))
        self.dim_value.setText(f"{self.dim.value()}%")
        self.opacity.setValue(int(v["panel_opacity"]))
        self.opacity_value.setText(f"{self.opacity.value()}%")
        kind = v["colorblind"] if v["colorblind"] in self.cb_radios else "none"
        self.cb_radios[kind].setChecked(True)
        self.cb_strength.setValue(int(v["colorblind_strength"]))
        self.cb_strength_value.setText(f"{self.cb_strength.value()}%")
        self.cb_strength.setEnabled(kind != "none")
        self._update_swatches()
        self.dys.setChecked(bool(v["dyslexic_font"]))
        self.ruler_on.setChecked(bool(v["ruler_on"]))
        self.ruler_style.setCurrentIndex(max(0, self.ruler_style.findData(v["ruler_style"])))
        self.ruler_opacity.setValue(int(v["ruler_opacity"]))
        self.ruler_opacity_value.setText(f"{self.ruler_opacity.value()}%")
        self.ruler_height.setValue(int(v["ruler_height"]))
        self.ruler_height_value.setText(f"{self.ruler_height.value()} px")
        self.tint.setCurrentIndex(max(0, self.tint.findData(v["overlay_color"])))
        self.tint_opacity.setValue(int(v["overlay_opacity"]))
        self.tint_opacity_value.setText(f"{self.tint_opacity.value()}%")
        self.tint_opacity.setEnabled(self.tint.currentData() != "none")
        self._update_dys_hint()
        code = v.get("language") or i18n.current()
        radio = self.lang_radios.get(code) or next(iter(self.lang_radios.values()))
        radio.setChecked(True)
        self._loading = False
        self._update_photo_widgets()

    def _on_slider(self, key: str, value: int, label: QLabel, fmt: str):
        label.setText(fmt.format(value))
        self._values[key] = value
        if key == "colorblind_strength":
            self._update_swatches()
        self._queue(key, value)

    def _queue(self, key: str, value):
        if self._loading:
            return
        self._values[key] = value
        self._pending[key] = value
        self._debounce.start()

    def _emit_now(self, key: str, value):
        """Aplica já (escolhas feitas em janelas de seleção, sem ajuste fino para esperar)."""
        self._values[key] = value
        self._pending.pop(key, None)
        self.changed.emit(key, value)

    def _flush(self):
        pending, self._pending = self._pending, {}
        for key, value in pending.items():
            self.changed.emit(key, value)

    def reset(self):
        """Volta tudo ao padrão, menos o idioma (quem trocou de idioma não quer ficar sem entender a janela)."""
        defaults = {k: v for k, v in DEFAULT_PREFS.items() if k != "language"}
        self.set_values(defaults)
        self._pending = dict(defaults)
        self._debounce.stop()
        self._flush()

    def done(self, result: int):
        self._debounce.stop()
        self._flush()  # não perde um ajuste feito nos últimos milissegundos
        super().done(result)
