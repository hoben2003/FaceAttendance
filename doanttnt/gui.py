"""
gui.py — Giao diện đồ họa 4 tab, dark theme (v2)

Tab 1: Điểm danh  — video camera + bảng điểm danh hôm nay
Tab 2: Dashboard  — thẻ thống kê (có mặt / vắng / tỉ lệ) + danh sách vắng
Tab 3: Học sinh   — thêm / xóa / sửa + tải lại mã hóa
Tab 4: Báo cáo   — lọc ngày/lớp, xuất Excel nâng cao
"""
import threading
import shutil
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog
import tkinter as tk
from tkinter import ttk
from PIL import ImageTk, Image
import cv2

from config import (
    CANVAS_WIDTH, CANVAS_HEIGHT, CAMERA_WIDTH, CAMERA_HEIGHT,
    COLOR_BG, COLOR_SURFACE, COLOR_PRIMARY, COLOR_SUCCESS,
    COLOR_DANGER, COLOR_WARNING, COLOR_TEXT, COLOR_SUBTEXT,
    IMAGE_DIR,
)
from database import (
    empty_csv, export_to_excel, mark_attendance,
    load_students, add_student, delete_student, update_student,
    load_attendance_df, get_stats,
)
from camera_worker import RecognitionWorker


# ══════════════════════════════════════════════════════════════════
# Helpers UI
# ══════════════════════════════════════════════════════════════════
def _label(parent, text, size=10, bold=False, color=None, **kw):
    return tk.Label(
        parent, text=text,
        font=("Segoe UI", size, "bold" if bold else "normal"),
        bg=parent.cget("bg"), fg=color or COLOR_TEXT, **kw
    )


def _btn(parent, text, cmd, color=None, width=14, **kw):
    color = color or COLOR_PRIMARY
    return tk.Button(
        parent, text=text, command=cmd,
        font=("Segoe UI", 9, "bold"),
        bg=color, fg="white", activebackground=color,
        relief=tk.FLAT, cursor="hand2", width=width,
        padx=6, pady=4, **kw
    )


def _card(parent, title, value, sub, color):
    """Thẻ thống kê nhỏ."""
    f = tk.Frame(parent, bg=COLOR_SURFACE, padx=16, pady=12)
    tk.Label(f, text=title, font=("Segoe UI", 9), bg=COLOR_SURFACE, fg=COLOR_SUBTEXT).pack(anchor="w")
    tk.Label(f, text=str(value), font=("Segoe UI", 26, "bold"), bg=COLOR_SURFACE, fg=color).pack(anchor="w")
    tk.Label(f, text=sub, font=("Segoe UI", 8), bg=COLOR_SURFACE, fg=COLOR_SUBTEXT).pack(anchor="w")
    return f


