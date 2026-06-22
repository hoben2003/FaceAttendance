"""
database.py
============
🟢 PHỤ TRÁCH: Phần CSDL (Cơ sở dữ liệu) của hệ thống điểm danh.

Chức năng:
- Khởi tạo / làm trống "CSDL" dạng file CSV (Attendance.csv)
- Ghi nhận điểm danh (tự động chống trùng: mỗi người chỉ điểm danh 1 lần/ngày)
- Đọc toàn bộ dữ liệu điểm danh
- Xuất báo cáo điểm danh ra file Excel (.xlsx), tự căn chỉnh độ rộng cột

Các module khác (gui.py, camera_worker.py) chỉ cần gọi các hàm public
bên dưới (mark_attendance, export_to_excel, ...) mà không cần biết
chi tiết cách lưu trữ dữ liệu được hiện thực bên trong.
"""
import os
import threading
import winsound
from datetime import datetime

import pandas as pd

from config import CSV_PATH, EXCEL_PATH

# Bộ nhớ đệm (cache) trong RAM để chống điểm danh trùng trong cùng 1 phiên chạy + 1 ngày
_last_attendance = {}


# ===================== KHỞI TẠO / LÀM TRỐNG CSDL =====================
def empty_csv() -> bool:
    """Khởi tạo hoặc làm trống file CSV điểm danh với hàng tiêu đề chuẩn."""
    try:
        with open(CSV_PATH, mode='w', encoding='utf-8') as file:
            file.write('Name,Class,Time,Date\n')
        print("🔄 Đã khởi tạo mới file Attendance.csv")
        return True
    except PermissionError:
        print("❌ LỖI: Không thể khởi tạo file do Attendance.csv đang mở trong Excel!")
        return False


def ensure_csv_exists() -> None:
    """Đảm bảo file CSV (CSDL) tồn tại trước khi hệ thống bắt đầu chạy."""
    if not CSV_PATH.exists():
        empty_csv()


# ===================== GHI DỮ LIỆU ĐIỂM DANH =====================
def mark_attendance(name: str, class_: str) -> bool:
    """
    Ghi nhận điểm danh vào CSDL (file CSV) và phát âm thanh báo hiệu.
    Mỗi người chỉ được điểm danh 1 lần duy nhất trong ngày (tự động chống trùng).

    Trả về True nếu ghi thành công, False nếu bị trùng hoặc gặp lỗi.
    """
    global _last_attendance
    now = datetime.now()
    current_date = now.strftime('%Y-%m-%d')
    current_time = now.strftime('%H:%M:%S')

    attendance_key = f"{name}_{current_date}"
    if attendance_key in _last_attendance:
        return False  # Đã điểm danh rồi trong hôm nay -> bỏ qua

    _last_attendance[attendance_key] = now

    print(f"\n{'=' * 50}")
    print(f"🔥 THÀNH CÔNG: Điểm danh [{name}] - Lớp [{class_}]")
    print(f"{'=' * 50}")

    try:
        with open(CSV_PATH, mode='a', encoding='utf-8') as file:
            file.write(f'{name},{class_},{current_time},{current_date}\n')
            file.flush()
            os.fsync(file.fileno())  # Ép ghi xuống đĩa ngay, tránh mất dữ liệu nếu mất điện/crash

        # Phát tiếng beep trên luồng riêng để không làm đứng camera
        threading.Thread(target=lambda: winsound.Beep(1000, 150), daemon=True).start()
        return True
    except PermissionError:
        print("\n❌ LỖI GHI FILE: Bạn đang mở file 'Attendance.csv' bằng Excel!")
        print("👉 Vui lòng ĐÓNG CỬA SỔ EXCEL lại để hệ thống tiếp tục lưu dữ liệu.")
        return False
    except Exception as e:
        print(f"❌ Lỗi hệ thống khi ghi file: {e}")
        return False


# ===================== ĐỌC DỮ LIỆU =====================
def load_attendance_df() -> pd.DataFrame:
    """Đọc toàn bộ dữ liệu điểm danh từ CSDL (CSV) thành DataFrame."""
    ensure_csv_exists()
    try:
        return pd.read_csv(CSV_PATH, encoding='utf-8')
    except Exception as e:
        print(f"❌ Lỗi khi đọc CSV: {e}")
        return pd.DataFrame(columns=['Name', 'Class', 'Time', 'Date'])


# ===================== XUẤT BÁO CÁO EXCEL =====================
def export_to_excel(filepath=None) -> bool:
    """
    Xuất toàn bộ dữ liệu điểm danh ra file Excel (.xlsx).
    Tự động căn chỉnh độ rộng từng cột cho dễ đọc.

    Trả về True nếu xuất thành công, False nếu lỗi hoặc chưa có dữ liệu.
    """
    target_path = filepath or EXCEL_PATH
    df = load_attendance_df()

    if df.empty:
        print("⚠️ Chưa có dữ liệu điểm danh nào để xuất.")
        return False

    try:
        with pd.ExcelWriter(target_path, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='Attendance')

            worksheet = writer.sheets['Attendance']
            for col_idx, col_name in enumerate(df.columns, start=1):
                max_len = max(
                    df[col_name].astype(str).map(len).max() if not df.empty else 0,
                    len(col_name),
                ) + 2
                column_letter = worksheet.cell(row=1, column=col_idx).column_letter
                worksheet.column_dimensions[column_letter].width = max_len

        print(f"✅ Đã xuất file Excel thành công: {target_path}")
        return True
    except PermissionError:
        print(f"❌ LỖI: File '{target_path.name}' đang mở ở chương trình khác, vui lòng đóng lại rồi thử lại!")
        return False
    except Exception as e:
        print(f"❌ Lỗi khi xuất Excel: {e}")
        return False
