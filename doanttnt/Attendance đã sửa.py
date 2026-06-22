import cv2
import face_recognition
import os
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from PIL import ImageTk, Image
import winsound  
import mediapipe as mp
import threading
import os
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
import tensorflow as tf
import time  

# ==========================================
# 1. CẤU HÌNH PHẦN CỨNG & THƯ VIỆN AI
# ==========================================
# Tối ưu hóa bộ nhớ GPU
physical_devices = tf.config.experimental.list_physical_devices('GPU')
if len(physical_devices) > 0:
    tf.config.experimental.set_memory_growth(physical_devices[0], True)
    
frame_counter = 0
last_attendance = {}  # Bộ nhớ đệm chống trùng điểm danh

# Khởi tạo MediaPipe Face Detection (Mô hình phát hiện khuôn mặt siêu nhẹ)
mp_face_detection = mp.solutions.face_detection
face_detection = mp_face_detection.FaceDetection(min_detection_confidence=0.5)

# Định vị chính xác đường dẫn thư mục và file dữ liệu
BASE_DIR = Path(__file__).resolve().parent
IMAGE_DIR = BASE_DIR / 'Pe'
CSV_PATH = BASE_DIR / 'Attendance.csv'

# ==========================================
# 2. HÀM QUẢN LÝ TỆP DỮ LIỆU (CSV / EXCEL)
# ==========================================
def empty_csv():
    """Khởi tạo hoặc làm trống file CSV điểm danh với hàng tiêu đề chuẩn"""
    try:
        with open(CSV_PATH, mode='w', encoding='utf-8') as file:
            file.write('Name,Class,Time,Date\n')
        print("🔄 Đã khởi tạo mới file Attendance.csv")
    except PermissionError:
        print("❌ LỖI: Không thể khởi tạo file do Attendance.csv đang mở trong Excel!")

def markAttendance(name, class_):
    """Ghi nhận điểm danh vào file CSV và phát âm thanh báo hiệu (Chống trùng theo ngày)"""
    global last_attendance
    now = datetime.now()
    current_date = now.strftime('%Y-%m-%d')
    current_time = now.strftime('%H:%M:%S')
    
    # Tạo key chống trùng (Mỗi người chỉ được điểm danh 1 lần duy nhất trong ngày)
    attendance_key = f"{name}_{current_date}"
    if attendance_key in last_attendance:
        return  # Đã điểm danh rồi thì bỏ qua hoàn toàn

    last_attendance[attendance_key] = now

    print(f"\n==================================================")
    print(f"🔥 THÀNH CÔNG: Điểm danh [{name}] - Lớp [{class_}]")
    print(f"==================================================")

    try:
        # Ghi file kèm ép dữ liệu xuống đĩa cứng ngay lập tức (Tránh mất mát dữ liệu)
        with open(CSV_PATH, mode='a', encoding='utf-8') as file:
            file.write(f'{name},{class_},{current_time},{current_date}\n')
            file.flush()
            os.fsync(file.fileno())
        
        # Phát tiếng beep trên một luồng ẩn riêng biệt để không gây đứng camera
        threading.Thread(target=lambda: winsound.Beep(1000, 150), daemon=True).start()
    except PermissionError:
        print("\n❌ LỖI GHI FILE: Bạn đang mở file 'Attendance.csv' bằng Excel!")
        print("👉 Vui lòng ĐÓNG CỬA SỔ EXCEL lại để hệ thống tiếp tục lưu dữ liệu.")
    except Exception as e:
        print(f"❌ Lỗi hệ thống khi ghi file: {e}")

# Đảm bảo file CSV luôn tồn tại trước khi chạy chương trình
if not CSV_PATH.exists():
    empty_csv()

# ==========================================
# 3. TRÍCH XUẤT MÃ HÓA KHUÔN MẶT ĐẦU VÀO
# ==========================================
images = []
classNames = []
if IMAGE_DIR.exists():
    for cl in os.listdir(IMAGE_DIR):
        curImg = cv2.imread(str(IMAGE_DIR / cl))
        if curImg is not None:
            images.append(curImg)
            # Hỗ trợ NHIỀU ảnh mẫu/người: đặt tên file dạng "Ten_1.jpg", "Ten_2.jpg"...
            # (hậu tố số ở cuối sẽ tự bị loại bỏ khi gom nhóm)
            base_name = os.path.splitext(cl)[0]
            parts = base_name.rsplit('_', 1)
            if len(parts) == 2 and parts[1].isdigit():
                base_name = parts[0]
            classNames.append(base_name)

