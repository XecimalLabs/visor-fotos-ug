"""
Fotos de Windows 11 - Punto de Entrada Principal.
Lanza la aplicación con aceleración de renderizado y soporte High-DPI.
"""

import sys
import os

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt

from app import __app_name__, __author__, __version__
from app.main_window import MainWindow

def main():
    # Habilitar soporte para pantallas de alta densidad de píxeles (High DPI)
    if hasattr(Qt.HighDpiScaleFactorRoundingPolicy, "PassThrough"):
        QApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )

    app = QApplication(sys.argv)
    app.setApplicationName(__app_name__)
    app.setApplicationVersion(__version__)
    app.setOrganizationName(__author__)

    # Si se pasa una ruta como argumento de línea de comandos (ej: clic derecho "Abrir con...")
    initial_path = None
    if len(sys.argv) > 1:
        arg_path = sys.argv[1]
        if os.path.exists(arg_path):
            initial_path = arg_path

    window = MainWindow(initial_path=initial_path)
    window.show()

    sys.exit(app.exec())

if __name__ == "__main__":
    main()
