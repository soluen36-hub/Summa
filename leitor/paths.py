"""Onde ficam os arquivos do programa (sem Qt, testável): pasta do programa e, no PyInstaller, a dos dados."""
from __future__ import annotations

import sys
from pathlib import Path

from . import crashlog

ICON_REL = Path("assets") / "summa.ico"


def candidate_dirs(frozen: bool | None = None, executable: str | None = None,
                   module_file: str | None = None, meipass: str | None = None) -> list[Path]:
    """Pastas onde procurar arquivos de apoio (ex.: assets/fonts): a do programa (run.pyw ou .exe) e, no PyInstaller, a dos dados."""
    frozen = getattr(sys, "frozen", False) if frozen is None else frozen
    dirs = [crashlog.app_dir(frozen, executable, module_file)]
    meipass = meipass if meipass is not None else getattr(sys, "_MEIPASS", None)
    if frozen and meipass:
        dirs.append(Path(meipass))
    return dirs


def find_icon(dirs=None) -> Path | None:
    """O ícone do Summa (assets/summa.ico) na primeira pasta que o tiver; None se não existir."""
    for folder in (candidate_dirs() if dirs is None else dirs):
        candidate = Path(folder) / ICON_REL
        try:
            if candidate.is_file():
                return candidate
        except OSError:
            continue
    return None
