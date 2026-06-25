"""
database.py
============
🟢 PHỤ TRÁCH: Phần CSDL (Cơ sở dữ liệu) của hệ thống điểm danh.

Chức năng:
- Khởi tạo / làm trống "CSDL" dạng file CSV (Attendance.csv)
- Ghi nhận điểm danh (tự động chống trùng: mỗi người chỉ điểm danh 1 lần/ngày)
- Đọc toàn bộ dữ liệu điểm danh
- Xuất báo cáo điểm danh ra file Excel (.xlsx) đẹp, có màu sắc và thống kê
"""
import os
import threading
import winsound
from datetime import datetime

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side, GradientFill
)
from openpyxl.utils import get_column_letter
from openpyxl.chart import BarChart, Reference

from config import CSV_PATH, EXCEL_PATH

# Cache trong RAM để chống điểm danh trùng trong cùng 1 phiên + 1 ngày
_last_attendance = {}

# ── Bảng màu Excel ──────────────────────────────────────────────────────────
_CLR_HEADER_BG   = "1E3A5F"   # Xanh đậm – tiêu đề cột
_CLR_HEADER_FG   = "FFFFFF"   # Trắng – chữ tiêu đề
_CLR_TITLE_BG    = "0F2942"   # Xanh rất đậm – hàng tiêu đề báo cáo
_CLR_ROW_ODD     = "EBF2FB"   # Xanh cực nhạt – hàng lẻ
_CLR_ROW_EVEN    = "FFFFFF"   # Trắng – hàng chẵn
_CLR_ACCENT      = "2563EB"   # Xanh accent
_CLR_GREEN_BG    = "D1FAE5"   # Xanh lá nhạt – stat card
_CLR_GREEN_FG    = "065F46"   # Xanh lá đậm
_CLR_STAT_BG     = "F0F9FF"   # Xanh trời rất nhạt – tổng kết
_CLR_BORDER      = "CBD5E1"   # Xám nhạt – viền


def _thin_border(sides="all"):
    thin = Side(style="thin", color=_CLR_BORDER)
    none = Side(style=None)
    s = thin if "a" in sides or "t" in sides else none
    e = thin if "a" in sides or "r" in sides else none
    b = thin if "a" in sides or "b" in sides else none
    w = thin if "a" in sides or "l" in sides else none
    return Border(top=s, right=e, bottom=b, left=w)


# ── KHỞI TẠO / LÀM TRỐNG CSDL ─────────────────────────────────────────────
def empty_csv() -> bool:
    try:
        with open(CSV_PATH, mode='w', encoding='utf-8') as f:
            f.write('Name,Class,Time,Date\n')
        print("🔄 Đã khởi tạo mới file Attendance.csv")
        return True
    except PermissionError:
        print("❌ LỖI: Không thể khởi tạo file – Attendance.csv đang mở trong Excel!")
        return False


def ensure_csv_exists() -> None:
    if not CSV_PATH.exists():
        empty_csv()


# ── GHI ĐIỂM DANH ───────────────────────────────────────────────────────────
def mark_attendance(name: str, class_: str) -> bool:
    global _last_attendance
    now = datetime.now()
    current_date = now.strftime('%Y-%m-%d')
    current_time = now.strftime('%H:%M:%S')

    key = f"{name}_{current_date}"
    if key in _last_attendance:
        return False

    _last_attendance[key] = now
    print(f"\n{'='*50}\n🔥 THÀNH CÔNG: Điểm danh [{name}] - Lớp [{class_}]\n{'='*50}")

    try:
        with open(CSV_PATH, mode='a', encoding='utf-8') as f:
            f.write(f'{name},{class_},{current_time},{current_date}\n')
            f.flush()
            os.fsync(f.fileno())

        threading.Thread(target=lambda: winsound.Beep(1000, 150), daemon=True).start()
        return True
    except PermissionError:
        print("\n❌ LỖI GHI FILE: Bạn đang mở file 'Attendance.csv' bằng Excel!")
        return False
    except Exception as e:
        print(f"❌ Lỗi hệ thống khi ghi file: {e}")
        return False


# ── ĐỌC DỮ LIỆU ─────────────────────────────────────────────────────────────
def load_attendance_df() -> pd.DataFrame:
    ensure_csv_exists()
    try:
        return pd.read_csv(CSV_PATH, encoding='utf-8')
    except Exception as e:
        print(f"❌ Lỗi khi đọc CSV: {e}")
        return pd.DataFrame(columns=['Name', 'Class', 'Time', 'Date'])


