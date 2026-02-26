"""
Filer class that moves files from the database to the VR folder based on user preferences.
"""

import json
import os
import time
import requests
import pandas as pd

from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait

from config import (INPUT_FOLDER,
                    RESOURCE_BASE,
                    VIDEO_DELAY, 
                    RESOURCE_ROOT,
                    MAX_SIZE)
class FilerWorker(QObject):
    """
    Worker class to handle file operations in a separate thread.
    Inherits from QObject to support signals/slots and moveToThread.
    """
    # Signals to communicate back to the main thread
    finished = pyqtSignal(bool)      # Success flag
    progress = pyqtSignal(int, int)  # (current_video_index, total_videos)
    status_message = pyqtSignal(str) # For non-critical updates
    error = pyqtSignal(str)          # For critical errors
    # (video_name, copied_size, total_size, finished)
    video_state = pyqtSignal(str, 'qint64', 'qint64', bool)

    def __init__(self,
                 vr_folder_path : str,
                 video_preference: pd.Series,
                 patient_id : str,
                 database_folder: str,
                 file_structure=None):

        super().__init__()

        self.vr_folder = vr_folder_path
        self.video_preference = video_preference
        self.patient_id = patient_id
        self.database_folder = database_folder
        self.n_videos = 0
        self.n_playlists = 0
        self.file_structure = file_structure if file_structure else None

    def load_file_structure(self):
        """Helper to ensure file structure is loaded."""
        if not self.file_structure:
            try:
                with open(RESOURCE_ROOT / 'file_structure.json', 'r', encoding='utf-8') as file:
                    self.file_structure = json.load(file)
            except Exception as e:
                self.error.emit(f"Kon bestandstructuur niet laden: {e}")
                self.finished.emit(False)
                return False
        return True

    def move_video(self, video_id, source_path, destination_path):
        """
        Move a folder from source to destination, tracking TOTAL progress 
        across all files in the folder.
        """
        try:
            self.status_message.emit(f"Verwerken: {video_id}")

            # 1. Calculate Total Size of the source folder
            total_folder_size = 0
            for root, _, files in os.walk(source_path):
                for f in files:
                    total_folder_size += os.path.getsize(os.path.join(root, f))

            if total_folder_size == 0:
                # Still create the directory structure so it's not "missing"
                os.makedirs(destination_path, exist_ok=True)
                # Copy empty subfolders if needed
                for root, _, _ in os.walk(source_path):
                    rel_path = os.path.relpath(root, source_path)
                    os.makedirs(os.path.join(destination_path, rel_path), exist_ok=True)

                # Emit instant completion signals
                self.video_state.emit(video_id, 100, 100, True) # 100/100 (Done)
                self.status_message.emit("Map was leeg maar is verwerkt")
                return

            # Initialize global counter for this transfer
            cumulative_copied = 0

            # Emit start signal (0%)
            self.video_state.emit(video_id, 0, total_folder_size, False)

            # 2. Ensure Destination Root Exists
            os.makedirs(destination_path, exist_ok=True)

            # 3. Walk through and copy
            for root, _, files in os.walk(source_path):
                # Replicate folder structure
                rel_path = os.path.relpath(root, source_path)
                dest_root = os.path.join(destination_path, rel_path)
                os.makedirs(dest_root, exist_ok=True)

                for file in files:
                    src_file = os.path.join(root, file)
                    dst_file = os.path.join(dest_root, file)
                    if os.path.exists(dst_file):
                        # Skip existing files
                        file_size = os.path.getsize(src_file)
                        cumulative_copied += file_size
                        self.status_message.emit(f"Bestand bestaat al, overslaan: {file}")
                        self.video_state.emit(video_id, cumulative_copied, total_folder_size, False)
                        continue
                    # Copy file and update the GLOBAL counter
                    cumulative_copied = self._copy_file_chunked(
                        video_id,
                        src_file,
                        dst_file,
                        cumulative_copied,
                        total_folder_size
                    )

            # 4. Final Success Signal (100%)
            self.video_state.emit(video_id, total_folder_size, total_folder_size, True)

        except Exception as e:
            self.error.emit(f"Fout bij verplaatsen folder {source_path}: {str(e)}")

    def _copy_file_chunked(self, video_id, source, destination, current_global_copied, total_folder_size):
        """
        Helper to copy a single file while updating global folder progress.
        Returns the new cumulative bytes copied.
        """
        try:
            chunk_size = 5 * 1024 * 1024  # 5 MB chunks

            # only update progress every 100MB
            update_interval = 100 * 1024 * 1024
            last_signal_emitted_at = current_global_copied

            with open(source, 'rb') as src, open(destination, 'wb') as dst:
                while True:
                    chunk = src.read(chunk_size)
                    if not chunk:
                        break
                    dst.write(chunk)

                    # Update local variable
                    current_global_copied += len(chunk)

                    # Check if we should emit update
                    if (current_global_copied - last_signal_emitted_at) >= update_interval:
                        self.video_state.emit(video_id, current_global_copied, total_folder_size, False)
                        last_signal_emitted_at = current_global_copied

            return current_global_copied

        except Exception as e:
            self.error.emit(f"Fout in bestand {os.path.basename(source)}: {str(e)}")

    @pyqtSlot()
    def run(self):
        """
        Main slot to run the build process. Connect this to thread.started.
        """
        print("FilerWorker started.")

        self.video_preference = self.set_size_limit()
        # Validate all required parameters
        validations = [
            (not self.load_file_structure(), "Geen bestandstructuur opgegeven."),
            (self.video_preference is None or self.video_preference.empty, "Geen video voorkeuren opgegeven."),
            (self.patient_id is None, "Geen patient ID opgegeven."),
            (not self.database_folder or not os.path.exists(self.database_folder), "Ongeldige database map."),
        ]
        
        for condition, error_msg in validations:
            if condition:
                self.error.emit(error_msg)
                self.finished.emit(False)
                return
        # self.video_preference = self.set_size_limit()
        try:
            self.n_videos = len(self.video_preference) + 1  # including Video 0
            preset_path = os.path.join(RESOURCE_BASE, self.patient_id)
            os.makedirs(preset_path, exist_ok=True)

            # Start recursive build
            self._build_preference_recursive(self.file_structure, preset_path, self.n_playlists)

            self.finished.emit(True)

        except Exception as e:
            self.error.emit(f"Onbekende Error: {str(e)}")
            self.finished.emit(False)

    def set_size_limit(self):
        """
        Limit total size of selected videos to 1000MB by trimming preferences.
        """
        preferences = self.video_preference.copy().index.tolist()
        cumulative_size = 0
        for video_id in preferences:
            total_folder_size = 0
            source_path = os.path.join(self.database_folder, str(video_id))
            for root, _, files in os.walk(source_path):
                for f in files:
                    total_folder_size += (os.path.getsize(os.path.join(root, f)))/1024/1024 # in MB
            cumulative_size += total_folder_size
            videos_to_keep = preferences.index(video_id) + 1
            if cumulative_size >= MAX_SIZE:  # 1000MB limit
                self.status_message.emit(f"Size limit reached. Keeping top {videos_to_keep-1} videos.\n"
                    f"Cumulative size: {cumulative_size} MB\n"
                    f"Last video name and size: {video_id} and {round(total_folder_size, 1)} MB")
                return self.video_preference[:videos_to_keep-1]
        return self.video_preference

    def _build_preference_recursive(self, children, current_path, n_playlists):
        """Recursive helper function."""
        for child_key, child_val in children.items():
            child_type = child_val['type']

            match child_type:
                case 'folder':
                    if child_key == 'Video X':
                        for i in range(1, self.n_videos):
                            # 1. Create Destination Folder
                            video_dest_folder = os.path.join(current_path, f'Video {i}')
                            os.makedirs(video_dest_folder, exist_ok=True)

                            # 2. Identify Source
                            # Assuming video_preference has an index that corresponds to folder names
                            video_id = str(self.video_preference.index[i-1])
                            source_video_path = os.path.join(self.database_folder, video_id)

                            # 3. Move (Copy) Files
                            self.move_video(video_id, source_video_path, video_dest_folder)

                            # 4. Emit Progress
                            self.progress.emit(i, self.n_videos)
                            self.status_message.emit(f"Verwerkt {video_id}")
                        continue

                    # Standard recursion for other folders
                    new_path = os.path.join(current_path, child_key)
                    os.makedirs(new_path, exist_ok=True)
                    self._build_preference_recursive(child_val['children'], new_path, n_playlists)

                case 'csv':
                    self._write_file(current_path, child_key, "")
                case 'pat_id':
                    self._write_file(current_path, child_key, self.patient_id)
                case 'playlist_length':
                    self._write_file(current_path, child_key, str(n_playlists))
                case 'video_delay':
                    self._write_file(current_path, child_key, str(VIDEO_DELAY))
                case 'video_count':
                    self._write_file(current_path, child_key, str(self.n_videos))

    def _write_file(self, path, filename, content):
        """Helper to write small files."""
        try:
            with open(os.path.join(path, filename), 'w', encoding='utf-8') as f:
                f.write(content)
        except Exception as e:
            self.error.emit(f"Fout bij schrijven {filename}: {e}")
            self.finished.emit(False)

