"""Windows: fecha a janela de terminal que o Windows abre ao iniciar um programa Python.

Só age quando o terminal foi aberto exclusivamente para este programa (duplo clique em um .py ou atalho
para python.exe). Se o programa foi iniciado de dentro de um terminal já aberto (PowerShell, cmd, VS Code),
o terminal tem outros programas ligados a ele e nada é fechado.
"""
from __future__ import annotations

import sys


APP_ID = "Summa.Leitor"


def set_app_id(app_id: str = APP_ID) -> bool:
    """Windows: separa o Summa do Python na barra de tarefas (senão aparece o ícone do Python). Nunca levanta erro."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        return ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id) == 0
    except Exception:  # noqa: BLE001
        return False


def should_detach(attached_processes: int) -> bool:
    """O terminal é só deste programa quando exatamente 1 processo está ligado a ele."""
    return attached_processes == 1


def detach_if_alone() -> bool:
    """Fecha o terminal próprio, se for o caso. Devolve True se fechou. Nunca levanta erro."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        pids = (ctypes.c_uint * 4)()
        count = kernel32.GetConsoleProcessList(pids, 4)  # 0 = sem terminal; >1 = terminal compartilhado
        if not should_detach(count):
            return False
        return bool(kernel32.FreeConsole())
    except Exception:  # noqa: BLE001 - se algo falhar, o terminal simplesmente continua aberto
        return False