# ── XUẤT EXCEL ĐẸP ──────────────────────────────────────────────────────────
def export_to_excel(filepath=None) -> bool:
    """
    Xuất báo cáo điểm danh ra file Excel (.xlsx) được định dạng đầy đủ:
    - Sheet 1: Danh sách điểm danh (có màu xen kẽ, header nổi bật, freeze pane)
    - Sheet 2: Thống kê tóm tắt (theo ngày, theo lớp) + biểu đồ cột
    """
    target_path = filepath or EXCEL_PATH
    df = load_attendance_df()

    if df.empty:
        print("⚠️ Chưa có dữ liệu điểm danh nào để xuất.")
        return False

    try:
        wb = Workbook()

        _build_detail_sheet(wb, df)
        _build_summary_sheet(wb, df)

        wb.save(target_path)
        print(f"✅ Đã xuất file Excel thành công: {target_path}")
        return True

    except PermissionError:
        print(f"❌ LỖI: File '{target_path}' đang mở ở chương trình khác!")
        return False
    except Exception as e:
        print(f"❌ Lỗi khi xuất Excel: {e}")
        return False


def _build_detail_sheet(wb: Workbook, df: pd.DataFrame):
    """Sheet 1 – Danh sách điểm danh chi tiết."""
    ws = wb.active
    ws.title = "Điểm Danh"
    ws.sheet_view.showGridLines = False

    # Tiêu đề báo cáo (merge A1:E1)
    ws.merge_cells("A1:E1")
    title_cell = ws["A1"]
    title_cell.value = "BÁO CÁO ĐIỂM DANH – FACE RECOGNITION SYSTEM"
    title_cell.font  = Font(name="Segoe UI", size=14, bold=True, color=_CLR_HEADER_FG)
    title_cell.fill  = PatternFill("solid", fgColor=_CLR_TITLE_BG)
    title_cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 36

    # Dòng thông tin xuất
    ws.merge_cells("A2:E2")
    info = ws["A2"]
    info.value = f"Xuất lúc: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}   |   Tổng: {len(df)} bản ghi"
    info.font  = Font(name="Segoe UI", size=9, italic=True, color="64748B")
    info.alignment = Alignment(horizontal="center")
    ws.row_dimensions[2].height = 18

    ws.row_dimensions[3].height = 6   # Khoảng cách

    # Header cột (hàng 4)
    COLS = ["STT", "Họ và Tên", "Lớp", "Giờ vào", "Ngày"]
    for col_idx, col_name in enumerate(COLS, start=1):
        cell = ws.cell(row=4, column=col_idx, value=col_name)
        cell.font      = Font(name="Segoe UI", size=10, bold=True, color=_CLR_HEADER_FG)
        cell.fill      = PatternFill("solid", fgColor=_CLR_HEADER_BG)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border    = _thin_border()
    ws.row_dimensions[4].height = 28

    # Dữ liệu (bắt đầu từ hàng 5)
    for row_idx, (_, row) in enumerate(df.iterrows(), start=5):
        bg = _CLR_ROW_ODD if (row_idx % 2 == 1) else _CLR_ROW_EVEN
        fill = PatternFill("solid", fgColor=bg)

        vals = [row_idx - 4, row.get("Name", ""), row.get("Class", ""),
                row.get("Time", ""), row.get("Date", "")]
        aligns = ["center", "left", "center", "center", "center"]

        for col_idx, (val, aln) in enumerate(zip(vals, aligns), start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            cell.font      = Font(name="Segoe UI", size=10)
            cell.fill      = fill
            cell.alignment = Alignment(horizontal=aln, vertical="center")
            cell.border    = _thin_border()
        ws.row_dimensions[row_idx].height = 22

    # Độ rộng cột
    col_widths = [6, 28, 14, 14, 14]
    for i, w in enumerate(col_widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w

    # Freeze tiêu đề
    ws.freeze_panes = "A5"

    # Cột A (padding trái)
    ws.column_dimensions["A"].width = 6


def _build_summary_sheet(wb: Workbook, df: pd.DataFrame):
    """Sheet 2 – Thống kê tổng hợp theo ngày & theo lớp."""
    ws = wb.create_sheet("Thống Kê")
    ws.sheet_view.showGridLines = False

    def _section_title(ws, row, text, cols=4):
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=cols)
        c = ws.cell(row=row, column=1, value=text)
        c.font      = Font(name="Segoe UI", size=11, bold=True, color=_CLR_HEADER_FG)
        c.fill      = PatternFill("solid", fgColor=_CLR_HEADER_BG)
        c.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        ws.row_dimensions[row].height = 26
        return c

    def _col_header(ws, row, col, text):
        c = ws.cell(row=row, column=col, value=text)
        c.font      = Font(name="Segoe UI", size=10, bold=True, color=_CLR_HEADER_FG)
        c.fill      = PatternFill("solid", fgColor=_CLR_ACCENT)
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border    = _thin_border()
        ws.row_dimensions[row].height = 24

    # ── Tổng quan ─────────────────────────────────────────────────────────
    _section_title(ws, 1, "  📋  THỐNG KÊ TỔNG QUAN")

    overview = [
        ("Tổng số lượt điểm danh",  len(df)),
        ("Số người khác nhau",       df["Name"].nunique()  if "Name"  in df.columns else 0),
        ("Số lớp khác nhau",         df["Class"].nunique() if "Class" in df.columns else 0),
        ("Số ngày có dữ liệu",       df["Date"].nunique()  if "Date"  in df.columns else 0),
    ]

    for i, (label, val) in enumerate(overview, start=2):
        fill = PatternFill("solid", fgColor=_CLR_STAT_BG)
        cl = ws.cell(row=i, column=1, value=label)
        cv = ws.cell(row=i, column=2, value=val)
        for c in (cl, cv):
            c.font      = Font(name="Segoe UI", size=10)
            c.fill      = fill
            c.border    = _thin_border()
            c.alignment = Alignment(vertical="center", indent=1)
        cv.font      = Font(name="Segoe UI", size=10, bold=True, color=_CLR_ACCENT)
        cv.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[i].height = 22

    ws.row_dimensions[6].height = 12  # Khoảng cách

    # ── Theo ngày ─────────────────────────────────────────────────────────
    row_cursor = 7
    _section_title(ws, row_cursor, "  📅  ĐIỂM DANH THEO NGÀY")
    row_cursor += 1

    _col_header(ws, row_cursor, 1, "Ngày")
    _col_header(ws, row_cursor, 2, "Số lượt")
    _col_header(ws, row_cursor, 3, "Số người")
    row_cursor += 1

    date_stat_start = row_cursor
    if "Date" in df.columns and "Name" in df.columns:
        by_date = (df.groupby("Date")
                     .agg(luot=("Name", "count"), nguoi=("Name", "nunique"))
                     .reset_index()
                     .sort_values("Date", ascending=False))

        for i, (_, r) in enumerate(by_date.iterrows()):
            bg = _CLR_ROW_ODD if i % 2 == 0 else _CLR_ROW_EVEN
            fill = PatternFill("solid", fgColor=bg)
            vals = [r["Date"], r["luot"], r["nguoi"]]
            for col_idx, v in enumerate(vals, start=1):
                c = ws.cell(row=row_cursor, column=col_idx, value=v)
                c.font      = Font(name="Segoe UI", size=10)
                c.fill      = fill
                c.alignment = Alignment(horizontal="center", vertical="center")
                c.border    = _thin_border()
            ws.row_dimensions[row_cursor].height = 22
            row_cursor += 1
    date_stat_end = row_cursor - 1

    ws.row_dimensions[row_cursor].height = 12
    row_cursor += 1

    # ── Theo lớp ──────────────────────────────────────────────────────────
    _section_title(ws, row_cursor, "  🏫  ĐIỂM DANH THEO LỚP")
    row_cursor += 1
    _col_header(ws, row_cursor, 1, "Lớp")
    _col_header(ws, row_cursor, 2, "Số lượt")
    _col_header(ws, row_cursor, 3, "Số người")
    row_cursor += 1

    class_stat_start = row_cursor
    if "Class" in df.columns and "Name" in df.columns:
        by_class = (df.groupby("Class")
                      .agg(luot=("Name", "count"), nguoi=("Name", "nunique"))
                      .reset_index()
                      .sort_values("luot", ascending=False))

        for i, (_, r) in enumerate(by_class.iterrows()):
            bg = _CLR_ROW_ODD if i % 2 == 0 else _CLR_ROW_EVEN
            fill = PatternFill("solid", fgColor=bg)
            vals = [r["Class"], r["luot"], r["nguoi"]]
            for col_idx, v in enumerate(vals, start=1):
                c = ws.cell(row=row_cursor, column=col_idx, value=v)
                c.font      = Font(name="Segoe UI", size=10)
                c.fill      = fill
                c.alignment = Alignment(horizontal="center", vertical="center")
                c.border    = _thin_border()
            ws.row_dimensions[row_cursor].height = 22
            row_cursor += 1
    class_stat_end = row_cursor - 1

    # ── Biểu đồ cột (điểm danh theo ngày) ────────────────────────────────
    if date_stat_end > date_stat_start:
        chart = BarChart()
        chart.type       = "col"
        chart.title      = "Lượt điểm danh theo ngày"
        chart.y_axis.title = "Số lượt"
        chart.x_axis.title = "Ngày"
        chart.style      = 10
        chart.width      = 18
        chart.height     = 10
        chart.grouping   = "clustered"

        data_ref  = Reference(ws, min_col=2, max_col=2,
                              min_row=date_stat_start - 1, max_row=date_stat_end)
        cats_ref  = Reference(ws, min_col=1,
                              min_row=date_stat_start, max_row=date_stat_end)
        chart.add_data(data_ref, titles_from_data=True)
        chart.set_categories(cats_ref)
        ws.add_chart(chart, f"E2")

    # Độ rộng cột
    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["C"].width = 14