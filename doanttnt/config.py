"""
config.py
==========
Cấu hình chung cho toàn bộ hệ thống điểm danh khuôn mặt.
Mọi module khác đều import từ đây để tránh lặp code / hardcode rải rác.
"""
import os

# Tắt GPU cho TensorFlow để tránh lỗi thiếu cuDNN trên máy không có CUDA setup đầy đủ.
# QUAN TRỌNG: dòng này phải chạy TRƯỚC khi bất kỳ module nào import tensorflow/mediapipe.
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

from pathlib import Path

# ===================== ĐƯỜNG DẪN THƯ MỤC & FILE =====================
BASE_DIR = Path(__file__).resolve().parent
IMAGE_DIR = BASE_DIR / 'Pe'                  # Thư mục chứa ảnh mẫu khuôn mặt
CSV_PATH = BASE_DIR / 'Attendance.csv'       # File CSV lưu điểm danh (CSDL chính)
EXCEL_PATH = BASE_DIR / 'Attendance.xlsx'    # File Excel xuất báo cáo

# ===================== THAM SỐ NHẬN DIỆN KHUÔN MẶT =====================
FACE_DETECTION_CONFIDENCE = 0.5   # Ngưỡng tin cậy phát hiện khuôn mặt (mediapipe)
FACE_MATCH_TOLERANCE = 0.45       # Ngưỡng so khớp khuôn mặt (càng nhỏ càng nghiêm ngặt)
RESIZE_SCALE = 0.25               # Tỉ lệ thu nhỏ khung hình để detect nhanh hơn
RECOGNITION_EVERY_N_FRAMES = 6    # Chỉ chạy nhận diện nặng (face_recognition) mỗi N khung hình

# ===================== GIAO DIỆN & CAMERA =====================
CANVAS_WIDTH, CANVAS_HEIGHT = 800, 450
CAMERA_WIDTH, CAMERA_HEIGHT = 1280, 720
