"""Script de entrada usado pelo PyInstaller e para rodar sem instalar."""

import sys

from video_creator.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
