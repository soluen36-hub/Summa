"""Áreas de leitura: texto (Reader) e quadrinhos (ComicView).
"""
from __future__ import annotations

import logging

from PySide6.QtCore import QElapsedTimer, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QImageReader, QPixmap, QTransform
from PySide6.QtWidgets import QFrame, QLabel, QScrollArea, QTextBrowser

from . import colorblind, flipmath, viewmath
from .i18n import tr

log = logging.getLogger(__name__)


# --------------------------------------------------------------------------
# Leitura
# --------------------------------------------------------------------------
class Reader(QTextBrowser):
    """Área de leitura de texto, com margens que mantêm uma coluna confortável."""

    def __init__(self, max_text_width: int = 780):
        super().__init__()
        self.max_text_width = max_text_width
        self.viewport().setAutoFillBackground(False)

    def set_text_width(self, width: int):
        """Muda a largura máxima da coluna de texto e reaplica as margens na hora."""
        self.max_text_width = width
        self._apply_margins()

    def _apply_margins(self):
        side = max(36, (self.width() - self.max_text_width) // 2)
        self.setViewportMargins(side, 36, side, 36)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_margins()


class Toast(QLabel):
    """Aviso rápido no canto da tela, como o "Zoom: Ajustar na Página" do SumatraPDF."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("toast")
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(1700)
        self._timer.timeout.connect(self.hide)
        self.hide()

    def show_text(self, text: str):
        self.setText(text)
        self.adjustSize()
        self.move(14, 14)
        self.raise_()
        self.show()
        self._timer.start()


class ComicView(QScrollArea):
    """Mostra uma página por vez (quadrinhos ou PDF em imagem), no estilo do SumatraPDF:
    ajustar à página / à largura, tamanho real, zoom, rotação e arrastar para mover."""
    page_changed = Signal(int, int)   # índice, total
    fit_changed = Signal(str, float)  # modo de ajuste e zoom (quando o usuário os muda)

    def __init__(self, fit: str = "width", zoom: float = 1.0):
        super().__init__()
        self.setObjectName("comic")
        self.setFrameShape(QFrame.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)  # só aparece com zoom maior que a janela
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)  # evita "pulos" de largura
        self.setFocusPolicy(Qt.StrongFocus)
        self.viewport().setAutoFillBackground(False)
        self.viewport().setCursor(Qt.OpenHandCursor)  # arrastar com o botão esquerdo move a página

        self.label = QLabel()
        self.label.setAlignment(Qt.AlignCenter)
        self.setWidget(self.label)
        self._toast = Toast(self)

        self._pages: list = []          # caminhos das imagens (quadrinhos) ou None por página (PDF)
        self._source = None             # PdfPageSource quando o livro é um PDF aberto como páginas
        self._cache: dict = {}          # (página, largura em px, rotação) -> QPixmap, só no modo PDF
        self._index = 0
        self._fit = fit                 # "width", "page", "actual" ou "custom"
        self._zoom = zoom               # fator usado em "custom" (1.0 = tamanho real)
        self._scale = 1.0               # escala realmente aplicada à página atual
        self._rotation = 0              # 0, 90, 180 ou 270 (volta a 0 ao abrir outro livro)
        self._cb = ("none", 1.0)        # filtro de daltonismo: (tipo, intensidade 0..1)
        self._drag = None               # (ponto inicial, rolagem horizontal, rolagem vertical)
        self._clock = QElapsedTimer()
        self._clock.start()
        self._last_move = 0
        self._resize_timer = QTimer(self)
        self._resize_timer.setSingleShot(True)
        self._resize_timer.setInterval(150)
        self._resize_timer.timeout.connect(self._refresh)
        self._has_page_image = False    # já há uma página desenhada na tela (sem ela não há o que virar)
        self._flip = False              # virada de página em 3D ligada (preferência "page_flip")
        self._flipper = None            # FlipOverlay: criado só na primeira virada (carregamento leve)
        self._last_nav = -flipmath.MIN_GAP_MS   # instante da última troca de página (ms do relógio interno)
        self._flip_gen = 0              # número da virada em curso (uma virada cancelada não continua sozinha)
        self._flip_bg = QColor("#1c1c1e")

    @property
    def index(self) -> int:
        return self._index

    @property
    def total(self) -> int:
        return len(self._pages)

    # ---- conteúdo
    def set_pages(self, pages, index: int = 0):
        self._source = None
        self._cache.clear()
        self._pages = list(pages)
        self.go_to(index, animate=False)

    def set_pdf(self, source, index: int = 0):
        """Mostra um PDF página por página; cada página só é desenhada quando aparece."""
        self._source = source
        self._cache.clear()
        self._pages = [None] * source.count
        self.go_to(index, animate=False)

    def clear(self):
        self._stop_flip()
        self._pages = []
        self._source = None
        self._cache.clear()
        self._index = 0
        self._rotation = 0
        self._scale = 1.0
        self._toast.hide()
        self._has_page_image = False
        self.label.clear()

    def go_to(self, index: int, to_bottom: bool = False, animate: bool = True):
        if not self._pages:
            return
        new = max(0, min(index, len(self._pages) - 1))
        running = self._flipper is not None and self._flipper.running
        if running:
            self._stop_flip()   # página pedida no meio de uma virada: termina a anterior e troca direto
        now = self._clock.elapsed()
        busy = running or now - self._last_nav < flipmath.MIN_GAP_MS   # tecla segurada / cliques rápidos: sem animação
        self._last_nav = now
        snapshot = None
        if animate and flipmath.should_animate(self._flip, self._index, new, self.isVisible(), busy,
                                               self._has_page_image):
            snapshot = self.viewport().grab()   # a página de antes, como está na tela
        direction = 1 if new > self._index else -1
        self._index = new
        self._show_page()
        bar = self.verticalScrollBar()
        bar.setValue(0)
        # o tamanho do conteúdo só é atualizado no próximo ciclo de eventos
        QTimer.singleShot(0, lambda: bar.setValue(bar.maximum() if to_bottom else 0))
        self.page_changed.emit(self._index, len(self._pages))
        if snapshot is not None:
            self._start_flip(snapshot, direction)

    # ---- virada de página em 3D
    def set_flip(self, enabled: bool, background=None):
        """Liga ou desliga a virada em 3D; `background` é a cor do fundo (aparece atrás da página que vira)."""
        self._flip = bool(enabled)
        if background is not None:
            self._flip_bg = QColor(background)
        if not self._flip:
            self._stop_flip()

    def _stop_flip(self):
        self._flip_gen += 1
        if self._flipper is not None:
            self._flipper.stop()

    def _start_flip(self, old_pixmap, direction: int):
        """Cobre a leitura com a página de antes e, assim que a nova está pronta na tela, anima a virada."""
        try:
            if self._flipper is None:
                from .flipview import FlipOverlay   # só carrega o código da animação quando a primeira virada acontece
                self._flipper = FlipOverlay(self.viewport())
            self._flip_gen += 1
            gen = self._flip_gen
            self._flipper.prepare(old_pixmap, direction, self._flip_bg)
            QTimer.singleShot(40, lambda: self._begin_flip(gen))   # dá tempo de a página nova ser montada
        except Exception:  # noqa: BLE001 - a animação é enfeite: se falhar, a página já trocou
            log.warning("Falha na virada de página; desligada.", exc_info=True)
            self._flip = False
            self._stop_flip()

    def _begin_flip(self, gen: int):
        if gen != self._flip_gen or self._flipper is None:
            return
        try:
            self._flipper.hide()   # a foto da página nova não pode sair com a tela da animação por cima
            new_pixmap = self.viewport().grab()
            self._flipper.show()
            self._flipper.begin(new_pixmap)
        except Exception:  # noqa: BLE001
            log.warning("Falha na virada de página; desligada.", exc_info=True)
            self._flip = False
            self._stop_flip()

    # ---- zoom e rotação (a interface chama estes métodos)
    def set_fit(self, fit: str, zoom: float | None = None):
        """Define o ajuste sem aviso nem sinal (usado ao restaurar as preferências)."""
        self._fit = fit
        if zoom is not None:
            self._zoom = zoom
        if self._pages:
            self._refresh()

    def _set_fit(self, fit: str, zoom: float | None = None):
        if not self._pages:
            return
        self.set_fit(fit, zoom)
        self._toast.show_text(viewmath.zoom_label(self._fit, self._scale))
        self.fit_changed.emit(self._fit, self._zoom)

    def fit_page(self):
        self._set_fit("page")

    def fit_width(self):
        self._set_fit("width")

    def actual_size(self):
        self._set_fit("actual")

    def toggle_fit(self):
        """Alterna entre página inteira e largura da janela."""
        self._set_fit("width" if self._fit == "page" else "page")

    def zoom_step(self, direction: int):
        if self._pages:
            self._set_fit("custom", viewmath.next_zoom(self._scale, direction))

    def rotate(self, delta: int):
        if not self._pages:
            return
        self._rotation = (self._rotation + delta) % 360
        self._refresh()
        self._toast.show_text(tr("view.rotation", deg=self._rotation))

    def scroll_screen(self, forward: bool):
        """Espaço / Page Down: rola uma tela; no fim da página, passa para a próxima."""
        if not self._pages:
            return
        bar = self.verticalScrollBar()
        action, amount = viewmath.space_action(bar.value(), bar.maximum(), self.viewport().height(), forward)
        if action == "scroll":
            bar.setValue(amount)
        elif forward and self._index < len(self._pages) - 1:
            self.go_to(self._index + 1)
        elif not forward and self._index > 0:
            self.go_to(self._index - 1, to_bottom=True)

    # ---- desenho
    def _refresh(self):
        """Redesenha a página atual mantendo, em proporção, a parte que estava à vista."""
        if not self._pages:
            return
        vbar, hbar = self.verticalScrollBar(), self.horizontalScrollBar()
        fv = viewmath.scroll_fraction(vbar.value(), vbar.maximum())
        fh = viewmath.scroll_fraction(hbar.value(), hbar.maximum())
        self._show_page()

        def restore():
            vbar.setValue(round(fv * vbar.maximum()))
            hbar.setValue(round(fh * hbar.maximum()))

        QTimer.singleShot(0, restore)

    def _show_page(self):
        if not self._pages:
            return
        dpr = self.devicePixelRatioF()
        view_w = max(100, self.viewport().width() - 8)
        view_h = max(100, self.viewport().height() - 8)
        reader = None
        full_image = None
        if self._source is not None:
            try:
                natural = self._source.natural_size(self._index)
            except Exception as exc:  # noqa: BLE001 - mostra o motivo na própria página
                self.label.setText(tr("view.err_open", err=exc))
                return
        else:
            reader = QImageReader(self._pages[self._index])
            size = reader.size()
            if size.isValid() and size.width() > 0 and size.height() > 0:
                natural = (float(size.width()), float(size.height()))
            else:  # formato que só informa o tamanho depois de decodificar
                full_image = reader.read()
                if full_image.isNull():
                    self.label.setText(tr("view.err_read", err=reader.errorString()))
                    return
                natural = (float(full_image.width()), float(full_image.height()))

        rw, rh = viewmath.rotated_size(natural[0], natural[1], self._rotation)
        scale = viewmath.fit_scale(self._fit, rw, rh, view_w, view_h, self._zoom)
        scale = viewmath.cap_scale(scale, rw, rh, dpr)
        self._scale = scale
        target = QSize(max(1, round(natural[0] * scale * dpr)), max(1, round(natural[1] * scale * dpr)))
        try:
            pixmap = self._page_pixmap(target, reader, full_image, dpr)
        except Exception as exc:  # noqa: BLE001
            self.label.setText(tr("view.err_draw", err=exc))
            return
        self.label.setPixmap(pixmap)
        self._has_page_image = True

    def _page_pixmap(self, target: QSize, reader, full_image, dpr: float) -> QPixmap:
        """Desenha a página atual no tamanho `target` (pixels físicos, antes de girar)."""
        key = (self._index, target.width(), self._rotation, self._cb)
        if self._source is not None:
            cached = self._cache.get(key)
            if cached is not None:
                return cached
            page = self._source.render(self._index, target.width())
            # QImage não é dono dos bytes: copy() garante que os pixels sobrevivam a `page`
            image = QImage(page.samples, page.width, page.height, page.stride, QImage.Format_RGB888).copy()
        elif full_image is not None:
            image = full_image.scaled(target, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        else:
            reader.setScaledSize(target)
            image = reader.read()
            if image.isNull():
                raise ValueError(reader.errorString())
        if self._rotation:
            image = image.transformed(QTransform().rotate(self._rotation), Qt.SmoothTransformation)
        image = self._filtered(image)
        pixmap = QPixmap.fromImage(image)
        pixmap.setDevicePixelRatio(dpr)
        if self._source is not None:
            self._cache[key] = pixmap
            while len(self._cache) > 4:  # guarda só as últimas páginas vistas
                self._cache.pop(next(iter(self._cache)))
        return pixmap

    # ---- filtro de daltonismo
    def set_color_filter(self, kind: str, strength=1.0):
        """Aplica (ou tira) o filtro de daltonismo nas páginas e redesenha a atual."""
        new = (kind if kind in colorblind.KINDS else "none", colorblind.normalize_strength(strength))
        if new == self._cb:
            return
        self._cb = new
        self._cache.clear()
        if self._pages:
            self._refresh()

    def _filtered(self, image: QImage) -> QImage:
        kind, strength = self._cb
        if not colorblind.is_active(kind, strength):
            return image
        try:
            from PIL import Image  # Pillow aplica a matriz de cores na imagem inteira de uma vez
        except ImportError:
            log.warning("Pillow não está instalado: o filtro de daltonismo não foi aplicado às páginas.")
            self._cb = ("none", 1.0)
            return image
        rgb = image.convertToFormat(QImage.Format_RGB888)
        width, height = rgb.width(), rgb.height()
        pil = Image.frombuffer("RGB", (width, height), bytes(rgb.constBits()), "raw", "RGB", rgb.bytesPerLine(), 1)
        out = colorblind.apply_pil(pil, kind, strength).tobytes()
        return QImage(out, width, height, width * 3, QImage.Format_RGB888).copy()

    # ---- eventos
    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._stop_flip()   # a animação foi feita no tamanho antigo
        if self._pages:
            self._resize_timer.start()

    def keyPressEvent(self, event):
        key = event.key()
        mods = event.modifiers()
        shift = bool(mods & Qt.ShiftModifier)
        if mods & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier):
            super().keyPressEvent(event)  # combinações com Ctrl/Alt são atalhos da janela
            return
        if key == Qt.Key_Space:
            self.scroll_screen(not shift)
        elif key == Qt.Key_PageDown:
            self.scroll_screen(True)
        elif key == Qt.Key_PageUp:
            self.scroll_screen(False)
        elif key in (Qt.Key_Right, Qt.Key_N):
            self.go_to(self._index + 1)
        elif key in (Qt.Key_Left, Qt.Key_P):
            self.go_to(self._index - 1)
        elif key == Qt.Key_Home:
            self.go_to(0)
        elif key == Qt.Key_End:
            self.go_to(len(self._pages) - 1)
        elif key == Qt.Key_R:
            self.rotate(-90 if shift else 90)
        elif key == Qt.Key_Z:
            self.toggle_fit()
        else:
            super().keyPressEvent(event)  # ↑ ↓ rolam a página

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.setFocus()
            self._drag = (event.position().toPoint(), self.horizontalScrollBar().value(),
                          self.verticalScrollBar().value())
            self.viewport().setCursor(Qt.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag is not None:
            start, hx, vy = self._drag
            delta = event.position().toPoint() - start
            self.horizontalScrollBar().setValue(hx - delta.x())
            self.verticalScrollBar().setValue(vy - delta.y())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._drag is not None and event.button() == Qt.LeftButton:
            self._drag = None
            self.viewport().setCursor(Qt.OpenHandCursor)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.ControlModifier:  # Ctrl + roda = zoom
            dy = event.angleDelta().y()
            if dy:
                self.zoom_step(1 if dy > 0 else -1)
            event.accept()
            return
        bar = self.verticalScrollBar()
        before = bar.value()
        dy = event.angleDelta().y()
        idle = self._clock.elapsed() - self._last_move > 250
        # só troca de página se já estava no limite e o usuário parou de rolar por um instante
        if dy < 0 and before >= bar.maximum() and idle and self._index < len(self._pages) - 1:
            self.go_to(self._index + 1)
            self._last_move = self._clock.elapsed()
            event.accept()
            return
        if dy > 0 and before <= bar.minimum() and idle and self._index > 0:
            self.go_to(self._index - 1, to_bottom=True)
            self._last_move = self._clock.elapsed()
            event.accept()
            return
        super().wheelEvent(event)
        if bar.value() != before:
            self._last_move = self._clock.elapsed()
