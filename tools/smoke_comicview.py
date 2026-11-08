"""Executa a lógica do ComicView com Qt de mentira. Uso: python tools/smoke_comicview.py"""
import sys
sys.path.insert(0, "tools"); sys.path.insert(0, ".")
import qtstub as q
q.install()
from leitor import reading  # noqa: E402
from leitor.reading import ComicView  # noqa: E402

Qt, Event = q.Qt, q.Event
fails = []

def check(name, cond, extra=""):
    print(("ok   " if cond else "FALHA"), name, extra)
    if not cond:
        fails.append(name)

def logical(cv):
    return cv.label.pixmap.logical()

cv = ComicView("width", 1.0)
fits = []
cv.fit_changed.connect(lambda f, z: fits.append((f, round(z, 3))))
pages = ["p1.png", "p2.png", "p3.png"]
cv.set_pages(pages, 0)
w, h = logical(cv)
check("largura: ocupa a janela (992)", round(w) == 992 and round(h) == 1488, (w, h))
check("largura: página alta rola", cv.verticalScrollBar().maximum() == 1488 - 800)

cv.fit_page()
w, h = logical(cv)
check("página inteira: cabe na janela", round(h) == 792 and h <= 800, (w, h))
check("página inteira: sem rolagem", cv.verticalScrollBar().maximum() == 0)
check("aviso Zoom: Ajustar na Página", cv._toast.text == "Zoom: Ajustar na Página" and cv._toast.visible, cv._toast.text)
check("sinal fit_changed", fits and fits[-1][0] == "page", fits)

cv.zoom_step(+1)
check("zoom + vai ao degrau seguinte (64%)", cv._fit == "custom" and abs(cv._zoom - 0.64) < 1e-9, cv._zoom)
check("aviso Zoom: 64%", cv._toast.text == "Zoom: 64%", cv._toast.text)
cv.zoom_step(-1); cv.zoom_step(-1)
check("zoom − duas vezes", abs(cv._zoom - 0.5) < 1e-9 or cv._zoom < 0.64, cv._zoom)

cv.actual_size()
w, h = logical(cv)
check("tamanho real", (round(w), round(h)) == (1000, 1500), (w, h))
check("tamanho real: barra horizontal precisa (1000 > 1000?)", cv.horizontalScrollBar().maximum() == 0)
cv.zoom_step(+1)
w, h = logical(cv)
check("125% de 1000 px", round(w) == 1250, w)
check("rolagem horizontal aparece com zoom", cv.horizontalScrollBar().maximum() > 0)

cv.fit_width()
cv.rotate(90)
w, h = logical(cv)
check("girar 90: largura da janela com página deitada", round(w) == 992 and round(h) == round(992 * 1000 / 1500), (w, h))
check("aviso Rotação: 90°", cv._toast.text == "Rotação: 90°", cv._toast.text)
cv.rotate(-90); cv.rotate(-90)
check("girar -90 duas vezes = 270", cv._rotation == 270, cv._rotation)
cv.rotate(90)
check("360 volta a 0", cv._rotation == 0)

# teclado
cv.fit_width()
cv.go_to(0)
vb = cv.verticalScrollBar()
cv.keyPressEvent(Event(key=Qt.Key_Space))
check("Espaço rola uma tela", vb.value() > 0 and cv.index == 0, vb.value())
cv.keyPressEvent(Event(key=Qt.Key_Space))
check("Espaço no fim avança de página", cv.index == 1 and vb.value() == 0, (cv.index, vb.value()))
cv.keyPressEvent(Event(key=Qt.Key_Space, mods=Qt.ShiftModifier))
check("Shift+Espaço no topo volta mostrando o fim da página anterior", cv.index == 0 and vb.value() == vb.maximum(), (cv.index, vb.value(), vb.maximum()))
cv.keyPressEvent(Event(key=Qt.Key_N)); check("N = próxima", cv.index == 1)
cv.keyPressEvent(Event(key=Qt.Key_P)); check("P = anterior", cv.index == 0)
cv.keyPressEvent(Event(key=Qt.Key_End)); check("End = última", cv.index == 2)
cv.keyPressEvent(Event(key=Qt.Key_Space))
for _ in range(8):
    cv.keyPressEvent(Event(key=Qt.Key_Space))
check("Espaço na última página não volta ao topo nem estoura", cv.index == 2 and vb.value() == vb.maximum(), (cv.index, vb.value()))
cv.keyPressEvent(Event(key=Qt.Key_Home)); check("Home = primeira", cv.index == 0)
cv.keyPressEvent(Event(key=Qt.Key_Z)); check("Z alterna para página inteira", cv._fit == "page", cv._fit)
cv.keyPressEvent(Event(key=Qt.Key_Z)); check("Z alterna de volta para largura", cv._fit == "width", cv._fit)
cv.keyPressEvent(Event(key=Qt.Key_R)); check("R gira à direita", cv._rotation == 90)
cv.keyPressEvent(Event(key=Qt.Key_R, mods=Qt.ShiftModifier)); check("Shift+R gira à esquerda", cv._rotation == 0)
before = cv._rotation
cv.keyPressEvent(Event(key=Qt.Key_R, mods=Qt.ControlModifier)); check("Ctrl+R não é consumido", cv._rotation == before)
cv.keyPressEvent(Event(key=Qt.Key_Down)); check("seta ↓ vai para o comportamento padrão (rolar)", getattr(cv, "_super_key", None) == Qt.Key_Down)

