"""
gui.py
=======
Giao diện đồ họa Tkinter – phiên bản nâng cấp (dark theme, modern UI).

Class AttendanceApp chỉ chịu trách nhiệm hiển thị - mọi logic nhận diện
nằm trong camera_worker.py, mọi logic lưu trữ/xuất báo cáo nằm trong
database.py.
"""
import threading
import time
from datetime import datetime

import cv2
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import ImageTk, Image

from config import CANVAS_WIDTH, CANVAS_HEIGHT, CAMERA_WIDTH, CAMERA_HEIGHT
from database import empty_csv, export_to_excel, load_attendance_df
from camera_worker import RecognitionWorker

# ── Bảng màu dark theme ──────────────────────────────────────────────────────
BG_DARK      = "#0f1117"   # Nền chính
BG_CARD      = "#1a1d27"   # Card / panel
BG_HEADER    = "#12151e"   # Header bar
ACCENT       = "#4f8ef7"   # Xanh dương accent
ACCENT_GREEN = "#22c55e"   # Xanh lá (check-in thành công)
ACCENT_RED   = "#ef4444"   # Đỏ (cảnh báo / Unknown)
TEXT_PRIMARY = "#f1f5f9"   # Chữ chính
TEXT_MUTED   = "#64748b"   # Chữ mờ
BORDER       = "#2a2d3a"   # Viền nhẹ

FONT_TITLE   = ("Segoe UI", 22, "bold")
FONT_SUB     = ("Segoe UI", 11)
FONT_LABEL   = ("Segoe UI", 10)
FONT_MONO    = ("Consolas", 10)
FONT_STAT    = ("Segoe UI", 18, "bold")


