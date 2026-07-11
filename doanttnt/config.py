
"""config.py — Cấu hình toàn hệ thống v2"""
import os
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
 
from pathlib import Path
import hashlib
 
BASE_DIR     = Path(__file__).resolve().parent
IMAGE_DIR    = BASE_DIR / 'Pe'
CSV_PATH     = BASE_DIR / 'Attendance.csv'
EXCEL_PATH   = BASE_DIR / 'Attendance.xlsx'
STUDENTS_CSV = BASE_DIR / 'Students.csv'
 
FACE_DETECTION_CONFIDENCE  = 0.5
FACE_MATCH_TOLERANCE       = 0.45
RESIZE_SCALE               = 0.25
RECOGNITION_EVERY_N_FRAMES = 6
BLINK_REQUIRED_FRAMES      = 3
EAR_THRESHOLD              = 0.22
 
CANVAS_WIDTH,  CANVAS_HEIGHT  = 820, 460
CAMERA_WIDTH,  CAMERA_HEIGHT  = 1280, 720
 
COLOR_BG      = "#1e1e2e"
COLOR_SURFACE = "#2a2a3e"
COLOR_PRIMARY = "#7c3aed"
COLOR_SUCCESS = "#22c55e"
COLOR_DANGER  = "#ef4444"
COLOR_WARNING = "#f59e0b"
COLOR_TEXT    = "#e2e8f0"
COLOR_SUBTEXT = "#94a3b8"
 
ADMIN_USERNAME      = "admin"
ADMIN_PASSWORD_HASH = hashlib.sha256("admin123".encode()).hexdigest()