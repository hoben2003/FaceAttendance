"""
main.py
========
Điểm khởi chạy chính của hệ thống điểm danh khuôn mặt.

Chạy file này để khởi động ứng dụng:
    python main.py

LƯU Ý: import config TRƯỚC TIÊN để biến môi trường CUDA_VISIBLE_DEVICES
được set trước khi bất kỳ module nào khác import tensorflow/mediapipe.
"""
import config  # noqa: F401  (import để set biến môi trường, không cần dùng trực tiếp)

from database import ensure_csv_exists
from face_encoder import build_face_database, face_detection
from gui import AttendanceApp


def main():
    ensure_csv_exists()

    print("⏳ Đang mã hóa dữ liệu khuôn mặt mẫu...")
    encoded_face_train, class_names = build_face_database()
    print(f"✅ Mã hóa hoàn tất. Đã nạp dữ liệu của {len(encoded_face_train)} người.")

    app = AttendanceApp(encoded_face_train, class_names, face_detection)
    app.run()


if __name__ == "__main__":
    main()