def findEncodings(images, names):
    """Mã hóa từng ảnh, sau đó GOM NHÓM theo tên người và lấy TRUNG BÌNH
    các vector encoding nếu một người có nhiều ảnh mẫu -> tăng độ chính xác."""
    encodings_by_name = {}
    for img, name in zip(images, names):
        imgRGB = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        results = face_detection.process(imgRGB)
        if results.detections:
            detection = results.detections[0]  # Chỉ lấy khuôn mặt rõ nhất trong ảnh mẫu
            bboxC = detection.location_data.relative_bounding_box
            ih, iw, _ = img.shape
            x1 = int(bboxC.xmin * iw)
            y1 = int(bboxC.ymin * ih)
            width = int(bboxC.width * iw)
            height = int(bboxC.height * ih)

            top, right, bottom, left = y1, x1 + width, y1 + height, x1
            encoded_faces = face_recognition.face_encodings(imgRGB, [(top, right, bottom, left)])
            if len(encoded_faces) > 0:
                encodings_by_name.setdefault(name, []).append(encoded_faces[0])
        else:
            print(f"⚠️ Không phát hiện được khuôn mặt trong ảnh mẫu của '{name}', bỏ qua ảnh này.")

    final_names = []
    final_encodings = []
    for name, enc_list in encodings_by_name.items():
        avg_encoding = np.mean(enc_list, axis=0)  # Trung bình các ảnh mẫu cùng 1 người
        final_names.append(name)
        final_encodings.append(avg_encoding)
        if len(enc_list) > 1:
            print(f"📸 '{name}': đã gộp {len(enc_list)} ảnh mẫu để tăng độ chính xác.")

    return final_encodings, final_names

print("⏳ Đang mã hóa dữ liệu khuôn mặt mẫu...")
encoded_face_train, classNames = findEncodings(images, classNames)
print(f"✅ Mã hóa hoàn tất. Đã nạp dữ liệu của {len(encoded_face_train)} người.")

# ==========================================
# 4. GIAO DIỆN ĐỒ HỌA TKINTER GUI
# ==========================================
root = tk.Tk()
root.title("Attendance Checker - Optimized Version")

# Menu Bar
menubar = tk.Menu(root)
filemenu = tk.Menu(menubar, tearoff=0)
filemenu.add_command(label="Empty CSV", command=empty_csv)
filemenu.add_separator()
filemenu.add_command(label="Exit", command=root.quit)
menubar.add_cascade(label="File", menu=filemenu)
root.config(menu=menubar)

CANVAS_WIDTH, CANVAS_HEIGHT = 800, 450
canvas = tk.Canvas(root, width=CANVAS_WIDTH, height=CANVAS_HEIGHT)
canvas.pack()

attendance_label = tk.Label(root, text="Attendance Checking...", font=("Helvetica", 20))
attendance_label.pack(pady=10)

tree = ttk.Treeview(root)
tree["columns"] = ("Name", "Class", "Time", "Date")
tree.column("#0", width=50)
tree.column("Name", width=120)
tree.column("Class", width=100)
tree.column("Time", width=100)
tree.column("Date", width=100)
tree.heading("#0", text="Index")
tree.heading("Name", text="Name")
tree.heading("Class", text="Class")
tree.heading("Time", text="Time")
tree.heading("Date", text="Date")
tree.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

# Khởi tạo luồng Camera chuẩn HD
cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

imgtk = None

def update_gui(img_pil, current_recognitions):
    """Hàm chạy trên Main Thread để cập nhật UI mượt mà"""
    global imgtk
    if current_recognitions:
        for item in tree.get_children():
            tree.delete(item)
        for rec in current_recognitions:
            tree.insert('', 'end', values=rec)

    imgtk = ImageTk.PhotoImage(image=img_pil)
    canvas.create_image(0, 0, anchor=tk.NW, image=imgtk)

