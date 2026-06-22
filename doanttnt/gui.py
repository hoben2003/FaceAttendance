"""
gui.py
=======
Giao diện đồ họa Tkinter cho hệ thống điểm danh khuôn mặt.

Class AttendanceApp chỉ chịu trách nhiệm hiển thị - mọi logic nhận diện
nằm trong camera_worker.py, mọi logic lưu trữ/xuất báo cáo nằm trong
database.py. Nhờ vậy nếu cần đổi giao diện (vd. sang web) thì 2 module
kia không cần sửa gì.
"""
import threading

import cv2
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import ImageTk, Image

from config import CANVAS_WIDTH, CANVAS_HEIGHT, CAMERA_WIDTH, CAMERA_HEIGHT
from database import empty_csv, export_to_excel
from camera_worker import RecognitionWorker


class AttendanceApp:
    def __init__(self, encoded_face_train, class_names, face_detection):
        self.root = tk.Tk()
        self.root.title("Attendance Checker - Optimized Version")
        self.imgtk = None  # Giữ tham chiếu ảnh hiện tại để tránh bị garbage-collect

        self._build_menu()
        self._build_widgets()

        self.cap = cv2.VideoCapture(0)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)

        self.worker = RecognitionWorker(
            self.cap, face_detection, encoded_face_train, class_names,
            update_callback=self._on_frame_update,
        )

    # ----------------- Xây dựng giao diện -----------------
    def _build_menu(self):
        menubar = tk.Menu(self.root)
        filemenu = tk.Menu(menubar, tearoff=0)
        filemenu.add_command(label="Làm trống CSV", command=empty_csv)
        filemenu.add_command(label="Xuất Excel", command=self._handle_export_excel)
        filemenu.add_separator()
        filemenu.add_command(label="Thoát", command=self.root.quit)
        menubar.add_cascade(label="File", menu=filemenu)
        self.root.config(menu=menubar)

    def _build_widgets(self):
        self.canvas = tk.Canvas(self.root, width=CANVAS_WIDTH, height=CANVAS_HEIGHT)
        self.canvas.pack()

        self.attendance_label = tk.Label(
            self.root, text="Attendance Checking...", font=("Helvetica", 20)
        )
        self.attendance_label.pack(pady=10)

        self.tree = ttk.Treeview(self.root)
        self.tree["columns"] = ("Name", "Class", "Time", "Date")
        self.tree.column("#0", width=50)
        for col, w in (("Name", 120), ("Class", 100), ("Time", 100), ("Date", 100)):
            self.tree.column(col, width=w)
            self.tree.heading(col, text=col)
        self.tree.heading("#0", text="Index")
        self.tree.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

    # ----------------- Xử lý sự kiện -----------------
    def _handle_export_excel(self):
        """Xử lý khi người dùng bấm File > Xuất Excel."""
        success = export_to_excel()
        if success:
            messagebox.showinfo("Xuất Excel", "Đã xuất file Attendance.xlsx thành công!")
        else:
            messagebox.showerror(
                "Xuất Excel",
                "Xuất file thất bại (có thể chưa có dữ liệu hoặc file đang mở). "
                "Xem cửa sổ Terminal/Console để biết chi tiết.",
            )

    def _on_frame_update(self, img_bgr, recognitions):
        """Callback chạy từ luồng camera (worker thread) -> đẩy việc update UI
        về MAIN THREAD bằng root.after() để Tkinter không bị lỗi đa luồng."""
        self.root.after(0, self._update_gui, img_bgr, recognitions)

    def _update_gui(self, img_bgr, recognitions):
        if recognitions:
            for item in self.tree.get_children():
                self.tree.delete(item)
            for rec in recognitions:
                self.tree.insert('', 'end', values=rec)

        img_resized = cv2.resize(img_bgr, (CANVAS_WIDTH, CANVAS_HEIGHT))
        cv2image = cv2.cvtColor(img_resized, cv2.COLOR_BGR2RGBA)
        img_pil = Image.fromarray(cv2image)
        self.imgtk = ImageTk.PhotoImage(image=img_pil)
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.imgtk)

    # ----------------- Vòng đời ứng dụng -----------------
    def run(self):
        thread = threading.Thread(target=self.worker.start, daemon=True)
        thread.start()
        self.root.mainloop()

        # Dọn dẹp tài nguyên khi đóng cửa sổ
        self.worker.stop()
        self.cap.release()
        cv2.destroyAllWindows()