# ══════════════════════════════════════════════════════════════════
# AttendanceApp
# ══════════════════════════════════════════════════════════════════
class AttendanceApp:
    def __init__(self, encoded_face_train, class_names, face_detection):
        self.encoded_face_train = encoded_face_train
        self.class_names = class_names
        self.face_detection = face_detection
        self.imgtk = None

        self.root = tk.Tk()
        self.root.title("Attendance System v2")
        self.root.configure(bg=COLOR_BG)
        self.root.geometry("1100x700")
        self._center()

        self._build_style()
        self._build_ui()

        # Camera
        self.cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)

        self.worker = RecognitionWorker(
            self.cap, self.face_detection,
            self.encoded_face_train, self.class_names,
            on_frame=self._on_frame,
        )

    # ─── Layout ──────────────────────────────────────────────────
    def _center(self):
        self.root.update_idletasks()
        w, h = 1100, 700
        x = (self.root.winfo_screenwidth()  - w) // 2
        y = (self.root.winfo_screenheight() - h) // 2
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def _build_style(self):
        s = ttk.Style()
        s.theme_use("clam")
        s.configure("Dark.TNotebook",        background=COLOR_BG,      borderwidth=0)
        s.configure("Dark.TNotebook.Tab",    background=COLOR_SURFACE, foreground=COLOR_SUBTEXT,
                    font=("Segoe UI", 10, "bold"), padding=[16, 8])
        s.map("Dark.TNotebook.Tab",
              background=[("selected", COLOR_PRIMARY)],
              foreground=[("selected", "white")])
        s.configure("Dark.Treeview",         background=COLOR_SURFACE, foreground=COLOR_TEXT,
                    fieldbackground=COLOR_SURFACE, rowheight=26, font=("Segoe UI", 9))
        s.configure("Dark.Treeview.Heading", background=COLOR_PRIMARY, foreground="white",
                    font=("Segoe UI", 9, "bold"))
        s.map("Dark.Treeview", background=[("selected", COLOR_PRIMARY)])

    def _build_ui(self):
        # Header
        hdr = tk.Frame(self.root, bg=COLOR_PRIMARY, height=48)
        hdr.pack(fill=tk.X)
        hdr.pack_propagate(False)
        tk.Label(hdr, text="🎓  Attendance System v2",
                 font=("Segoe UI", 14, "bold"), bg=COLOR_PRIMARY, fg="white").pack(side=tk.LEFT, padx=16, pady=10)
        self._clock_lbl = tk.Label(hdr, text="", font=("Segoe UI", 11), bg=COLOR_PRIMARY, fg="white")
        self._clock_lbl.pack(side=tk.RIGHT, padx=16)
        self._tick()

        # Notebook
        nb = ttk.Notebook(self.root, style="Dark.TNotebook")
        nb.pack(fill=tk.BOTH, expand=True, padx=8, pady=(6, 8))

        self._tab_attendance(nb)
        self._tab_dashboard(nb)
        self._tab_students(nb)
        self._tab_report(nb)

        nb.bind("<<NotebookTabChanged>>", self._on_tab_change)

    def _tick(self):
        self._clock_lbl.config(text=datetime.now().strftime("%H:%M:%S  %d/%m/%Y"))
        self.root.after(1000, self._tick)

    # ─── Tab 1: Điểm danh ────────────────────────────────────────
    def _tab_attendance(self, nb):
        f = tk.Frame(nb, bg=COLOR_BG)
        nb.add(f, text="📷  Điểm danh")

        left = tk.Frame(f, bg=COLOR_BG)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(8, 4), pady=8)

        self.canvas = tk.Canvas(left, width=CANVAS_WIDTH, height=CANVAS_HEIGHT,
                                bg="#000", highlightthickness=0)
        self.canvas.pack()

        status_bar = tk.Frame(left, bg=COLOR_SURFACE, pady=4)
        status_bar.pack(fill=tk.X)
        self._status_lbl = tk.Label(status_bar, text="⏳ Đang khởi động camera...",
                                    font=("Segoe UI", 9), bg=COLOR_SURFACE, fg=COLOR_SUBTEXT)
        self._status_lbl.pack(side=tk.LEFT, padx=10)

        right = tk.Frame(f, bg=COLOR_BG, width=310)
        right.pack(side=tk.RIGHT, fill=tk.Y, padx=(4, 8), pady=8)
        right.pack_propagate(False)

        _label(right, "Điểm danh hôm nay", 11, bold=True).pack(anchor="w", pady=(0, 6))

        cols = ("Tên", "Lớp", "Giờ")
        self.attend_tree = ttk.Treeview(right, columns=cols, show="headings",
                                        style="Dark.Treeview", height=18)
        for c, w in zip(cols, [120, 80, 80]):
            self.attend_tree.heading(c, text=c)
            self.attend_tree.column(c, width=w, anchor="center")
        self.attend_tree.pack(fill=tk.BOTH, expand=True)
        sb = ttk.Scrollbar(right, orient=tk.VERTICAL, command=self.attend_tree.yview)
        self.attend_tree.configure(yscrollcommand=sb.set)

        _btn(right, "🗑  Làm trống CSV", lambda: self._do_empty_csv(),
             color=COLOR_DANGER, width=22).pack(fill=tk.X, pady=(8, 0))

    # ─── Tab 2: Dashboard ────────────────────────────────────────
    def _tab_dashboard(self, nb):
        self._dash_frame = tk.Frame(nb, bg=COLOR_BG)
        nb.add(self._dash_frame, text="📊  Dashboard")

    def _refresh_dashboard(self):
        for w in self._dash_frame.winfo_children():
            w.destroy()

        stats = get_stats()
        total = stats["total_students"] or 1
        rate  = round(stats["present_today"] / total * 100)

        # Thẻ thống kê
        cards_row = tk.Frame(self._dash_frame, bg=COLOR_BG)
        cards_row.pack(fill=tk.X, padx=16, pady=16)

        cards_data = [
            ("👥 Tổng học sinh",   stats["total_students"], "trong CSDL",                  COLOR_PRIMARY),
            ("✅ Có mặt hôm nay",  stats["present_today"],  "đã được điểm danh",            COLOR_SUCCESS),
            ("❌ Vắng hôm nay",    stats["absent_today"],   "chưa có mặt",                  COLOR_DANGER),
            ("📈 Tỉ lệ",           f"{rate}%",              f"{stats['present_today']}/{total} học sinh", COLOR_WARNING),
        ]
        for title, val, sub, color in cards_data:
            c = _card(cards_row, title, val, sub, color)
            c.pack(side=tk.LEFT, padx=6, pady=4, fill=tk.Y)

        # Danh sách vắng
        bot = tk.Frame(self._dash_frame, bg=COLOR_BG)
        bot.pack(fill=tk.BOTH, expand=True, padx=16, pady=(0, 16))

        left_bot = tk.Frame(bot, bg=COLOR_SURFACE, padx=12, pady=10)
        left_bot.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 8))
        _label(left_bot, "Danh sách vắng hôm nay", 10, bold=True, color=COLOR_DANGER).pack(anchor="w", pady=(0, 6))
        for name in stats["absent_names"]:
            tk.Label(left_bot, text=f"• {name}", font=("Segoe UI", 9),
                     bg=COLOR_SURFACE, fg=COLOR_TEXT, anchor="w").pack(fill=tk.X, pady=1)
        if not stats["absent_names"]:
            tk.Label(left_bot, text="🎉 Tất cả học sinh đã có mặt!",
                     font=("Segoe UI", 10, "bold"), bg=COLOR_SURFACE, fg=COLOR_SUCCESS).pack(pady=10)

        # Điểm danh theo lớp
        right_bot = tk.Frame(bot, bg=COLOR_SURFACE, padx=12, pady=10)
        right_bot.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        _label(right_bot, "Điểm danh theo lớp", 10, bold=True).pack(anchor="w", pady=(0, 6))
        if stats["by_class"]:
            for cls, cnt in stats["by_class"].items():
                row = tk.Frame(right_bot, bg=COLOR_SURFACE)
                row.pack(fill=tk.X, pady=2)
                tk.Label(row, text=f"Lớp {cls}", font=("Segoe UI", 9), bg=COLOR_SURFACE, fg=COLOR_TEXT).pack(side=tk.LEFT)
                tk.Label(row, text=f"{cnt} lượt", font=("Segoe UI", 9, "bold"),
                         bg=COLOR_SURFACE, fg=COLOR_PRIMARY).pack(side=tk.RIGHT)
        else:
            tk.Label(right_bot, text="(Chưa có dữ liệu)", font=("Segoe UI", 9),
                     bg=COLOR_SURFACE, fg=COLOR_SUBTEXT).pack()

    # ─── Tab 3: Quản lý học sinh ─────────────────────────────────
    def _tab_students(self, nb):
        f = tk.Frame(nb, bg=COLOR_BG)
        nb.add(f, text="👤  Học sinh")

        # Thanh công cụ
        toolbar = tk.Frame(f, bg=COLOR_SURFACE, pady=6)
        toolbar.pack(fill=tk.X, padx=8, pady=(8, 0))

        self._stu_name_var  = tk.StringVar()
        self._stu_class_var = tk.StringVar()

        for lbl, var, w in [("Tên:", self._stu_name_var, 18), ("Lớp:", self._stu_class_var, 10)]:
            tk.Label(toolbar, text=lbl, font=("Segoe UI", 9), bg=COLOR_SURFACE, fg=COLOR_TEXT).pack(side=tk.LEFT, padx=(10, 2))
            tk.Entry(toolbar, textvariable=var, font=("Segoe UI", 9), width=w,
                     bg=COLOR_BG, fg=COLOR_TEXT, insertbackground=COLOR_TEXT,
                     relief=tk.FLAT, bd=4).pack(side=tk.LEFT, padx=(0, 6))

        _btn(toolbar, "➕ Thêm",    self._add_student,    color=COLOR_SUCCESS, width=10).pack(side=tk.LEFT, padx=4)
        _btn(toolbar, "✏️ Sửa",    self._edit_student,   color=COLOR_WARNING,  width=10).pack(side=tk.LEFT, padx=4)
        _btn(toolbar, "🗑 Xóa",    self._delete_student, color=COLOR_DANGER,   width=10).pack(side=tk.LEFT, padx=4)
        _btn(toolbar, "📸 Thêm ảnh",self._add_photo,     color=COLOR_PRIMARY,  width=12).pack(side=tk.LEFT, padx=4)
        _btn(toolbar, "🔄 Tải lại mã hóa", self._rebuild_encodings,
             color="#0f766e", width=18).pack(side=tk.RIGHT, padx=10)

        # Bảng học sinh
        cols = ("Tên", "Lớp", "Ảnh mẫu trong Pe/")
        self.stu_tree = ttk.Treeview(f, columns=cols, show="headings",
                                     style="Dark.Treeview", height=20)
        for c, w in zip(cols, [200, 120, 280]):
            self.stu_tree.heading(c, text=c)
            self.stu_tree.column(c, width=w, anchor="center")
        self.stu_tree.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        sb = ttk.Scrollbar(f, orient=tk.VERTICAL, command=self.stu_tree.yview)
        self.stu_tree.configure(yscrollcommand=sb.set)
        self._refresh_students()

    def _refresh_students(self):
        for row in self.stu_tree.get_children():
            self.stu_tree.delete(row)
        df = load_students()
        IMAGE_DIR.mkdir(exist_ok=True)
        for _, r in df.iterrows():
            # Đếm số ảnh mẫu có trong Pe/ thuộc về người này
            photos = [p for p in IMAGE_DIR.iterdir()
                      if p.stem.split("_")[0].lower() == r["Name"].lower()
                      or p.stem.rsplit("_", 1)[0].lower() == r["Name"].lower()]
            self.stu_tree.insert("", "end", values=(r["Name"], r["Class"], f"{len(photos)} ảnh"))

    def _add_student(self):
        name  = self._stu_name_var.get().strip()
        class_ = self._stu_class_var.get().strip()
        ok, msg = add_student(name, class_)
        messagebox.showinfo("Thêm học sinh", msg) if ok else messagebox.showerror("Lỗi", msg)
        if ok:
            self._stu_name_var.set(""); self._stu_class_var.set("")
            self._refresh_students()

    def _delete_student(self):
        sel = self.stu_tree.focus()
        if not sel:
            messagebox.showwarning("Chưa chọn", "Vui lòng chọn học sinh cần xóa.")
            return
        name = self.stu_tree.item(sel)["values"][0]
        if not messagebox.askyesno("Xác nhận", f"Xóa học sinh '{name}'?\n(Ảnh mẫu trong Pe/ sẽ được xóa luôn)"):
            return
        # Xóa ảnh liên quan trong Pe/
        for p in list(IMAGE_DIR.iterdir()):
            base = p.stem.rsplit("_", 1)[0] if (len(p.stem.rsplit("_", 1)) == 2 and p.stem.rsplit("_", 1)[1].isdigit()) else p.stem.split("_")[0]
            if base.lower() == name.lower():
                p.unlink(missing_ok=True)
        ok, msg = delete_student(name)
        messagebox.showinfo("Kết quả", msg) if ok else messagebox.showerror("Lỗi", msg)
        self._refresh_students()

    def _edit_student(self):
        sel = self.stu_tree.focus()
        if not sel:
            messagebox.showwarning("Chưa chọn", "Vui lòng chọn học sinh cần sửa.")
            return
        old_name  = self.stu_tree.item(sel)["values"][0]
        old_class = self.stu_tree.item(sel)["values"][1]
        new_name  = simpledialog.askstring("Sửa tên",  "Tên mới:", initialvalue=old_name,  parent=self.root)
        if not new_name: return
        new_class = simpledialog.askstring("Sửa lớp",  "Lớp mới:", initialvalue=old_class, parent=self.root)
        if new_class is None: return
        ok, msg = update_student(old_name, new_name, new_class)
        messagebox.showinfo("Kết quả", msg) if ok else messagebox.showerror("Lỗi", msg)
        self._refresh_students()

    def _add_photo(self):
        """Chọn ảnh từ máy → copy vào Pe/ với tên chuẩn."""
        sel = self.stu_tree.focus()
        if not sel:
            messagebox.showwarning("Chưa chọn", "Chọn học sinh trước khi thêm ảnh.")
            return
        name  = self.stu_tree.item(sel)["values"][0]
        class_ = self.stu_tree.item(sel)["values"][1]
        files = filedialog.askopenfilenames(
            title="Chọn ảnh mẫu",
            filetypes=[("Image files", "*.jpg *.jpeg *.png *.bmp")]
        )
        if not files: return
        IMAGE_DIR.mkdir(exist_ok=True)
        # Tìm số thứ tự tiếp theo
        existing = [p for p in IMAGE_DIR.iterdir()
                    if p.stem.rsplit("_", 1)[0].lower() == f"{name}_{class_}".lower()
                    or p.stem.rsplit("_", 1)[0].lower() == name.lower()]
        idx = len(existing) + 1
        for fpath in files:
            ext  = Path(fpath).suffix.lower()
            dest = IMAGE_DIR / f"{name}_{class_}_{idx}{ext}"
            shutil.copy2(fpath, dest)
            idx += 1
        messagebox.showinfo("Thêm ảnh", f"✅ Đã thêm {len(files)} ảnh cho '{name}'. Nhớ bấm 'Tải lại mã hóa'!")
        self._refresh_students()

    def _rebuild_encodings(self):
        """Rebuild encoding trong thread phụ (không đứng GUI)."""
        from face_encoder import rebuild_face_database
        self._status_lbl.config(text="🔄 Đang tải lại mã hóa khuôn mặt...")

        def _task():
            encs, names = rebuild_face_database()
            self.worker.encoded_face_train = encs
            self.worker.class_names        = names
            self.root.after(0, lambda: self._status_lbl.config(
                text=f"✅ Tải lại xong — {len(encs)} người trong CSDL"
            ))
        threading.Thread(target=_task, daemon=True).start()

    # ─── Tab 4: Báo cáo ─────────────────────────────────────────
    def _tab_report(self, nb):
        f = tk.Frame(nb, bg=COLOR_BG)
        nb.add(f, text="📋  Báo cáo")

        # Filter bar
        bar = tk.Frame(f, bg=COLOR_SURFACE, pady=8)
        bar.pack(fill=tk.X, padx=8, pady=(8, 0))

        self._rpt_from = tk.StringVar()
        self._rpt_to   = tk.StringVar()
        self._rpt_cls  = tk.StringVar(value="Tất cả")

        for lbl, var, w in [
            ("Từ ngày\n(YYYY-MM-DD):", self._rpt_from, 12),
            ("Đến ngày\n(YYYY-MM-DD):", self._rpt_to,  12),
        ]:
            tk.Label(bar, text=lbl, font=("Segoe UI", 8), bg=COLOR_SURFACE, fg=COLOR_SUBTEXT,
                     justify=tk.LEFT).pack(side=tk.LEFT, padx=(12, 2))
            tk.Entry(bar, textvariable=var, font=("Segoe UI", 9), width=w,
                     bg=COLOR_BG, fg=COLOR_TEXT, insertbackground=COLOR_TEXT,
                     relief=tk.FLAT, bd=4).pack(side=tk.LEFT, padx=(0, 10))

        tk.Label(bar, text="Lớp:", font=("Segoe UI", 9), bg=COLOR_SURFACE, fg=COLOR_TEXT).pack(side=tk.LEFT)
        self._cls_combo = ttk.Combobox(bar, textvariable=self._rpt_cls, width=10,
                                       font=("Segoe UI", 9), state="readonly")
        self._cls_combo.pack(side=tk.LEFT, padx=(4, 12))

        _btn(bar, "🔍 Xem trước", self._preview_report, color=COLOR_PRIMARY, width=14).pack(side=tk.LEFT, padx=4)
        _btn(bar, "📥 Xuất Excel", self._export_excel,  color=COLOR_SUCCESS,  width=14).pack(side=tk.LEFT, padx=4)

        # Preview table
        cols = ("Tên", "Lớp", "Giờ", "Ngày")
        self.rpt_tree = ttk.Treeview(f, columns=cols, show="headings",
                                     style="Dark.Treeview", height=22)
        for c, w in zip(cols, [200, 100, 100, 120]):
            self.rpt_tree.heading(c, text=c)
            self.rpt_tree.column(c, width=w, anchor="center")
        self.rpt_tree.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        self._rpt_count = tk.Label(f, text="", font=("Segoe UI", 9),
                                   bg=COLOR_BG, fg=COLOR_SUBTEXT)
        self._rpt_count.pack(anchor="e", padx=16)

    def _update_class_combo(self):
        df = load_attendance_df()
        classes = ["Tất cả"] + sorted(df["Class"].dropna().unique().tolist()) if not df.empty else ["Tất cả"]
        self._cls_combo["values"] = classes

    def _preview_report(self):
        from database import filter_attendance
        df = filter_attendance(
            self._rpt_from.get() or None,
            self._rpt_to.get()   or None,
            self._rpt_cls.get(),
        )
        for row in self.rpt_tree.get_children():
            self.rpt_tree.delete(row)
        for _, r in df.iterrows():
            self.rpt_tree.insert("", "end", values=(r["Name"], r["Class"], r["Time"], r["Date"]))
        self._rpt_count.config(text=f"Tổng: {len(df)} bản ghi")

    def _export_excel(self):
        ok, msg = export_to_excel(
            date_from=self._rpt_from.get() or None,
            date_to=self._rpt_to.get()     or None,
            class_=self._rpt_cls.get(),
        )
        (messagebox.showinfo if ok else messagebox.showerror)("Xuất Excel", msg)

    # ─── Sự kiện chung ───────────────────────────────────────────
    def _on_tab_change(self, event):
        tab = event.widget.tab(event.widget.select(), "text").strip()
        if "Dashboard" in tab:
            self._refresh_dashboard()
        if "Báo cáo" in tab:
            self._update_class_combo()
            self._preview_report()
        if "Học sinh" in tab:
            self._refresh_students()

    def _do_empty_csv(self):
        if messagebox.askyesno("Xác nhận", "Xóa toàn bộ dữ liệu điểm danh?"):
            empty_csv()
            for row in self.attend_tree.get_children():
                self.attend_tree.delete(row)

    # ─── Camera callback ─────────────────────────────────────────
    def _on_frame(self, img_bgr, recognitions):
        self.root.after(0, self._update_gui, img_bgr, recognitions)

    def _update_gui(self, img_bgr, recognitions):
        # Cập nhật video
        resized    = cv2.resize(img_bgr, (CANVAS_WIDTH, CANVAS_HEIGHT))
        rgba       = cv2.cvtColor(resized, cv2.COLOR_BGR2RGBA)
        self.imgtk = ImageTk.PhotoImage(image=Image.fromarray(rgba))
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.imgtk)

        # Cập nhật bảng điểm danh (chỉ thêm bản ghi mới, không xóa toàn bộ)
        if recognitions:
            existing_names = {
                self.attend_tree.item(i)["values"][0]
                for i in self.attend_tree.get_children()
            }
            today = datetime.now().strftime("%Y-%m-%d")
            for name, cls, time_, date in recognitions:
                if name != "Unknown" and name not in existing_names and date == today:
                    self.attend_tree.insert("", 0, values=(name, cls, time_))
                    existing_names.add(name)

        # Status
        n = len([r for r in recognitions if r[0] != "Unknown"]) if recognitions else 0
        self._status_lbl.config(
            text=f"🟢 Camera OK  |  Phát hiện: {len(recognitions)} mặt  |  Nhận diện: {n} người"
        )

    # ─── Vòng đời ────────────────────────────────────────────────
    def run(self):
        t = threading.Thread(target=self.worker.start, daemon=True)
        t.start()
        self.root.mainloop()
        self.worker.stop()
        self.cap.release()
        cv2.destroyAllWindows()