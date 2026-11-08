"""Atalho "Summa.lnk" com o ícone do Summa, criado ao lado do run.pyw (Windows).

Arquivos .py/.pyw não podem ter ícone próprio: o Windows mostra o da associação (Python). Já um atalho
(.lnk) pode. Por isso, na primeira execução o Summa cria `Summa.lnk` na pasta do programa, apontando para
`pythonw.exe run.pyw` com o ícone `assets/summa.ico` e sem terminal. O atalho guarda caminhos absolutos;
se a pasta for movida ou o Python mudar, ele é refeito na próxima abertura pelo run.pyw.
O mesmo atalho também é colocado na Área de Trabalho (a pasta real dela, mesmo quando o OneDrive a redireciona).
Nada aqui levanta erro: se não der para criar o atalho, o programa segue normalmente.
"""
from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
from pathlib import Path, PureWindowsPath

from . import crashlog

log = logging.getLogger(__name__)

LNK_NAME = "Summa.lnk"
LAUNCHER = "run.pyw"
ICON_REL = Path("assets") / "summa.ico"
STATE_NAME = "atalho.json"
CREATE_NO_WINDOW = 0x08000000

# Os valores chegam por variáveis de ambiente: caminhos com acento, espaço ou aspas não quebram o script.
PS_SCRIPT = (
    "$ErrorActionPreference='Stop';"
    "$w=New-Object -ComObject WScript.Shell;"
    "function New-SummaLnk($p){$s=$w.CreateShortcut($p);"
    "$s.TargetPath=$env:SUMMA_TARGET;$s.Arguments=$env:SUMMA_ARGS;$s.WorkingDirectory=$env:SUMMA_DIR;"
    "$s.IconLocation=$env:SUMMA_ICON+',0';$s.Description='Summa';$s.Save()};"
    "New-SummaLnk $env:SUMMA_LNK;"
    "try{$d=[Environment]::GetFolderPath('Desktop');"
    "if($d -and (Test-Path -LiteralPath $d)){New-SummaLnk (Join-Path $d 'Summa.lnk')}}catch{}"
)


def pythonw_for(executable: str) -> str:
    """pythonw.exe (sem terminal) ao lado do python.exe em uso; se já é o pythonw, ele mesmo."""
    path = PureWindowsPath(executable)  # entende "\\" e "/" em qualquer sistema (só o Windows usa o atalho)
    if path.name.lower() == "python.exe":
        return str(path.with_name("pythonw.exe"))
    return executable


def shortcut_spec(app_dir, executable: str | None = None) -> dict | None:
    """Dados do atalho, ou None se faltar o run.pyw ou o ícone."""
    app_dir = Path(app_dir)
    launcher, icon = app_dir / LAUNCHER, app_dir / ICON_REL
    if not launcher.is_file() or not icon.is_file():
        return None
    return {
        "lnk": str(app_dir / LNK_NAME),
        "target": pythonw_for(executable or sys.executable),
        "args": f'"{launcher}"',
        "dir": str(app_dir),
        "icon": str(icon),
        "desktop": True,   # também na Área de Trabalho (muda a assinatura: quem já tinha o atalho ganha o novo)
    }


def _signature(spec: dict) -> str:
    return json.dumps(spec, sort_keys=True, ensure_ascii=False)


def is_current(spec: dict, state_path: Path) -> bool:
    """O atalho já existe e foi criado com exatamente estes dados."""
    try:
        return Path(spec["lnk"]).is_file() and state_path.read_text(encoding="utf-8") == _signature(spec)
    except (OSError, ValueError):
        return False


def _run_powershell(spec: dict) -> subprocess.CompletedProcess:
    env = dict(os.environ, SUMMA_LNK=spec["lnk"], SUMMA_TARGET=spec["target"], SUMMA_ARGS=spec["args"],
               SUMMA_DIR=spec["dir"], SUMMA_ICON=spec["icon"])
    return subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
         "-WindowStyle", "Hidden", "-Command", PS_SCRIPT],
        env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=30,
        creationflags=CREATE_NO_WINDOW,
    )


def ensure_shortcut(app_dir=None, executable: str | None = None, platform: str | None = None,
                    state_path=None, frozen: bool | None = None, runner=_run_powershell) -> str:
    """Cria (ou refaz) o Summa.lnk. Devolve "created", "ok" (já estava certo), "skipped" ou "failed"."""
    try:
        if (platform or sys.platform) != "win32":
            return "skipped"
        if getattr(sys, "frozen", False) if frozen is None else frozen:
            return "skipped"  # o .exe compilado já tem o próprio ícone
        folder = Path(app_dir) if app_dir else crashlog.app_dir()
        spec = shortcut_spec(folder, executable)
        if spec is None or not crashlog.dir_writable(folder):
            return "skipped"
        state = Path(state_path) if state_path else crashlog.user_log_dir() / STATE_NAME
        if is_current(spec, state):
            return "ok"
        result = runner(spec)
        if getattr(result, "returncode", 1) != 0 or not Path(spec["lnk"]).is_file():
            err = (getattr(result, "stderr", b"") or b"").decode("utf-8", "replace").strip()[:300]
            log.warning("Não foi possível criar o atalho Summa.lnk (código %s) %s",
                        getattr(result, "returncode", "?"), err)
            return "failed"
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(_signature(spec), encoding="utf-8")
        log.info("Atalho %s criado.", spec["lnk"])
        return "created"
    except Exception:  # noqa: BLE001 - o atalho é um conforto: nunca pode derrubar o programa
        log.warning("Falha ao criar o atalho Summa.lnk", exc_info=True)
        return "failed"
