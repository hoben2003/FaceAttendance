"""main.py — Entry point hệ thống điểm danh v2"""
import config  # noqa — set CUDA_VISIBLE_DEVICES trước mọi thứ

from auth import LoginDialog
from database import ensure_csv_exists
from face_encoder import build_face_database, face_detection
from gui import AttendanceApp

def main():
    if not LoginDialog().run():
        print("❌ Đăng nhập thất bại. Thoát."); return
    print("✅ Đăng nhập thành công!")
    ensure_csv_exists()
    print("⏳ Đang mã hóa khuôn mặt mẫu...")
    encs, names = build_face_database()
    print(f"✅ Hoàn tất — {len(encs)} người trong CSDL.")
    AttendanceApp(encs, names, face_detection).run()

if __name__ == "__main__":
    main()