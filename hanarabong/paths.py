"""Repository paths shared by the learner site and its model tools."""
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = APP_ROOT.parent
MODEL_RESOURCES = APP_ROOT / 'models' / 'resources'
