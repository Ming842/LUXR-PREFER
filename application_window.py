"""
LUXR-PREFER Main Application Window
"""
import json
import sys
from PyQt6 import QtWidgets, uic
from questionnaire_window import QuestionnaireWindow
from filer_window import FilerWindow


from config import (
    PROJECT_ROOT,
)

class MainAppWindow(QtWidgets.QMainWindow):
    """
    Main Window for the LUXR-PREFER Application.
    """
    def __init__(self, *args, **kwargs):
        super(MainAppWindow, self).__init__(*args, **kwargs)
        uic.loadUi(str(PROJECT_ROOT / "widgets" / "mainwindow.ui"), self)
        # self.filer_button.clicked.connect(self.open_filer)
        self.questionnaire_button.clicked.connect(self.open_questionnaire)
        self.filer_button.clicked.connect(self.open_filer)

    def open_questionnaire(self):
        self.questionnaire_window = QuestionnaireWindow()
        self.questionnaire_window.show()
        self.close()

    def open_filer(self):
        self.filer_window = FilerWindow()
        self.filer_window.show()
        self.close()

def main():
    app = QtWidgets.QApplication(sys.argv)
    window = MainAppWindow()
    window.show()
    app.exec()

if __name__ == "__main__":
    main()