"""
Custom Widgets for the LUXR-PREFER Application.
"""

from PyQt6 import QtWidgets, uic, QtCore, QtGui
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QGraphicsScene, QGraphicsPixmapItem, QMessageBox
from PyQt6.QtCore import Qt, QTimer


from config import WIDGETS_FOLDER, VR_LUXR_PATH

class QuestionImageWidget(QtWidgets.QWidget):
    """
    A custom widget that displays an image and scales it 
    to fit the widget size while maintaining aspect ratio.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        uic.loadUi(str(WIDGETS_FOLDER / 'question_image_widget.ui'), self)

        self.scene = QGraphicsScene()
        self.graphicsView.setScene(self.scene)
        self.pixmap_item = QGraphicsPixmapItem()

    def set_image(self, image_path: str) -> None:
        """
        Sets the image to be displayed in the widget.
        """
        self.pixmap_item = QGraphicsPixmapItem(QPixmap(image_path))
        self.scene.addItem(self.pixmap_item)

    def fit_view(self) -> None:
        """
        scales the view to fit the pixmap while maintaining aspect ratio.
        """
        if not hasattr(self, 'pixmap_item'):
            raise AttributeError("QuestionImageWidget: image_path is not defined. " \
            "Please set an image using .set_image().")

        self.graphicsView.fitInView(
            self.pixmap_item, Qt.AspectRatioMode.KeepAspectRatio
        )

    def manual_fit_image(self) -> None:
        """
        One shot timer to fit the view if the event loop is idle.
        """
        QTimer.singleShot(0, self.fit_view)

    def resizeEvent(self, event) -> None:
        """
        Override resizeEvent to refit the view on widget resize.
        """
        super().resizeEvent(event)
        self.fit_view()

class QSwitchableButton(QtWidgets.QPushButton):
    """
    A QPushButton that can switch between enabled and disabled states
    with distinct visual styles.
    """
    hovered = QtCore.pyqtSignal(bool)  # True on enter, False on leave
    def __init__(self, *args, **kwargs):
        super(QSwitchableButton, self).__init__(*args, **kwargs)
        self.selected=False

    def set_button_state(self, enabled: bool) -> None:
        """
        Enable/disable a button and apply a visual style that clearly indicates disabled state.
        """

        self.setEnabled(enabled)
        if enabled:
            self.setStyleSheet(self.parent().styleSheet())
        else:
            self.setStyleSheet(
                """
                QPushButton {
                    background-color: #e9ecef;
                    color: #8a8f98;
                border: 1px solid #d0d5dc;
                font-weight: 600;
            }
            """
        )

    def set_selected(self, select: bool) -> None:
        """
        Set the button as selected or unselected with visual feedback.
        """
        if select:
            self.selected = True
            self.setStyleSheet(
                """
                QPushButton {
                    background-color: #87ceeb;
                    color: white;
                    border-style: inset;
                    font-weight: 600;
                }
                
                QPushButton:hover {
                    background-color: #084298;
                }
                """
            )
        else:
            self.selected = False
            self.setStyleSheet(self.parent().styleSheet())

    def enterEvent(self, event): # if mouse enters button area
        self.hovered.emit(True)
        super().enterEvent(event)

    def leaveEvent(self, event): # if mouse leaves button area
        self.hovered.emit(False)
        super().leaveEvent(event)

class EndPage(QtWidgets.QWidget):
    """
    A simple end screen widget to display a completion message.
    """
    previous_button_last_page_clicked = QtCore.pyqtSignal()
    finish_button_clicked = QtCore.pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        uic.loadUi(str(WIDGETS_FOLDER / 'end_screen.ui'), self)
        self.previous_button_last_page.clicked.connect(self.previous_button_last_page_clicked.emit)
        self.finish_button.clicked.connect(self.finish_button_clicked.emit)

class StartPage(QtWidgets.QWidget):
    """
    A simple start screen widget to display a welcome message.
    """
    enter_button_clicked = QtCore.pyqtSignal(str)
    def __init__(self, parent=None):
        super().__init__(parent)
        uic.loadUi(str(WIDGETS_FOLDER / 'start_screen.ui'), self)
        self.enter_button.clicked.connect(self.send_pat_id)

    def send_pat_id(self):
        """
        Emit signal with patient ID when enter button is clicked.
        Show popup if ID is not 4-10 digits. Emit signal with patient ID if valid.
        """
        patient_id = self.patient_id_input.text()
        if not (patient_id.isdigit() and 4 <= len(patient_id) <= 10):
            QMessageBox.warning(self,
                                "Ongeldig Patient ID",
                                "Patient ID moet enkel 4 tot 10 nummers bevatten.")
            self.patient_id_input.clear()
            return
        self.enter_button_clicked.emit(patient_id)

class QFileTree(QtWidgets.QTreeView):
    """
    A custom QTreeView to display a file system model with specific settings.
    """
    def __init__(self, parent=None):
        super().__init__(parent)

    def init_file_tree_model(self):
        """
        Initialize the file system model for the file tree view.
        """

        self.model = QtGui.QStandardItemModel(self)

        self.setModel(self.model)

        self.model.setHorizontalHeaderLabels(['Name', 'Type'])
        #remove size column
        self.setColumnWidth(0, 300)  # Set width for 'Name' column
        self.setColumnWidth(1, 100)  # Set width for 'Type' column
        self.expanded.connect(self.on_item_expanded)

    def populate(self, folder):
        """
        Populate the file tree with a directory structure.
        """
        self.model.removeRows(0, self.model.rowCount()) # Clear previous data

        # Case 1: MTP Device (COM Object)
        print(f"VR Found: {folder.Name}")
        folder_root = folder.GetFolder
        internal_folder = folder_root.ParseName(VR_LUXR_PATH)
        try:
            self._populate_mtp(internal_folder.GetFolder, self.model.invisibleRootItem())
        except AttributeError:
            internal_folder = folder_root.ParseName("Internal storage")
            self._populate_mtp(internal_folder.GetFolder, self.model.invisibleRootItem())
        #set column widths
        self.setColumnWidth(0, int(self.width() * 0.7)) # name
        self.setColumnWidth(1, int(self.width() * 0.3)) # type

    def _populate_mtp(self, shell_folder, parent_item):
        """Populate only the immediate children of the given folder."""
        try:
            # Iterate over items in this folder
            for item in shell_folder.Items():
                if not item.IsFolder:
                    continue

                name_item = QtGui.QStandardItem(item.Name)
                type_item = QtGui.QStandardItem(item.Type)

                # Store the actual Shell Item in the data so we can use it later
                name_item.setData(item, QtCore.Qt.ItemDataRole.UserRole + 1)

                # Add a "Dummy" child so the tree shows an expansion arrow
                # We will remove this dummy when the user actually clicks expand
                name_item.appendRow(QtGui.QStandardItem("Loading..."))

                parent_item.appendRow([name_item, type_item])

        except Exception as e:
            print(f"Error reading MTP folder: {e}")

    def on_item_expanded(self, index):
        """Called when a user expands a node in the tree."""
        # Convert proxy index to source model item if you use sorting (optional but good practice)
        item = self.model.itemFromIndex(index)

        # Check if this item has the "Loading..." dummy
        if item.rowCount() == 1 and item.child(0).text() == "Loading...":
            print(f"Expanding: {item.text()}")

            # 1. Remove the dummy row
            item.removeRow(0)

            # 2. Retrieve the stored Shell Object
            shell_item = item.data(QtCore.Qt.ItemDataRole.UserRole + 1)

            # 3. Load the actual children (Depth = 1 level deeper)
            if shell_item and shell_item.IsFolder:
                self._populate_mtp(shell_item.GetFolder, item)
        else:
            print(f"Already expanded: {item.text()}")
class QSwitchableCheckBox(QtWidgets.QCheckBox):
    """
    A QCheckBox that can output state changes.
    """
    def __init__(self, *args, **kwargs):
        super(QSwitchableCheckBox, self).__init__(*args, **kwargs)
        self.setEnabled(False)

    def set_checked(self, checked: bool) -> int:
        """
        Enable/disable a checkbox and apply a visual style that clearly indicates disabled state.
        Returns:
            int: 1 if checked state changed to True,
                 -1 if changed to False,
                  0 if no change.
        """
        was_checked = self.isChecked()
        if checked and not was_checked:
            self.setChecked(True)
            return 1
        elif (not checked) and was_checked:
            self.setChecked(False)
            return -1
        return 0
