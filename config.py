"""Central place for application configuration."""
from pathlib import Path

# Split resource lookup from write location so outputs land in the installed folder.
RESOURCE_BASE = Path(__file__).resolve().parent
INSTALL_BASE = RESOURCE_BASE

# ----- APP -----
APP_NAME: str = "LUXR-PREFER"
APP_VERSION: str = "0.0.0"

# ----- PATHS -----
PROJECT_ROOT: Path = RESOURCE_BASE
RESOURCE_ROOT: Path = PROJECT_ROOT / "resources/"
QUESTIONS_FILE: Path = PROJECT_ROOT / "resources/questions.json"
IMAGES_FOLDER: Path = PROJECT_ROOT / "resources/images/"
SCIPTS_FOLDER: Path = PROJECT_ROOT / "scripts/"
WIDGETS_FOLDER: Path = PROJECT_ROOT / "widgets/"
DATABASE_FOLDER: Path = PROJECT_ROOT / "test_database/"
OUTPUT_FOLDER: Path = INSTALL_BASE / 'output/'
ANSWERS_FILE: Path = OUTPUT_FOLDER / "answers/"
INPUT_FOLDER: Path = PROJECT_ROOT / "input/"
VIDEO_FOLDER = "Unknown"
QUESTIONNAIRE_FILE_LINK = "https://lumconline-my.sharepoint.com/:x:/r/personal/m_d_calje_lumc_nl/Documents/Voorkeurs%20vragenlijst%20LUXR%20Studie.xlsx?d=w1bafaf3370ea46eca37c304368b9582a&csf=1&web=1&e=9uKHyD"
VR_LUXR_PATH = r"Internal shared storage/Android/data/com.LUMC.LUVREAPP/files"
MAX_SIZE = 1200 #Max total folder size of all selected videos in MB
# ----- UI -----
WINDOW_WIDTH: int = 1280
WINDOW_HEIGHT: int = 720
FULL_SCREEN: bool = False

# ------ VR Config -----
VIDEO_DELAY = 0.5  # miliseconds

__all__ = [
	"APP_NAME",
	"APP_VERSION",
	"PROJECT_ROOT",
	"QUESTIONS_FILE",
	"IMAGES_FOLDER",
	"SCIPTS_FOLDER",
	"WIDGETS_FOLDER",
	"OUTPUT_FOLDER",
    "DATABASE_FOLDER",
	"ANSWERS_FILE",
	"RESOURCE_BASE",
	"INSTALL_BASE",
	"WINDOW_WIDTH",
	"WINDOW_HEIGHT",
	"FULL_SCREEN",
    "INPUT_FOLDER"
]
