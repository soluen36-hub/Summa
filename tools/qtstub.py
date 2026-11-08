"""Qt de mentira para testar a LÓGICA do app sem PySide6 (só desenvolvimento; não é distribuído).

Não desenha nada: simula só o suficiente (barras de rolagem, imagens, timers) para executar o código
de reading.py e window.py e achar erros de nome/atributo. Métodos públicos desconhecidos viram no-ops;
atributos privados (_algo) inexistentes levantam AttributeError, então erros de digitação aparecem.
"""
import sys
import types

_ENUM_VALUES = {"ControlModifier": 1, "ShiftModifier": 2, "AltModifier": 4, "MetaModifier": 8, "NoModifier": 0}


class _EnumMeta(type):
    _next = [0x10000]

    def __getattr__(cls, name):
        if name.startswith("__"):
            raise AttributeError(name)
        if name not in _ENUM_VALUES:
            _ENUM_VALUES[name] = _EnumMeta._next[0]
            _EnumMeta._next[0] += 1
        return _ENUM_VALUES[name]


class _Sig:
    def __init__(self):
        self.slots = []

    def connect(self, fn):
        self.slots.append(fn)

    def emit(self, *args):
        for fn in list(self.slots):
            fn(*args)


class Signal:
    def __init__(self, *types_):
        self.name = ""

    def __set_name__(self, owner, name):
        self.name = name

    def __get__(self, obj, objtype=None):
        if obj is None:
            return self
        return obj.__dict__.setdefault("_sig_" + self.name, _Sig())


class _Noop:
    """Chamável que aceita tudo e também faz de sinal (connect/emit)."""
    def __call__(self, *a, **k): return self
    def __bool__(self): return False
    def __iter__(self): return iter(())
    def connect(self, *a, **k): return None
    def emit(self, *a, **k): return None
    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return self


_NOOP = _Noop()


class Base(metaclass=_EnumMeta):
    def __init__(self, *a, **k):
        self._props = {}

    def setVisible(self, v): self._vis = bool(v)
    def show(self): self._vis = True
    def hide(self): self._vis = False
    def isVisible(self): return getattr(self, "_vis", True)
    def setText(self, t): self._text = t
    def text(self): return getattr(self, "_text", "")

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return _NOOP


def _qt_namespace():
    class Qt(metaclass=_EnumMeta):
        pass
    return Qt


Qt = _qt_namespace()


class QSize:
    def __init__(self, w=0, h=0):
        self._w, self._h = w, h

    def width(self): return self._w
    def height(self): return self._h
    def isValid(self): return self._w > 0 and self._h > 0


class QPoint:
    def __init__(self, x=0, y=0): self._x, self._y = x, y
    def x(self): return self._x
    def y(self): return self._y
    def __sub__(self, o): return QPoint(self._x - o._x, self._y - o._y)


IMAGE_SIZES: dict = {}


class QImage(metaclass=_EnumMeta):
    def __init__(self, *args):
        if len(args) == 5:
            _data, self._w, self._h, _stride, _fmt = args
        elif len(args) == 2:
            self._w, self._h = args
        else:
            self._w = self._h = 0

    def isNull(self): return self._w <= 0
    def width(self): return self._w
    def height(self): return self._h
    def copy(self): return QImage(self._w, self._h)
    def scaled(self, size, *a): return QImage(size.width(), size.height())

    def transformed(self, tr, *a):
        if tr.angle % 180 == 90:
            return QImage(self._h, self._w)
        return QImage(self._w, self._h)


class QTransform:
    def __init__(self): self.angle = 0
    def rotate(self, a): self.angle = a; return self


class QImageReader:
    def __init__(self, path=""):
        self._path = path
        self._scaled = None

    def size(self):
        w, h = IMAGE_SIZES.get(self._path, (1000, 1500))
        return QSize(w, h)

    def setScaledSize(self, size): self._scaled = size

    def read(self):
        if self._scaled is not None:
            return QImage(self._scaled.width(), self._scaled.height())
        w, h = IMAGE_SIZES.get(self._path, (1000, 1500))
        return QImage(w, h)

    def errorString(self): return "erro"


class QPixmap:
    def __init__(self, *a):
        self._w = self._h = 0
        self.dpr = 1.0

    @staticmethod
    def fromImage(img):
        p = QPixmap()
        p._w, p._h = img.width(), img.height()
        return p

    def isNull(self): return self._w <= 0
    def setDevicePixelRatio(self, d): self.dpr = d
    def logical(self): return self._w / self.dpr, self._h / self.dpr


