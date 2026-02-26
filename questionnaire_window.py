"""
LUXR-PREFER Main Application Window
"""
import json
import sys
import os 

from PyQt6 import QtWidgets, uic
from scripts.custom_widgets import QuestionImageWidget, StartPage, EndPage
from config import (
    QUESTIONS_FILE,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
    APP_NAME,
    FULL_SCREEN,
    PROJECT_ROOT,
    OUTPUT_FOLDER,
    ANSWERS_FILE,
)


class QuestionnaireWindow(QtWidgets.QMainWindow):
    """
    Main Window for the LUXR-PREFER Application.
    """
    def __init__(self, *args, **kwargs):
        super(QuestionnaireWindow, self).__init__(*args, **kwargs)
        uic.loadUi(str(PROJECT_ROOT / "widgets" / "questionnaire.ui"), self)
        self.questions = self.load_questions()
        self.answers = self.questions
        self.build_answers()
        self.build_pages()
        self.window().setWindowTitle(APP_NAME)
        self.window().resize(WINDOW_WIDTH, WINDOW_HEIGHT)
        if FULL_SCREEN:
            self.window().showFullScreen()
        self.on_question_page_changed()
        self.question_idx = 0
        self.negative_button.clicked.connect(self.negative_button_press)
        self.positive_button.clicked.connect(self.positive_button_press)
        self.previous_button.clicked.connect(self.previous_page)
        self.negative_button.hovered.connect(self.on_button_hover)
        self.positive_button.hovered.connect(self.on_button_hover)
        self.questionPages.currentChanged.connect(self.on_question_page_changed)
        self.answer_file_name = None

    def load_questions(self):
        """
        Load questions from the JSON file.
        """
        with open(QUESTIONS_FILE, "r", encoding="utf-8") as file:
            questions = json.load(file)
            return questions

    def calculate_preference(self):
        """
        Calculate preference based on answers.
        """
        #TODO: implement preference logic

        # PLACEHOLDER
        self.answers['preference'] = {"preference_1": "voortuin",
                                      "preference_2": "fiets",
                                      "preference_3": "straat",
                                      "preference_4": "park"                                
                                      }
        # END PLACEHOLDER

    def save_answers(self, end: bool = False):
        """
        Save answers to the JSON file.
        """
        OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)
        filename = (f"{ANSWERS_FILE}_temp_{self.patient_id}.json"
                    if not end else f"{ANSWERS_FILE}_{self.patient_id}.json")
        if self.answer_file_name is None:
            #check if file exists
            self.answer_file_name = filename

        elif self.answer_file_name != filename:
            #delete old file if patient id changed
            old_file_name = self.answer_file_name
            self.answer_file_name = filename
            try:
                os.remove(old_file_name)
            except FileNotFoundError:
                print(f"File {old_file_name} not found for deletion.")
                pass

        with open(filename, "w", encoding="utf-8") as file:
            json.dump(self.answers, file, indent=4)
        
    def build_answers(self):
        """
        Load existing answers from the JSON file.
        """
        # Add answer key for each question
        for answers in self.answers['questions']:
            answers['answer'] = -1

        # self.save_answers()

    def build_pages(self):
        """
        Build question widgets and add them to the stacked widget "questionPages".
        """
        self.start_page = StartPage()
        self.questionPages.addWidget(self.start_page)
        self.start_page.enter_button_clicked.connect(self.handle_patient_id_entered)
        for question in self.questions['questions']:
            if question['type'] == 'image':
                question_widget = QuestionImageWidget()
                image_path = PROJECT_ROOT / question['path']
                question_widget.set_image(str(image_path))
                question_widget.manual_fit_image()
            else:
                question_widget = QtWidgets.QWidget()
            self.questionPages.addWidget(question_widget)

        # Add the end page
        end_page = EndPage()
        end_page.previous_button_last_page_clicked.connect(self.previous_page)
        end_page.finish_button_clicked.connect(self.save_final_answers)
        end_page.finish_button_clicked.connect(self.close)
        self.questionPages.addWidget(end_page)

        self.question_count = self.questionPages.count()
        self.progressBar.setValue(int((1/self.question_count) * 100))

    def handle_patient_id_entered(self, patient_id):
        """
        Slot to handle patient ID received from StartPage.
        """
        self.patient_id = patient_id
        self.answers['identifier']['patient_id'] = patient_id
        self.enter_button_clicked()

    def on_question_page_changed(self):
        """
        Handler for when the questionPages index changes.
        
        Args:
            index (int): The new current index of questionPages.
        """
        current = self.questionPages.currentIndex()
        self.update_progressbar(current)
        is_last_page = current == self.question_count - 1
        is_first_page = current == 0

        if is_first_page:
            self.button_frame.hide()
            self.previous_button.hide()
            self.patient_id_frame.hide()
        elif is_last_page:
            self.last_page_reached()
            self.patient_id_frame.hide()
        else:
            self.update_selection(current)
            self.previous_button.set_button_state(current != 0)
            self.button_frame.show()
            self.previous_button.show()
            self.patient_id_frame.show()

        # Call manual_fit_image if the current widget has that method
        if hasattr(self.questionPages.currentWidget(), 'manual_fit_image'):
            self.questionPages.currentWidget().manual_fit_image()

    def last_page_reached(self):
        """
        Handler for when the last page is reached.
        """
        self.button_frame.hide()
        self.previous_button.hide()

        print("Last page reached")

    def enable_buttons(self):
        """
        Enable the navigation buttons.
        """
        self.negative_button.set_button_state(True)
        self.positive_button.set_button_state(True)

    def disable_buttons(self):
        """
        Disable the navigation buttons.
        """
        self.negative_button.set_button_state(False)
        self.positive_button.set_button_state(False)

    def previous_page(self):
        """
        Navigate to the previous page in the stacked widget.
        """
        current = self.questionPages.currentIndex()
        if current - 1 >= 0:
            self.enable_buttons()
            self.questionPages.setCurrentIndex((current - 1))

    def next_page(self):
        """
        Navigate to the next page in the stacked widget.
        """
        current = self.questionPages.currentIndex()
        if current + 1 < self.question_count:
            self.enable_buttons()
            self.questionPages.setCurrentIndex((current + 1))
        else:
            self.disable_buttons()
            self.last_page_reached()

        # Call manual_fit_image if the current widget has that method
        if hasattr(self.questionPages.currentWidget(), 'manual_fit_image'):
            self.questionPages.currentWidget().manual_fit_image()

    def negative_button_press(self):
        """
        Handler for negative button press.
        """
        print("Negative button clicked")
        current = self.questionPages.currentIndex()
        if current == self.question_count - 1:
            # Last page, no selection to update
            return
        self.answers['questions'][current-1]['answer'] = 0
        self.save_answers()
        self.next_page()

    def positive_button_press(self):
        """
        Handler for positive button press.
        """
        print("Positive button clicked")
        current = self.questionPages.currentIndex()
        if current == self.question_count - 1:
            # Last page, no selection to update
            return

        self.answers['questions'][current-1]['answer'] = 1
        self.save_answers()
        self.next_page()

    def update_selection(self, current: int = 0):
        """
        Update button selection based on current answer.
        """
        if self.answers['questions'][current-1]['answer'] == 0:
            self.negative_button.set_selected(True)
            self.positive_button.set_selected(False)

        elif self.answers['questions'][current-1]['answer'] == 1:
            self.negative_button.set_selected(False)
            self.positive_button.set_selected(True)
        else:
            self.negative_button.set_selected(False)
            self.positive_button.set_selected(False)

    def update_progressbar(self, current: int = 0):
        """
        Update the progress bar based on the current question index.
        """
        progress = int(((current + 1) / self.question_count) * 100)
        self.progressBar.setValue(progress)

    def on_button_hover(self, is_hovered: bool):
        """
        Handle button hover effects to update the appearance of the unselected button.
        """
        sender = self.sender()
        other_button = self.positive_button if (
            sender == self.negative_button) else self.negative_button

        if not other_button.selected:
            return

        if is_hovered:
            other_button.setStyleSheet(other_button.parent().styleSheet())
        else:
            other_button.set_selected(True)

    def enter_button_clicked(self):
        """
        Handler for enter button click on the start page.
        """
        # Keep original font (point size and family) while updating text
        original_font = self.patient_id_label.styleSheet()
        self.patient_id_label.setText(f'PatientID: {getattr(self, "patient_id", "")}')
        self.patient_id_label.setStyleSheet(original_font)
        self.save_answers()

        self.next_page()

    def save_final_answers(self):
        """
        Save final answers and calculate preference.
        """
        self.calculate_preference()
        self.save_answers(end=True)

    def closeEvent(self, event):
        """
        Override close event to ensure answers are saved before closing.
        """
        if self.answer_file_name:
            if "_temp_" in self.answer_file_name:
                try:
                    os.remove(self.answer_file_name)
                except FileNotFoundError:
                    print(f"File {self.answer_file_name} not found for deletion.")
                    pass

        from application_window import MainAppWindow
        self.main_app_window = MainAppWindow()
        self.main_app_window.show()

        event.accept()
        self.close()

def main():
    app = QtWidgets.QApplication(sys.argv)
    window = QuestionnaireWindow()
    window.show()
    app.exec()

if __name__ == "__main__":
    main()