# roda do mouse
cv.go_to(0)
cv.fit_width()
cv.wheelEvent(Event(mods=Qt.ControlModifier, dy=120))
check("Ctrl+roda para cima = mais zoom", cv._fit == "custom" and cv._zoom > 0.9, cv._zoom)
z = cv._zoom
cv.wheelEvent(Event(mods=Qt.ControlModifier, dy=-120))
check("Ctrl+roda para baixo = menos zoom", cv._zoom < z, (z, cv._zoom))

# arrastar
cv.set_fit("actual")
cv.zoom_step(+1)
cv.go_to(0)
hb = cv.horizontalScrollBar()
vb.setValue(100); hb.setValue(50)
cv.mousePressEvent(Event(button=Qt.LeftButton, pos=(300, 300)))
check("cursor vira mão fechada", cv.viewport().cursor == Qt.ClosedHandCursor)
cv.mouseMoveEvent(Event(pos=(280, 260)))
check("arrastar move a página", (hb.value(), vb.value()) == (70, 140), (hb.value(), vb.value()))
cv.mouseReleaseEvent(Event(button=Qt.LeftButton, pos=(280, 260)))
check("solta: mão aberta", cv.viewport().cursor == Qt.OpenHandCursor and cv._drag is None)

# redimensionar mantém a posição proporcional
cv.set_fit("custom", 2.0)
vb.setValue(vb.maximum() // 2)
frac = vb.value() / vb.maximum()
cv.viewport()._w, cv.viewport()._h = 1200, 900
cv._refresh()
check("redimensionar mantém a posição relativa", abs(vb.value() / max(1, vb.maximum()) - frac) < 0.02, (vb.value(), vb.maximum(), frac))

# PDF em imagem
class FakePdf:
    count = 5
    def __init__(self): self.rendered = []
    def natural_size(self, i): return (793.0, 1122.0)
    def render(self, i, w):
        self.rendered.append((i, w))
        h = round(w * 1122 / 793)
        return types.SimpleNamespace(width=w, height=h, stride=w * 3, samples=b"")
import types
src = FakePdf()
cv2 = ComicView("page", 1.0)
cv2.set_pdf(src, 2)
w, h = cv2.label.pixmap.logical()
check("PDF: página inteira", round(h) <= 792 and cv2.index == 2, (w, h))
n = len(src.rendered)
cv2._show_page()
check("PDF: mesma página e tamanho vem do cache", len(src.rendered) == n)
cv2.rotate(90)
check("PDF: girar redesenha (chave inclui rotação)", len(src.rendered) == n + 1)
cv2.go_to(3); cv2.go_to(4); cv2.go_to(0); cv2.go_to(1)
check("PDF: cache limitado a 4 páginas", len(cv2._cache) <= 4, len(cv2._cache))
cv2.clear()
check("clear: rotação zera e aviso some", cv2._rotation == 0 and not cv2._toast.visible)

# imagem inválida
q.IMAGE_SIZES["ruim.png"] = (0, 0)
cv3 = ComicView()
cv3.set_pages(["ruim.png"], 0)
check("imagem com tamanho desconhecido é lida inteira", cv3.label.pixmap is not None or "ler" in cv3.label.text)

# ---- virada de página em 3D (a animação em si é desenhada pelo Qt; aqui vale a decisão de quando virar)
fv = ComicView("width", 1.0)
started = []
fv._start_flip = lambda pix, direction: started.append(direction)
fv.set_pages(["p1.png", "p2.png", "p3.png", "p4.png"], 0)
check("virada: abrir o livro não vira página", started == [])
fv.go_to(1)
check("virada desligada (padrão do ComicView): troca direto", started == [])
fv.set_flip(True)
fv.go_to(2)
check("virada ligada: avançar uma página vira", started == [1], started)
fv.go_to(1)
check("virada ligada: voltar uma página vira ao contrário", started == [1, -1], started)
fv.go_to(3)
check("virada: salto de várias páginas troca direto", started == [1, -1], started)
fv.go_to(3)
check("virada: mesma página não vira", started == [1, -1])
fv.set_pages(["a.png", "b.png"], 1)
check("virada: trocar de livro não vira", started == [1, -1], started)
fv.set_flip(False)
fv.go_to(0)
check("virada desligada de novo: troca direto", started == [1, -1], started)
fv.clear()
fv.set_flip(True)
fv.go_to(1)
check("virada: sem páginas não faz nada", started == [1, -1])

print("\n%d falha(s)" % len(fails))
sys.exit(1 if fails else 0)
