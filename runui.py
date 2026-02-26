from PyQt6 import QtWidgets
import sys
from filer_window import FilerWindow

def main():
    app = QtWidgets.QApplication(sys.argv)
    window = FilerWindow()
    window.show()
    app.exec()


if __name__ == "__main__":
    main()