class MTPFilerWorker(QObject):
    """
    Worker class to place the built folder onto the VR Glasses MTP storage.
    Inherits from QObject to support signals/slots and moveToThread.
    """

    def __init__(self,
                 vr_folder_path : str,
                 patient_id : str):

        super().__init__()

        self.vr_folder = vr_folder_path
        self.patient_id = patient_id

def download_secure_excel(target_url, input_folder=INPUT_FOLDER, filename=None):
    """
    Opens a browser for login, extracts the direct download link from SharePoint,
    and saves the file to the specified folder.
    
    Args:
        target_url (str): The SharePoint/OneDrive sharing link.
        input_folder (str): Folder to save the file in. Defaults to "input".
        filename (str, optional): Name to save the file as. If None, extracts name from SharePoint.
    
    Returns:
        str: The full path to the downloaded file.
    """

    # 1. Setup Output Path
    os.makedirs(input_folder, exist_ok=True)

    # 2. Selenium Setup
    chrome_options = Options()
    # chrome_options.add_argument("--headless") # Keep commented out to allow login
    driver = webdriver.Chrome(options=chrome_options)

    direct_download_url = None
    detected_filename = None
    selenium_cookies = []

    try:
        print(f"Opening browser for: {target_url}")
        driver.get(target_url)

        print("\nACTION REQUIRED: Please log in using the opened browser window.")
        print("Waiting for Excel Online to fully load...")

        # Wait for the Microsoft 'wopi' context variable which holds the file info
        WebDriverWait(driver, 1000).until(
            lambda d: d.execute_script("return (typeof _wopiContextJson !== 'undefined');")
        )

        print("Login detected! extracting metadata...")

        # Extract direct URL and Filename from the page memory
        metadata = driver.execute_script("return _wopiContextJson;")
        direct_download_url = metadata.get('FileGetUrl')
        detected_filename = metadata.get('FileName')

        selenium_cookies = driver.get_cookies()

    except Exception as e:
        print(f"Fout tijdens browsersessie: {e}")
        return None
    finally:
        driver.quit()

    # 3. Determine Filename
    # Use provided filename, or fallback to detected name, or fallback to default
    final_name = filename or detected_filename
    full_save_path = os.path.join(input_folder, final_name)

    # 4. Download
    if direct_download_url:
        print(f"Downloading '{final_name}'...")

        session = requests.Session()
        for cookie in selenium_cookies:
            session.cookies.set(cookie['name'], cookie['value'], domain=cookie['domain'])

        try:
            response = session.get(direct_download_url, stream=True)
            response.raise_for_status()

            with open(full_save_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)

            print(f"SUCCESS! Saved to: {os.path.abspath(full_save_path)}")
            return final_name

        except requests.exceptions.RequestException as e:
            print(f"Download failed: {e}")
            return None
    else:
        print("Fout: Kon download URL niet ophalen.")
        return None
