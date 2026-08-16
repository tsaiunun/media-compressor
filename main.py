"""Media Compressor entry point."""
from __future__ import annotations

import sys

from src.app import create_app
from src.gui.main_window import MainWindow


def main() -> None:
    app = create_app()
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()