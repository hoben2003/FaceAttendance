"""database.py — CSDL điểm danh & quản lý học sinh (v2)"""
import os, threading, winsound
from datetime import datetime
import pandas as pd
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from config import CSV_PATH, EXCEL_PATH, STUDENTS_CSV

_last_attendance = {}

# ── Students ────────────────────────────────────────────────────
def _ensure_students():
    if not STUDENTS_CSV.exists():
        pd.DataFrame(columns=["Name","Class"]).to_csv(STUDENTS_CSV, index=False)

def load_students():
    _ensure_students()
    return pd.read_csv(STUDENTS_CSV, encoding="utf-8")

def add_student(name, class_):
    name, class_ = name.strip(), class_.strip()
    if not name: return False, "Tên không được để trống."
    df = load_students()
    if name.lower() in df["Name"].str.lower().values:
        return False, f"Học sinh '{name}' đã tồn tại."
    df = pd.concat([df, pd.DataFrame([{"Name":name,"Class":class_}])], ignore_index=True)
    df.to_csv(STUDENTS_CSV, index=False)
    return True, f"✅ Đã thêm '{name}'."

def delete_student(name):
    df = load_students()
    mask = df["Name"].str.lower() == name.lower()
    if not mask.any(): return False, f"Không tìm thấy '{name}'."
    df[~mask].to_csv(STUDENTS_CSV, index=False)
    return True, f"✅ Đã xóa '{name}'."

def update_student(old_name, new_name, new_class):
    df = load_students()
    mask = df["Name"].str.lower() == old_name.lower()
    if not mask.any(): return False, f"Không tìm thấy '{old_name}'."
    df.loc[mask, "Name"] = new_name.strip()
    df.loc[mask, "Class"] = new_class.strip()
    df.to_csv(STUDENTS_CSV, index=False)
    return True, f"✅ Đã cập nhật '{old_name}' → '{new_name}'."

# ── Attendance CSV ───────────────────────────────────────────────
def empty_csv():
    try:
        with open(CSV_PATH, mode="w", encoding="utf-8") as f:
            f.write("Name,Class,Time,Date\n")
        _last_attendance.clear()
        print("🔄 Đã khởi tạo mới Attendance.csv")
        return True
    except PermissionError:
        print("❌ Attendance.csv đang mở!"); return False

def ensure_csv_exists():
    if not CSV_PATH.exists(): empty_csv()

def mark_attendance(name, class_):
    now = datetime.now()
    key = f"{name}_{now.strftime('%Y-%m-%d')}"
    if key in _last_attendance: return False
    _last_attendance[key] = now
    try:
        with open(CSV_PATH, mode="a", encoding="utf-8") as f:
            f.write(f"{name},{class_},{now.strftime('%H:%M:%S')},{now.strftime('%Y-%m-%d')}\n")
            f.flush(); os.fsync(f.fileno())
        threading.Thread(target=lambda: winsound.Beep(1000,150), daemon=True).start()
        return True
    except Exception as e:
        print(f"❌ Lỗi ghi file: {e}"); return False

def load_attendance_df():
    ensure_csv_exists()
    try: return pd.read_csv(CSV_PATH, encoding="utf-8")
    except: return pd.DataFrame(columns=["Name","Class","Time","Date"])

def filter_attendance(date_from=None, date_to=None, class_=None):
    df = load_attendance_df()
    if df.empty: return df
    df["Date"] = pd.to_datetime(df["Date"])
    if date_from: df = df[df["Date"] >= pd.to_datetime(date_from)]
    if date_to:   df = df[df["Date"] <= pd.to_datetime(date_to)]
    if class_ and class_ != "Tất cả": df = df[df["Class"] == class_]
    df["Date"] = df["Date"].dt.strftime("%Y-%m-%d")
    return df

