"""Programas externos opcionais (LibreOffice, 7-Zip, DjVuLibre...), sem Qt.

Os formatos que o Python sozinho não abre (DOC, PPT, CHM, DJVU) usam um destes programas se estiver instalado.
`find_tool` procura no PATH e nos lugares padrão de cada sistema; `run` roda sem abrir janela de terminal no
Windows, com limite de tempo, e deixa o usuário cancelar a abertura (`should_stop`).
"""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

log = logging.getLogger(__name__)

_WIN_DIRS = {
    "soffice": [r"%ProgramFiles%\LibreOffice\program", r"%ProgramFiles(x86)%\LibreOffice\program"],
    "7z": [r"%ProgramFiles%\7-Zip", r"%ProgramFiles(x86)%\7-Zip"],
    "ddjvu": [r"%ProgramFiles%\DjVuLibre", r"%ProgramFiles(x86)%\DjVuLibre"],
}
_MAC_DIRS = {
    "soffice": ["/Applications/LibreOffice.app/Contents/MacOS"],
    "7z": ["/opt/homebrew/bin", "/usr/local/bin"],
    "ddjvu": ["/opt/homebrew/bin", "/usr/local/bin"],
}
_ALIASES = {"7z": ("7z", "7zz", "7za", "7zr"), "soffice": ("soffice", "libreoffice"), "ddjvu": ("ddjvu",), "caj2pdf": ("caj2pdf",),
            "antiword": ("antiword",), "catdoc": ("catdoc",), "extract_chmLib": ("extract_chmLib",)}

POLL_SECONDS = 0.1


def candidate_dirs(tool: str, platform: str | None = None, env=None) -> list[str]:
    """Pastas extras onde o programa costuma ficar (além do PATH)."""
    platform = platform or sys.platform
    env = os.environ if env is None else env
    if platform.startswith("win"):
        raw = _WIN_DIRS.get(tool, [])
    elif platform == "darwin":
        raw = _MAC_DIRS.get(tool, [])
    else:
        raw = []
    out = []
    for item in raw:
        for var, value in env.items():
            item = item.replace(f"%{var}%", value)
        if "%" not in item:
            out.append(item)
    return out


def find_tool(tool: str, platform: str | None = None, env=None) -> str | None:
    """Caminho do programa (`tool` é "soffice", "7z" ou "ddjvu"), ou None se não estiver instalado."""
    for name in _ALIASES.get(tool, (tool,)):
        found = shutil.which(name)
        if found:
            return found
        for folder in candidate_dirs(tool, platform, env):
            for suffix in ("", ".exe"):
                cand = Path(folder) / (name + suffix)
                if cand.is_file():
                    return str(cand)
    return None


def run(cmd: list[str], timeout: float = 180, should_stop=lambda: False) -> subprocess.CompletedProcess:
    """Roda o comando e espera. Levanta InterruptedError se o usuário cancelou, TimeoutError se demorou demais."""
    kwargs: dict = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE, "stdin": subprocess.DEVNULL}
    if sys.platform.startswith("win"):
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    log.info("Executando: %s", cmd[0])
    proc = subprocess.Popen(cmd, **kwargs)
    deadline = time.monotonic() + timeout
    try:
        while True:
            try:
                out, err = proc.communicate(timeout=POLL_SECONDS)
                break
            except subprocess.TimeoutExpired:
                if should_stop():
                    raise InterruptedError from None
                if time.monotonic() > deadline:
                    raise TimeoutError(cmd[0]) from None
    except BaseException:
        proc.kill()
        proc.communicate()
        raise
    return subprocess.CompletedProcess(cmd, proc.returncode, out, err)