# ==========================================
# 5. TIẾN TRÌNH XỬ LÝ NHẬN DIỆN NGẦM (THỜI GIAN THỰC)
# ==========================================
def recognition_thread_func():
    global frame_counter
    # Lưu cache thông tin khung hình trước để kế thừa hiển thị (Giảm tải thuật toán tính toán nặng)
    last_names, last_classes, last_colors = [], [], []
    
    while True:
        success, img = cap.read()
        if not success:
            time.sleep(0.01)
            continue
            
        frame_counter += 1

        # TỐI ƯU CỐT LÕI: Hạ độ phân giải tính toán xuống 0.25 (Từ 1280x720 về 320x180) giúp MediaPipe chạy siêu tốc
        small_img = cv2.resize(img, (0, 0), fx=0.25, fy=0.25)
        imgRGB = cv2.cvtColor(small_img, cv2.COLOR_BGR2RGB)
        
        results = face_detection.process(imgRGB)
        current_frame_recognitions = []

        if results.detections:
            # GIẢM TẢI: Chỉ chạy face_recognition nặng nề sau mỗi 6 frames camera
            run_recognition = (frame_counter % 6 == 0) or (not last_names)
            
            temp_names, temp_classes, temp_colors = [], [], []

            for idx, detection in enumerate(results.detections):
                bboxC = detection.location_data.relative_bounding_box
                ih, iw, _ = small_img.shape
                x1 = int(bboxC.xmin * iw)
                y1 = int(bboxC.ymin * ih)
                width = int(bboxC.width * iw)
                height = int(bboxC.height * ih)
                
                top, left = max(0, y1), max(0, x1)
                bottom, right = min(ih, y1 + height), min(iw, x1 + width)

                # Quy đổi tọa độ khuôn mặt sang ẢNH GỐC độ phân giải đầy đủ (x4)
                # để mã hóa khuôn mặt từ ảnh nét, KHÔNG dùng ảnh đã bị thu nhỏ
                X1_full = max(0, x1 * 4)
                Y1_full = max(0, y1 * 4)
                bottom_full = min(img.shape[0], (y1 + height) * 4)
                right_full = min(img.shape[1], (x1 + width) * 4)

                name = "Unknown"
                class_ = "Unknown"
                color = (0, 0, 255)  # Đỏ (Cảnh báo chưa nhận dạng)

                if run_recognition:
                    # Mã hóa từ ẢNH GỐC HD (không phải ảnh nhỏ) để tăng độ chính xác
                    imgRGB_full = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                    encoded_faces = face_recognition.face_encodings(
                        imgRGB_full, [(Y1_full, right_full, bottom_full, X1_full)]
                    )
                    if len(encoded_faces) > 0 and len(encoded_face_train) > 0:
                        encoded_face = encoded_faces[0]
                        face_distances = face_recognition.face_distance(encoded_face_train, encoded_face)
                        match_index = np.argmin(face_distances)
                        
                        # Thiết lập ngưỡng chính xác (Độ lệch nhỏ hơn 0.45 mới nhận diện)
                        if face_distances[match_index] < 0.45: 
                            name_class = classNames[match_index]
                            if "_" in name_class:
                                name, class_ = name_class.split('_', 1)
                            else:
                                name = name_class
                            color = (0, 255, 0)  # Xanh lá (Hợp lệ)
                            
                            markAttendance(name, class_)
                    
                    temp_names.append(name)
                    temp_classes.append(class_)
                    temp_colors.append(color)
                else:
                    # Tận dụng thông tin lưu ở khung hình trước để hiển thị liên tục
                    if idx < len(last_names):
                        name = last_names[idx]
                        class_ = last_classes[idx]
                        color = last_colors[idx]
                    temp_names.append(name)
                    temp_classes.append(class_)
                    temp_colors.append(color)

                # KHÔI PHỤC TỌA ĐỘ 1:1: Nhân ngược lại 4 lần để vẽ khung khớp chuẩn xác lên ảnh gốc HD
                X1, Y1, W, H = x1 * 4, y1 * 4, width * 4, height * 4
                cv2.rectangle(img, (X1, Y1), (X1 + W, Y1 + H), color, 2)
                cv2.rectangle(img, (X1, Y1 + H - 35), (X1 + W, Y1 + H), color, cv2.FILLED)
                cv2.putText(img, name, (X1 + 6, Y1 + H - 6), cv2.FONT_HERSHEY_COMPLEX, 0.8, (255, 255, 255), 2)
                
                current_time = datetime.now().strftime('%H:%M:%S')
                current_date = datetime.now().strftime('%Y-%m-%d')
                current_frame_recognitions.append((name, class_, current_time, current_date))

            if run_recognition:
                last_names, last_classes, last_colors = temp_names, temp_classes, temp_colors
        else:
            last_names, last_classes, last_colors = [], [], []

        # Đồng bộ hóa kích thước khung hình hiển thị lên giao diện Canvas
        
        img_resized = cv2.resize(img, (CANVAS_WIDTH, CANVAS_HEIGHT))
        cv2image = cv2.cvtColor(img_resized, cv2.COLOR_BGR2RGBA)
        img_pil = Image.fromarray(cv2image)
        
        root.after(0, update_gui, img_pil, current_frame_recognitions)
        time.sleep(0.01)

# Khởi chạy luồng xử lý nhận diện độc lập
recognition_thread = threading.Thread(target=recognition_thread_func, daemon=True)
recognition_thread.start()

# Vòng lặp chính của GUI
root.mainloop()

# Giải phóng tài nguyên hệ thống khi tắt ứng dụng
cap.release()
cv2.destroyAllWindows()