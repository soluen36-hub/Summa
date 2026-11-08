"""Threads de segundo plano: carregamento de livros e geração de miniaturas.
"""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QSize, QThread, Signal
from PySide6.QtGui import QImage, QImageReader

from .constants import THUMB_W
from .covers import extract_cover_bytes
from .i18n import tr
from .loaders import LOADERS


class LoaderThread(QThread):
    loaded = Signal(object)  # LoadResult
    failed = Signal(str)

    def __init__(self, path: str, parent=None, pdf_mode: str = "auto"):
        super().__init__(parent)
        self.path = Path(path)
        self.pdf_mode = pdf_mode  # "pages" = PDF sempre como páginas em imagem

    def run(self):
        try:
            loader = LOADERS.get(self.path.suffix.lower())
            if loader is None:
                raise ValueError(tr("err.unsupported", ext=self.path.suffix))
            if self.path.suffix.lower() == ".pdf" and self.pdf_mode == "pages":
                result = loader(self.path, self.isInterruptionRequested, force_pages=True)
            else:
                result = loader(self.path, self.isInterruptionRequested)
            self.loaded.emit(result)
        except InterruptedError:
            return  # o app está fechando
        except Exception as exc:  # noqa: BLE001 - protótipo: mostra qualquer erro ao usuário
            self.failed.emit(f"{type(exc).__name__}: {exc}")


def make_thumbnail(data: bytes) -> QImage | None:
    """Decodifica já reduzido (leve para páginas enormes) e limita a altura de tiras muito longas."""
    buf = QBuffer()
    buf.setData(QByteArray(data))
    buf.open(QIODevice.ReadOnly)
    reader = QImageReader(buf)
    size = reader.size()
    if size.isValid() and size.width() > THUMB_W:
        reader.setScaledSize(QSize(THUMB_W, max(1, round(size.height() * THUMB_W / size.width()))))
    img = reader.read()
    if img.isNull():
        return None
    if img.height() > THUMB_W * 3:
        img = img.copy(0, 0, img.width(), THUMB_W * 3)
    return img.convertToFormat(QImage.Format_RGB32)


class CoverThread(QThread):
    """Gera as miniaturas de uma lista de livros, uma por vez, sem travar a tela."""
    ready = Signal(str, str)  # caminho do livro, caminho da miniatura ("" = sem capa)

    def __init__(self, jobs, cache_dir: str, parent=None):
        super().__init__(parent)
        self.jobs = jobs  # lista de (caminho, chave)
        self.cache_dir = Path(cache_dir)

    def run(self):
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            for path, _key in self.jobs:
                self.ready.emit(path, "")
            return
        for path, key in self.jobs:
            if self.isInterruptionRequested():
                return
            try:
                data = extract_cover_bytes(Path(path))
                thumb = make_thumbnail(data) if data else None
                if thumb is None:  # o livro não tem imagem de capa: não tenta de novo
                    (self.cache_dir / f"{key}.none").touch()
                    self.ready.emit(path, "")
                    continue
                tmp = self.cache_dir / f"{key}.tmp.jpg"
                dest = self.cache_dir / f"{key}.jpg"
                if not thumb.save(str(tmp), "JPEG", 85):
                    raise OSError("não foi possível salvar a miniatura")
                os.replace(tmp, dest)
                self.ready.emit(path, str(dest))
            except Exception:  # noqa: BLE001 - erro pontual: só deixa este livro sem capa
                self.ready.emit(path, "")