class QTimer(Base):
    timeout = Signal()
    singleshot_log: list = []

    def start(self, *a): self._started = True
    def stop(self): self._started = False
    def isActive(self): return getattr(self, "_started", False)

    @staticmethod
    def singleShot(ms, fn):  # "próximo ciclo": executa na hora
        fn()


class QElapsedTimer:
    def __init__(self): self.t = 0
    def start(self): self.t = 0
    def elapsed(self):
        self.t += 1000
        return self.t


class Bar:
    valueChanged = _Sig()

    def __init__(self): self._v = 0; self._max = 0
    def value(self): return self._v
    def maximum(self): return self._max
    def minimum(self): return 0
    def setValue(self, v): self._v = max(0, min(self._max, int(v)))
    def setMaximum(self, m): self._max = max(0, int(m)); self._v = min(self._v, self._max)


class Viewport:
    def __init__(self, w=1000, h=800):
        self._w, self._h = w, h
        self.cursor = None

    def width(self): return self._w
    def height(self): return self._h
    def setCursor(self, c): self.cursor = c
    def setAutoFillBackground(self, v): pass
    def grab(self): return object()   # foto da área visível (usada na virada de página)


class QLabel(Base):
    def __init__(self, *a, **k):
        super().__init__()
        self.text = ""
        self.pixmap = None
        self.visible = False
        self.on_pixmap = None

    def setText(self, t): self.text = t; self.pixmap = None
    def setPixmap(self, p):
        self.pixmap = p
        if self.on_pixmap:
            self.on_pixmap(p)
    def clear(self): self.text = ""; self.pixmap = None
    def show(self): self.visible = True
    def hide(self): self.visible = False
    def isVisible(self): return self.visible


class QScrollArea(Base):
    def __init__(self, *a, **k):
        super().__init__()
        self._viewport = Viewport()
        self._vbar, self._hbar = Bar(), Bar()
        self._focused = False

    def viewport(self): return self._viewport
    def verticalScrollBar(self): return self._vbar
    def horizontalScrollBar(self): return self._hbar
    def devicePixelRatioF(self): return 1.0
    def setFocus(self): self._focused = True
    def setWidget(self, w):
        self._widget = w
        w.on_pixmap = self._content_changed

    def _content_changed(self, pm):
        w, h = pm.logical()
        self._hbar.setMaximum(w - self._viewport.width())
        self._vbar.setMaximum(h - self._viewport.height())

    def keyPressEvent(self, e): self._super_key = e.key()
    def mousePressEvent(self, e): pass
    def mouseMoveEvent(self, e): pass
    def mouseReleaseEvent(self, e): pass
    def wheelEvent(self, e): self._super_wheel = True
    def resizeEvent(self, e): pass


class QTextBrowser(Base):
    pass


class QFrame(Base):
    pass


class Event:
    def __init__(self, key=0, mods=0, button=0, pos=(0, 0), dy=0):
        self._k, self._m, self._b, self._p, self._dy = key, mods, button, pos, dy
        self.accepted = False

    def key(self): return self._k
    def modifiers(self): return self._m
    def button(self): return self._b
    def position(self):
        p = self._p
        return types.SimpleNamespace(toPoint=lambda: QPoint(*p))
    def angleDelta(self): return types.SimpleNamespace(y=lambda: self._dy)
    def accept(self): self.accepted = True


class QLocale:
    """Idioma do sistema simulado (os testes trocam `name_value`)."""
    name_value = "pt_BR"

    @staticmethod
    def system():
        return types.SimpleNamespace(name=lambda: QLocale.name_value)


def install():
    """Registra os módulos PySide6 falsos em sys.modules (chamar antes de importar `leitor`)."""
    def module(name, **attrs):
        m = types.ModuleType(name)
        m.__dict__.update(attrs)
        generic = {}

        def getattr_(n):
            if n.startswith("__"):
                raise AttributeError(n)
            return generic.setdefault(n, type(n, (Base,), {}))
        m.__getattr__ = getattr_
        sys.modules[name] = m
        return m

    pkg = types.ModuleType("PySide6")
    sys.modules["PySide6"] = pkg
    module("PySide6.QtCore", Qt=Qt, QSize=QSize, QPoint=QPoint, Signal=Signal, QTimer=QTimer, QElapsedTimer=QElapsedTimer, QLocale=QLocale)
    module("PySide6.QtGui", QImage=QImage, QImageReader=QImageReader, QPixmap=QPixmap, QTransform=QTransform)
    module("PySide6.QtWidgets", QLabel=QLabel, QScrollArea=QScrollArea, QTextBrowser=QTextBrowser, QFrame=QFrame)
    for n in ("QtCore", "QtGui", "QtWidgets"):
        setattr(pkg, n, sys.modules["PySide6." + n])