class AttendanceApp:
    def __init__(self, encoded_face_train, class_names, face_detection):
        self.root = tk.Tk()
        self.root.title("FaceID Attendance System")
        self.root.configure(bg=BG_DARK)
        self.root.resizable(True, True)
        self.imgtk = None
        self._total_today = 0
        self._session_count = 0
        self._start_time = time.time()

        self._apply_ttk_theme()
        self._build_layout()

        self.cap = cv2.VideoCapture(0)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)

        self.worker = RecognitionWorker(
            self.cap, face_detection, encoded_face_train, class_names,
            update_callback=self._on_frame_update,
        )

        # Đồng hồ & uptime
        self._tick()

    # ── TTK Theme ─────────────────────────────────────────────────────────────
    def _apply_ttk_theme(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure(".", background=BG_DARK, foreground=TEXT_PRIMARY,
                        font=FONT_LABEL, borderwidth=0)

        # Treeview
        style.configure("Attendance.Treeview",
                        background=BG_CARD,
                        fieldbackground=BG_CARD,
                        foreground=TEXT_PRIMARY,
                        rowheight=32,
                        font=FONT_LABEL)
        style.configure("Attendance.Treeview.Heading",
                        background=BG_HEADER,
                        foreground=ACCENT,
                        font=("Segoe UI", 10, "bold"),
                        relief="flat")
        style.map("Attendance.Treeview",
                  background=[("selected", "#2a3a5c")],
                  foreground=[("selected", TEXT_PRIMARY)])
        style.map("Attendance.Treeview.Heading", relief=[("active", "flat")])

        # Scrollbar
        style.configure("Dark.Vertical.TScrollbar",
                        background=BG_CARD, troughcolor=BG_DARK,
                        arrowcolor=TEXT_MUTED, borderwidth=0)

        # Button
        style.configure("Accent.TButton",
                        background=ACCENT, foreground="#ffffff",
                        font=("Segoe UI", 10, "bold"),
                        padding=(14, 8), relief="flat")
        style.map("Accent.TButton",
                  background=[("active", "#3b6fd4"), ("pressed", "#2d54a8")])

        style.configure("Danger.TButton",
                        background="#374151", foreground=TEXT_PRIMARY,
                        font=("Segoe UI", 10),
                        padding=(14, 8), relief="flat")
        style.map("Danger.TButton",
                  background=[("active", "#4b5563")])

    # ── Layout ────────────────────────────────────────────────────────────────
    def _build_layout(self):
        # ── Header bar ──────────────────────────────────────────────────────
        header = tk.Frame(self.root, bg=BG_HEADER, height=60)
        header.pack(fill=tk.X, side=tk.TOP)
        header.pack_propagate(False)

        tk.Label(header, text="⬡  FaceID Attendance",
                 font=FONT_TITLE, bg=BG_HEADER, fg=TEXT_PRIMARY).pack(side=tk.LEFT, padx=20, pady=12)

        # Đồng hồ bên phải header
        self.clock_label = tk.Label(header, text="", font=("Segoe UI", 13),
                                    bg=BG_HEADER, fg=TEXT_MUTED)
        self.clock_label.pack(side=tk.RIGHT, padx=20)

        # ── Body: camera (trái) + sidebar (phải) ────────────────────────────
        body = tk.Frame(self.root, bg=BG_DARK)
        body.pack(fill=tk.BOTH, expand=True, padx=12, pady=(8, 0))

        self._build_camera_panel(body)
        self._build_sidebar(body)

        # ── Status bar dưới cùng ────────────────────────────────────────────
        self._build_statusbar()

    def _build_camera_panel(self, parent):
        cam_frame = tk.Frame(parent, bg=BG_CARD, bd=0,
                             highlightbackground=BORDER, highlightthickness=1)
        cam_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 6), pady=4)

        # Label trên camera
        top_bar = tk.Frame(cam_frame, bg=BG_CARD, height=32)
        top_bar.pack(fill=tk.X)
        tk.Label(top_bar, text="● LIVE", font=("Segoe UI", 9, "bold"),
                 bg=BG_CARD, fg=ACCENT_RED).pack(side=tk.LEFT, padx=10, pady=6)
        self.fps_label = tk.Label(top_bar, text="FPS: --",
                                  font=FONT_MONO, bg=BG_CARD, fg=TEXT_MUTED)
        self.fps_label.pack(side=tk.RIGHT, padx=10)

        self.canvas = tk.Canvas(cam_frame, width=CANVAS_WIDTH, height=CANVAS_HEIGHT,
                                bg="#000000", highlightthickness=0)
        self.canvas.pack(padx=6, pady=(0, 6))

        # Trạng thái nhận diện dưới camera
        self.detect_label = tk.Label(cam_frame,
                                     text="Đang khởi động camera...",
                                     font=("Segoe UI", 10), bg=BG_CARD, fg=TEXT_MUTED)
        self.detect_label.pack(pady=(0, 8))

    def _build_sidebar(self, parent):
        sidebar = tk.Frame(parent, bg=BG_DARK, width=320)
        sidebar.pack(side=tk.RIGHT, fill=tk.Y, padx=(6, 0), pady=4)
        sidebar.pack_propagate(False)

        # ── Thống kê nhanh (3 card) ─────────────────────────────────────────
        stats_frame = tk.Frame(sidebar, bg=BG_DARK)
        stats_frame.pack(fill=tk.X, pady=(0, 10))

        self.stat_today   = self._stat_card(stats_frame, "Hôm nay",   "0")
        self.stat_session = self._stat_card(stats_frame, "Phiên này", "0")
        self.stat_uptime  = self._stat_card(stats_frame, "Uptime",    "00:00")

        for card in (self.stat_today[0], self.stat_session[0], self.stat_uptime[0]):
            card.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=3)

        # ── Log điểm danh ───────────────────────────────────────────────────
        log_header = tk.Frame(sidebar, bg=BG_DARK)
        log_header.pack(fill=tk.X, pady=(0, 4))
        tk.Label(log_header, text="Nhật ký điểm danh",
                 font=("Segoe UI", 11, "bold"), bg=BG_DARK, fg=TEXT_PRIMARY).pack(side=tk.LEFT)
        self.badge_label = tk.Label(log_header, text="0",
                                    font=("Segoe UI", 9, "bold"),
                                    bg=ACCENT, fg="white", padx=8, pady=2)
        self.badge_label.pack(side=tk.RIGHT)

        tree_wrap = tk.Frame(sidebar, bg=BG_CARD,
                             highlightbackground=BORDER, highlightthickness=1)
        tree_wrap.pack(fill=tk.BOTH, expand=True)

        self.tree = ttk.Treeview(tree_wrap, style="Attendance.Treeview",
                                 show="headings", selectmode="browse")
        self.tree["columns"] = ("Name", "Class", "Time", "Date")
        col_cfg = [("Name", 100), ("Class", 70), ("Time", 75), ("Date", 85)]
        for col, w in col_cfg:
            self.tree.column(col, width=w, anchor="center")
            self.tree.heading(col, text=col)

        vsb = ttk.Scrollbar(tree_wrap, orient="vertical",
                             command=self.tree.yview,
                             style="Dark.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.pack(fill=tk.BOTH, expand=True)

        # Tag màu cho hàng Unknown
        self.tree.tag_configure("unknown", foreground=ACCENT_RED)
        self.tree.tag_configure("known",   foreground=ACCENT_GREEN)

        # ── Nút hành động ───────────────────────────────────────────────────
        btn_frame = tk.Frame(sidebar, bg=BG_DARK)
        btn_frame.pack(fill=tk.X, pady=(8, 4))

        ttk.Button(btn_frame, text="📥  Xuất Excel",
                   style="Accent.TButton",
                   command=self._handle_export_excel).pack(side=tk.LEFT, expand=True,
                                                           fill=tk.X, padx=(0, 4))
        ttk.Button(btn_frame, text="🗑  Làm trống",
                   style="Danger.TButton",
                   command=self._handle_clear).pack(side=tk.LEFT, expand=True,
                                                    fill=tk.X, padx=(4, 0))

    def _stat_card(self, parent, label_text, init_val):
        """Tạo 1 card thống kê nhỏ, trả về (frame, value_label)."""
        card = tk.Frame(parent, bg=BG_CARD,
                        highlightbackground=BORDER, highlightthickness=1)
        tk.Label(card, text=label_text,
                 font=("Segoe UI", 8), bg=BG_CARD, fg=TEXT_MUTED).pack(pady=(8, 0))
        val = tk.Label(card, text=init_val,
                       font=FONT_STAT, bg=BG_CARD, fg=ACCENT)
        val.pack(pady=(0, 8))
        return card, val

    def _build_statusbar(self):
        bar = tk.Frame(self.root, bg=BG_HEADER, height=28)
        bar.pack(fill=tk.X, side=tk.BOTTOM)
        bar.pack_propagate(False)

        self.status_label = tk.Label(bar, text="Hệ thống sẵn sàng",
                                     font=("Segoe UI", 9), bg=BG_HEADER, fg=TEXT_MUTED)
        self.status_label.pack(side=tk.LEFT, padx=12)

        self.cam_status = tk.Label(bar, text="◉ Camera đang kết nối...",
                                   font=("Segoe UI", 9), bg=BG_HEADER, fg=ACCENT_RED)
        self.cam_status.pack(side=tk.RIGHT, padx=12)

    # ── Callbacks & update ────────────────────────────────────────────────────
    def _on_frame_update(self, img_bgr, recognitions):
        self.root.after(0, self._update_gui, img_bgr, recognitions)

    def _update_gui(self, img_bgr, recognitions):
        # Camera
        img_resized = cv2.resize(img_bgr, (CANVAS_WIDTH, CANVAS_HEIGHT))
        cv2image = cv2.cvtColor(img_resized, cv2.COLOR_BGR2RGBA)
        img_pil = Image.fromarray(cv2image)
        self.imgtk = ImageTk.PhotoImage(image=img_pil)
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.imgtk)

        # Status camera
        self.cam_status.config(text="◉ Camera đang hoạt động", fg=ACCENT_GREEN)

        if recognitions:
            # Xoá cũ, thêm mới
            for item in self.tree.get_children():
                self.tree.delete(item)

            new_names = set()
            for rec in recognitions:
                name, cls, t, d = rec
                tag = "unknown" if name == "Unknown" else "known"
                self.tree.insert("", "end", values=(name, cls, t, d), tags=(tag,))
                if name != "Unknown":
                    new_names.add(name)

            # Cập nhật detect label
            known = [r for r in recognitions if r[0] != "Unknown"]
            if known:
                names = ", ".join(r[0] for r in known)
                self.detect_label.config(text=f"✓ Đã nhận diện: {names}", fg=ACCENT_GREEN)
                self._session_count = max(self._session_count, len(known))
            else:
                self.detect_label.config(text="Đang tìm kiếm khuôn mặt...", fg=TEXT_MUTED)

            # Cập nhật badge
            self.badge_label.config(text=str(len(self.tree.get_children())))

            # Cập nhật stat session
            self.stat_session[1].config(text=str(self._session_count))

        # Cập nhật stat "hôm nay" từ DB
        try:
            df = load_attendance_df()
            today = datetime.now().strftime('%Y-%m-%d')
            today_count = len(df[df['Date'] == today]) if not df.empty and 'Date' in df.columns else 0
            self.stat_today[1].config(text=str(today_count))
        except Exception:
            pass

    def _tick(self):
        """Cập nhật đồng hồ và uptime mỗi giây."""
        now_str = datetime.now().strftime("%d/%m/%Y   %H:%M:%S")
        self.clock_label.config(text=now_str)

        elapsed = int(time.time() - self._start_time)
        h, r = divmod(elapsed, 3600)
        m, s = divmod(r, 60)
        uptime = f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"
        self.stat_uptime[1].config(text=uptime)

        self.root.after(1000, self._tick)

    # ── Xử lý nút ─────────────────────────────────────────────────────────────
    def _handle_export_excel(self):
        self.status_label.config(text="Đang xuất Excel...", fg=ACCENT)
        success = export_to_excel()
        if success:
            self.status_label.config(text="✓ Đã xuất Attendance.xlsx thành công", fg=ACCENT_GREEN)
            messagebox.showinfo("Xuất Excel", "Đã xuất file Attendance.xlsx thành công!")
        else:
            self.status_label.config(text="✗ Xuất Excel thất bại", fg=ACCENT_RED)
            messagebox.showerror(
                "Xuất Excel",
                "Xuất file thất bại (có thể chưa có dữ liệu hoặc file đang mở).\n"
                "Xem Terminal để biết chi tiết.",
            )

    def _handle_clear(self):
        if messagebox.askyesno("Xác nhận", "Bạn có chắc muốn XÓA TOÀN BỘ dữ liệu điểm danh?"):
            ok = empty_csv()
            if ok:
                for item in self.tree.get_children():
                    self.tree.delete(item)
                self.badge_label.config(text="0")
                self.stat_today[1].config(text="0")
                self._session_count = 0
                self.stat_session[1].config(text="0")
                self.status_label.config(text="✓ Đã làm trống dữ liệu điểm danh", fg=ACCENT_GREEN)

    # ── Vòng đời ──────────────────────────────────────────────────────────────
    def run(self):
        thread = threading.Thread(target=self.worker.start, daemon=True)
        thread.start()
        self.root.mainloop()

        self.worker.stop()
        self.cap.release()
        cv2.destroyAllWindows()