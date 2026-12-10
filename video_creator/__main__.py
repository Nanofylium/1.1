"""Ponto de entrada: sem argumentos abre a janela; com argumentos usa a linha de comando."""

import os
import sys


def _attach_console() -> None:
    """O .exe é de janela (sem console). Quando chamado pelo cmd/PowerShell,
    reaproveita o console de quem chamou para mostrar o progresso."""
    if sys.platform == "win32":
        try:
            import ctypes

            if ctypes.windll.kernel32.AttachConsole(-1):  # ATTACH_PARENT_PROCESS
                sys.stdout = open("CONOUT$", "w", encoding="utf-8", errors="replace")
                sys.stderr = open("CONOUT$", "w", encoding="utf-8", errors="replace")
        except Exception:
            pass
    # Sem console nenhum (ex.: atalho), evita erro ao imprimir.
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w")


def main() -> int:
    if len(sys.argv) > 1:
        if getattr(sys, "frozen", False):
            _attach_console()
        from .cli import main as cli_main

        return cli_main()
    from .gui import main as gui_main

    return gui_main()


if __name__ == "__main__":
    sys.exit(main())
