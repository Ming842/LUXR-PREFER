"""
File manager for the LUXR-PREFER application.
"""

from functools import partial
import os
import sys

from datetime import datetime
from pathlib import Path
import pandas as pd
import win32com.client


from PyQt6 import QtWidgets, uic, QtCore
from PyQt6.QtWidgets import QFileDialog, QMessageBox
from scripts.filer import FilerWorker, download_secure_excel
from scripts.answers_to_preference import process_video_scores


from config import (
    DATABASE_FOLDER,
    INPUT_FOLDER,
    PROJECT_ROOT,
    QUESTIONNAIRE_FILE_LINK,
    VR_LUXR_PATH
)

class FilerWindow(QtWidgets.QMainWindow):
    """
    Main Window for the LUXR-PREFER Application.
    """
    def __init__(self):
        super(FilerWindow, self).__init__()
        uic.loadUi(str(PROJECT_ROOT / "widgets" / "filer_window.ui"), self)

        self.progress = 0
        self.answer_file_path = str()
        self.vr_folder = None
        self.patient_id = None
        self.patient_data = None
        self.database_path = DATABASE_FOLDER
        self.vr_option_buttons = []
        self.video_preference = pd.Series(dtype=str)
        self.settings = QtCore.QSettings("LUXR-PREFER", "FilerWindowApp")

        self.confirm_pat_id_button.clicked.connect(self.send_pat_id)
        self.find_vr_button.clicked.connect(self.select_device)
        self.find_db_button.clicked.connect(self.select_database_folder)
        self.move_files_button.clicked.connect(self.move_files)
        self.refresh_forms_xlsx_button.clicked.connect(self.refresh_forms_xlsx)
        self.file_tree.init_file_tree_model()
        self.video_progress_frame.hide()

        #pre-check previously saved database path
        self.output_database.setText(str(self.database_path))
        self.output_database.setToolTip(str(self.database_path))
        self.output_database.horizontalScrollBar().setValue(1000000)
        self.progress += self.check_step_2.set_checked(True)
        self.update_progress()

    def refresh_forms_xlsx(self):
        """
        Refresh the forms.xlsx file by downloading the latest version.
        """
        try:
            output = download_secure_excel(QUESTIONNAIRE_FILE_LINK, filename="form_answers.xlsx")
            if not output:
                QMessageBox.critical(
                self,
                "Fout bij downloaden",
                "Er is een fout opgetreden bij het downloaden van het antwoord formulier\n\n"
                "Log in bij de pop-up van het inlogscherm en sluit deze daarna niet, dit gebeurt automatisch.\n\n"
                "Het verversen van de excel vergt verder internet verbinding en kan enkele seconden duren"
                )
                self.refresh_forms_xlsx_label.setText(
                "Microsoft form antwoord bestand is niet ververst")
            else:
                QMessageBox.information(
                    self,
                    "Succesvol gedownload",
                    "Antwoord formulier is succesvol gedownload naar de input map"
                )
                # lineedit text
                self.refresh_forms_xlsx_label.setText("Laatst bijgewerkt: "
                                                    f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        except Exception as e:
            QMessageBox.critical(
                self,
                "Fout bij downloaden",
                f"Er is een fout opgetreden bij het downloaden van het antwoord formulier\n{e}"
            )
            self.refresh_forms_xlsx_label.setText(
                "Microsoft form antwoord bestand is niet ververst")

    def update_filer_progress(self, current, total):
        """
        Update the progress display from the filer worker.
        """
        self.move_progress.setValue(int((current+1)/total*100))

    def print_message(self, type, message=""):
        """
        Print status messages from the filer worker.
        """
        match type:
            case 'error':
                print(f"Filer Error: {message}")
                self.output_log.insertPlainText(message)
                self.output_log.insertPlainText('\n')
                self.output_log.verticalScrollBar().setValue(
                    self.output_log.verticalScrollBar().maximum())
            case 'status':
                self.output_log.insertPlainText(message)
                self.output_log.insertPlainText('\n')
                self.output_log.verticalScrollBar().setValue(
                    self.output_log.verticalScrollBar().maximum())
                print(f"Filer Status: {message}")
            case 'started':
                print("Filer started.")
                self.output_log.insertPlainText('Filer gestart...\n')
                self.output_log.verticalScrollBar().setValue(
                    self.output_log.verticalScrollBar().maximum())

    def thread_complete(self, succes: bool):
        """
        Handle completion of the filer worker thread.
        """
        if succes:
            QMessageBox.information(
                    self,
                    "Bestanden verplaatst",
                    "Bestanden zijn succesvol verplaatst naar de VR bril."
                )
        else:
            pass
        self.filer_thread.quit()

    def move_files(self):
        """
        Function for moving files.
        """
        self.filer_thread = QtCore.QThread()
        self.filer = FilerWorker(self.vr_folder,
                            self.video_preference,
                            self.patient_id,
                            self.database_path)

        self.filer.progress.connect(self.update_filer_progress)
        self.filer.finished.connect(self.thread_complete)
        self.filer.video_state.connect(self.update_video_progress)
        self.filer_thread.started.connect(self.filer.run)
        self.filer.error.connect(partial(self.print_message, "error"))
        self.filer.status_message.connect(partial(self.print_message, "status"))

        self.filer.moveToThread(self.filer_thread)
        self.filer_thread.start()

    def update_video_progress(self, video_id, current, total, finished=False):
        """
        Update the video progress display based on current video being moved.
        """
        print(f"Video {video_id} progress: {current}/{total}, finished: {finished}")
        if finished:
            self.video_progress_frame.hide()
            self.video_name_label.setText("")
            self.video_progress.setValue(0)
            return
        else:
            self.video_progress_frame.show()
            self.video_name_label.setText(f"Bezig met verplaatsen video ID: {video_id}")
            self.video_progress.setValue(int((current / total) * 100))
    def update_progress(self):
        """
        Update the progress display based on completed steps.
        """
        self.step_progress.setValue(int(self.progress/4*100))
        if self.progress > 2:
            self.move_files_button.set_button_state(True)
            self.move_files_button.setToolTip("")
        else:
            self.move_files_button.set_button_state(False)
            self.move_files_button.setToolTip("Voltooi alle stappen om bestanden te verplaatsen.")

    def send_pat_id(self):
        """
        Save patient ID when enter button is clicked.
        Show popup if ID is not 4-10 digits.
        """
        # Get input and validate
        text = self.patient_id_input.text()

        if text == self.patient_id:
            QMessageBox.information(self, "Geen wijziging",
                                    f"Het ingevoerde Patient ID is hetzelfde als het huidige: "
                                    f"{self.patient_id}.")
            return  # No change

        is_valid = text.isdigit()

        if not is_valid:
            QMessageBox.warning(self, "Ongeldig Patient Identificator",
                                "Patient ID moet enkel nummers bevatten.")
            self.patient_id_input.clear()
            self.patient_id = None

            # Only subtract if previously valid (marked as checked)
            self.progress += self.check_step_1.set_checked(False)

        else:
            self.patient_id = text
            if self.find_answers():
                # Only add if not yet valid (marked as unchecked)
                self.progress += self.check_step_1.set_checked(True)
            else:
                self.patient_id = None
                self.progress += self.check_step_1.set_checked(False)

        self.update_progress()

    def find_answers(self):
        """
        Find the answer file path based on the patient ID and display it.
        """
        try:
            answers_data = pd.read_excel(INPUT_FOLDER / "form_answers.xlsx")
        except FileNotFoundError:
            QMessageBox.warning(self, "Bestand niet gevonden",
                                "form_answers.xlsx niet gevonden in de input map. " \
                                "\n Ververs bestand met de bovenstaande knop.")
            return False
        id_col_name = "Vul uw identificatie nummer in, gekregen van de onderzoeker."

        if answers_data[answers_data[id_col_name] == int(self.patient_id)].empty:
            QMessageBox.warning(self, "Patient ID niet gevonden",
                                f"Patient ID {self.patient_id} niet gevonden in form_answers.xlsx.")
            self.answer_file_path_display.setText('bestand niet gevonden')
            self.answer_file_path_display.setToolTip("")
            self.answer_file_path = None
            self.patient_data = None
            return False
        else:
            print(f"Patient ID {self.patient_id} gevonden in form_answers.xlsx.")
            self.answer_file_path_display.setText(f"Antwoordbestand voor Patient ID "
                                                  f"{self.patient_id} gevonden.")
            self.answer_file_path_display.setToolTip(f"Antwoordbestand voor Patient ID "
                                                     f"{self.patient_id} gevonden.")
            self.patient_data = answers_data[answers_data[id_col_name] == int(self.patient_id)]
            self.video_preference = process_video_scores(self.patient_data, self.database_path)

            print(f"Found preference list: \n{self.video_preference}")
            return True

    def check_device(self, device):
        """
        Check if the selected MTP device contains required folder structure.
        
        Args:
            device: Shell object representing the MTP device root
        """
        required_path = VR_LUXR_PATH

        try:
            current_folder = device.GetFolder
            path_parts = required_path.split('/')

            # Navigate through each level of the path
            for i, folder_name in enumerate(path_parts):
                found = False

                # Search for the folder at current level
                for item in current_folder.Items():
                    if item.IsFolder and item.Name == folder_name:
                        current_folder = item.GetFolder
                        found = True
                        print(f"Checking for folder: {current_folder.Title}")
                        break

                if not found:
                    # Construct the partial path that was successfully found
                    found_path = '/'.join(path_parts[:i]) if i > 0 else "root"
                    missing_path = '/'.join(path_parts[i:])

                    QMessageBox.warning(
                        self,
                        "Ontbrekende mappen",
                        f"De vereiste mappenstructuur ontbreekt:\n\n"
                        f"Gevonden tot: {found_path}\n"
                        f"Ontbrekend: {missing_path}\n\n"
                        f"Verwachte volledige pad:\n{required_path}\n\n"
                        f"Weet je zeker dat dit de juiste VR bril is?",
                    )
                    return False

            # Successfully navigated through all folders
            return True

        except Exception as e:
            QMessageBox.critical(
                self,
                "Fout bij controleren VR bril",
                f"Kon de mappenstructuur niet controleren:\n{str(e)}\n\n"
                f"Controleer of de VR bril correct is verbonden.",
            )
            return False

    def check_database_folder(self, folder_path):
        """
        Check if the selected database folder contains required structure.
        """
        required_items = ["videos.xlsx"]
        missing_items = []
        existing_names = [
            f for f in os.listdir(folder_path)
            if f.endswith('.xlsx') and os.path.isfile(os.path.join(folder_path, f))
        ]

        for item_name in required_items:
            if item_name not in existing_names:
                missing_items.append(item_name)

        if missing_items:
            QMessageBox.warning(
                None,
                "Ontbrekende items",
                f"De geselecteerde database map mist de volgende vereiste items: \n"
                f"{', '.join(missing_items)} \n\n"
                f"Weet je zeker dat dit de juiste database map is?",
            )
            return False
        return True

    def select_database_folder(self):
        """
        Open a dialog to select the database folder.
        """
        last_dir = self.settings.value("last_database_dir", str(DATABASE_FOLDER))

        folder_path = QFileDialog.getExistingDirectory(
            self,
            "Selecteer de database map",
            last_dir,
            QFileDialog.Option.ShowDirsOnly
        )
        if folder_path:
            is_valid = self.check_database_folder(folder_path)
            if is_valid:
                self.output_database.setText(folder_path)
                self.output_database.horizontalScrollBar().setValue(10000)
                self.output_database.setToolTip(folder_path)
                self.settings.setValue("last_database_dir", folder_path)
                self.database_path = Path(folder_path)
                self.progress += self.check_step_2.set_checked(True)
            else:
                self.output_database.setText("Ongeldige database map")
                self.output_database.setToolTip("")
                self.progress += self.check_step_2.set_checked(False)
        else:
            self.output_database.setText("Geen map geselecteerd")
            self.output_database.setToolTip("")
            self.progress += self.check_step_2.set_checked(False)
        self.update_progress()

    def select_device(self):
        """
        Open a dialog to select a folder and populate the file tree.
        """
        # access "This PC" (Namespace 17)
        shell = win32com.client.Dispatch("Shell.Application")
        computer = shell.NameSpace(17)

        # find the specific MTP device, eg "VR Bril"
        vr_goggle_obj = []
        for item in computer.Items():
            if "::{" in item.Path:  # MTP device paths contain "::{"
                vr_goggle_obj.append(item)
            else:
                continue

        if not vr_goggle_obj:
            QMessageBox.warning(
                self,
                "Geen VR Bril gevonden", "Geen VR bril gevonden.")
            self.file_tree.init_file_tree_model()
            self.output_vr_connection.setText("Geen VR bril gevonden")
            self.progress += self.check_step_3.set_checked(False)

        else:
            vr_names = [item.Name for item in vr_goggle_obj]

            # Create a custom dialog to select the VR headset
            self.vr_options_dialog = QtWidgets.QDialog(self)
            self.vr_options_dialog.setWindowTitle("Selecteer de juiste VR Bril")
            self.vr_options_layout = QtWidgets.QVBoxLayout(self.vr_options_dialog)

            # Add instructions
            if len(vr_names) == 1:
                self.vr_options_layout.addWidget(QtWidgets.QLabel(
                    "VR bril gevonden.\nSelecteer alstublieft de VR bril:"))
            else:
                self.vr_options_layout.addWidget(QtWidgets.QLabel(
                    "VR brillen gevonden.\nSelecteer alstublieft de juiste VR bril:"))

            # Create Radio Buttons for each headset
            for i, vr_name in enumerate(vr_names):
                button = QtWidgets.QRadioButton(vr_name)
                if i == 0: button.setChecked(True) # Select first one by default
                self.vr_option_buttons.append(button)
                self.vr_options_layout.addWidget(button)

            # Add OK/Cancel buttons
            button_box = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Cancel |
                                                    QtWidgets.QDialogButtonBox.StandardButton.Ok)

            # Connect the button signals to the dialog's accept/reject slots
            button_box.accepted.connect(self.vr_options_dialog.accept)
            button_box.rejected.connect(self.vr_options_dialog.reject)
            self.vr_options_layout.addWidget(button_box)

            # Show the dialog and wait for user response
            if self.vr_options_dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
                
                # Find which radio button is checked
                selected_vr_name = next((btn.text() for btn 
                                         in self.vr_option_buttons if btn.isChecked()), None)

                checked = self.check_device(next(item for item in vr_goggle_obj 
                                        if item.Name == selected_vr_name))
                if checked is False:
                    self.progress += self.check_step_3.set_checked(False)
                else:
                    if selected_vr_name:
                        # Retrieve the full object based on the name
                        selected_vr = next(item for item in vr_goggle_obj 
                                        if item.Name == selected_vr_name)

                        # Apply the selection
                        self.output_vr_connection.setText(selected_vr.Name)
                        self.vr_folder = selected_vr # Store the shell object
                        self.file_tree.populate(selected_vr) # Populate tree with shell object
                        self.progress += self.check_step_3.set_checked(True)

        self.update_progress()

def main():
    app = QtWidgets.QApplication(sys.argv)
    window = FilerWindow()
    window.show()
    app.exec()

if __name__ == "__main__":
    main()