def get_stats(df=None):
    if df is None: df = load_attendance_df()
    today = datetime.now().strftime("%Y-%m-%d")
    sdf   = load_students()
    present = set(df[df["Date"]==today]["Name"].str.lower()) if not df.empty else set()
    all_s   = set(sdf["Name"].str.lower()) if not sdf.empty else set()
    absent  = all_s - present
    by_cls  = df.groupby("Class")["Name"].count().to_dict() if not df.empty and "Class" in df.columns else {}
    return {"total_records":len(df),"present_today":len(present),"absent_today":len(absent),
            "absent_names":[n for n in sdf["Name"] if n.lower() in absent],
            "by_class":by_cls,"total_students":len(sdf)}

# ── Excel export ─────────────────────────────────────────────────
def export_to_excel(date_from=None, date_to=None, class_=None, filepath=None):
    target = filepath or EXCEL_PATH
    df = filter_attendance(date_from, date_to, class_)
    if df.empty: return False, "Chưa có dữ liệu để xuất."
    stats = get_stats(df)

    HDR   = PatternFill("solid", fgColor="7C3AED")
    EVEN  = PatternFill("solid", fgColor="2A2A3E")
    ODD   = PatternFill("solid", fgColor="1E1E2E")
    ABSENT_FILL = PatternFill("solid", fgColor="7F1D1D")
    WH    = Font(color="FFFFFF", bold=True)
    NR    = Font(color="E2E8F0")
    CTR   = Alignment(horizontal="center", vertical="center")
    thin  = Side(style="thin", color="3B3B5C")
    BDR   = Border(left=thin, right=thin, top=thin, bottom=thin)

    def style_sheet(ws, df_s):
        for c, h in enumerate(df_s.columns, 1):
            cell = ws.cell(row=1, column=c, value=h)
            cell.fill, cell.font, cell.alignment, cell.border = HDR, WH, CTR, BDR
        for r, row in enumerate(df_s.itertuples(index=False), 2):
            fill = EVEN if r % 2 == 0 else ODD
            for c, val in enumerate(row, 1):
                cell = ws.cell(row=r, column=c, value=val)
                cell.fill, cell.font, cell.alignment, cell.border = fill, NR, CTR, BDR
        for c, col in enumerate(df_s.columns, 1):
            mx = max(df_s[col].astype(str).map(len).max() if len(df_s) else 0, len(col)) + 4
            ws.column_dimensions[get_column_letter(c)].width = mx

    try:
        with pd.ExcelWriter(target, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Tổng hợp")
            style_sheet(writer.sheets["Tổng hợp"], df)
            ws = writer.sheets["Tổng hợp"]
            sc = len(df.columns) + 2
            for i,(k,v) in enumerate([("📊 Thống kê",""),("Tổng bản ghi",stats["total_records"]),
                ("Có mặt hôm nay",stats["present_today"]),("Vắng hôm nay",stats["absent_today"]),
                ("Tổng học sinh",stats["total_students"])], 1):
                ws.cell(row=i,column=sc,value=k).font = WH
                ws.cell(row=i,column=sc+1,value=v).font = NR
                if i==1: ws.cell(row=i,column=sc).fill = HDR
            ws.column_dimensions[get_column_letter(sc)].width = 22
            ws.column_dimensions[get_column_letter(sc+1)].width = 12

            adf = pd.DataFrame({"Học sinh vắng hôm nay": stats["absent_names"]})
            adf.to_excel(writer, index=False, sheet_name="Vắng hôm nay")
            ws2 = writer.sheets["Vắng hôm nay"]
            for r in range(1, len(adf)+2):
                cell = ws2.cell(row=r, column=1)
                cell.fill = HDR if r==1 else ABSENT_FILL
                cell.font = WH; cell.alignment = CTR; cell.border = BDR
            ws2.column_dimensions["A"].width = 30

            if "Class" in df.columns:
                for cls, grp in df.groupby("Class"):
                    sn = str(cls)[:31]
                    grp.to_excel(writer, index=False, sheet_name=sn)
                    style_sheet(writer.sheets[sn], grp)

        return True, f"✅ Đã xuất: {target.name}"
    except PermissionError:
        return False, f"❌ File đang mở, vui lòng đóng lại."
    except Exception as e:
        return False, f"❌ Lỗi: {e}"