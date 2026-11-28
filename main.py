"""Point d'entrée : python main.py [dossier.efs | liasse.xlsx]"""
import os
import sys

from PySide6.QtWidgets import QApplication

from efs.model import APP_NAME
from efs.ui.common import apply_theme
from efs.ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("EFS")
    apply_theme(app)
    win = MainWindow()
    win.show()
    if len(sys.argv) > 1 and os.path.exists(sys.argv[1]):
        win.open_project(sys.argv[1])
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
