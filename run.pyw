#!/usr/bin/env python3
"""Inicia o Summa SEM janela de terminal (a extensão .pyw usa pythonw). Duplo clique ou atalho.

Erros ficam em erro_log.txt, na mesma pasta deste arquivo, e aparecem numa caixa de mensagem.
Para ver o terminal ao depurar: python run.pyw --console
"""
import sys

try:
    from leitor.app import main
except Exception:  # noqa: BLE001 - mostra o motivo mesmo sem terminal (ex.: PySide6 não instalado)
    from leitor.crashlog import report_startup_failure
    report_startup_failure()
    sys.exit(1)

if __name__ == "__main__":
    main()
