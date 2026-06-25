
import cv2
import face_recognition
import os
import numpy as np
import pandas as pd
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from PIL import ImageTk, Image
import winsound  
import mediapipe as mp
import threading
import tensorflow as tf
import time  # Thêm thư viện time để tạo khoảng nghỉ nhỏ cho CPU tránh lag

# Cấu hình GPU tránh tràn bộ nhớ
physical_devices = tf.config.experimental.list_physical_devices('GPU')
if len(physical_devices) > 0:
    tf.config.experimental.set_memory_growth(physical_devices[0], True)
    
frame_counter = 0

# Khởi tạo MediaPipe Face Detection
mp_face_detection = mp.solutions.face_detection
mp_drawing = mp.solutions.drawing_utils
face_detection = mp_face_detection.FaceDetection(min_detection_confidence=0.5)

# Khởi tạo cửa sổ GUI chính
root = tk.Tk()
root.title("Attendance Checker")

def empty_csv():
    with open(Path(__file__).with_name('Attendance.csv'), mode='w') as file:
        file.write('Name,Class,Time,Date\n')

# Menu bar
menubar = tk.Menu(root)
filemenu = tk.Menu(menubar, tearoff=0)
filemenu.add_command(label="Empty CSV", command=empty_csv)
filemenu.add_separator()
filemenu.add_command(label="Exit", command=root.quit)
menubar.add_cascade(label="File", menu=filemenu)
root.config(menu=menubar)

# Tải và tiền xử lý ảnh mẫu trong thư mục 'Pe'
path = Path(__file__).resolve().parent / 'Pe'
images = []
classNames = []
if os.path.exists(path):
    mylist = os.listdir(path)
    for cl in mylist:
        curImg = cv2.imread(f'{path}/{cl}')
        if curImg is not None:
            images.append(curImg)
            classNames.append(os.path.splitext(cl)[0])

def findEncodings(images):
    encodeList = []
    for img in images:
        imgRGB = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        results = face_detection.process(imgRGB)
        if results.detections:
            for detection in results.detections:
                bboxC = detection.location_data.relative_bounding_box
                ih, iw, _ = img.shape
                bbox = int(bboxC.xmin * iw), int(bboxC.ymin * ih), \
                       int(bboxC.width * iw), int(bboxC.height * ih)
                x1, y1, width, height = bbox
                top, right, bottom, left = y1, x1 + width, y1 + height, x1
                
                encoded_faces = face_recognition.face_encodings(imgRGB, [(top, right, bottom, left)])
                if len(encoded_faces) > 0:
                    encodeList.append(encoded_faces[0])
    return encodeList

print("Mã hóa dữ liệu đầu vào...")
encoded_face_train = findEncodings(images)
print("Mã hóa hoàn tất.")

# Khởi tạo file CSV điểm danh
csv_path = Path(__file__).with_name('Attendance.csv')
if not csv_path.exists():
    empty_csv()

def markAttendance(name, class_):
    current_time = datetime.now().strftime('%H:%M:%S')
    current_date = datetime.now().strftime('%Y-%m-%d')
    unique_identifier = name

    print(f"Marking attendance for: {unique_identifier}, {class_}, {current_time}, {current_date}")

    try:
        script_dir = os.path.dirname(os.path.abspath(__file__))
        csv_file_path = os.path.join(script_dir, 'Attendance.csv')
        with open(csv_file_path, mode='a') as file:
            file.write(f'{unique_identifier},{class_},{current_time},{current_date}\n')
    except Exception as e:
        print(f"Error writing to CSV: {e}")

# ĐỊNH NGHĨA KÍCH THƯỚC GIAO DIỆN (Tỷ lệ góc rộng 16:9)
CANVAS_WIDTH = 800
CANVAS_HEIGHT = 450

# Khởi tạo các thành phần Tkinter widget
canvas = tk.Canvas(root, width=CANVAS_WIDTH, height=CANVAS_HEIGHT)
canvas.pack()

attendance_label = tk.Label(root, text="Attendance Checking...", font=("Helvetica", 20))
attendance_label.pack(pady=10)

tree = ttk.Treeview(root)
tree["columns"] = ("Name", "Class", "Time", "Date")
tree.column("#0", width=50)
tree.column("Name", width=100)
tree.column("Class", width=100)
tree.column("Time", width=100)
tree.column("Date", width=100)
tree.heading("#0", text="Index")
tree.heading("Name", text="Name")
tree.heading("Class", text="Class")
tree.heading("Time", text="Time")
tree.heading("Date", text="Date")
tree.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

# Khởi tạo camera và BẮT BUỘC cấu hình góc rộng chuẩn HD
cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

imgtk = None

def update_gui(img_pil, current_recognitions):
    global imgtk
    
    # Cập nhật danh sách hiển thị trên bảng Treeview
    if current_recognitions:
        for item in tree.get_children():
            tree.delete(item)
        for rec in current_recognitions:
            tree.insert('', 'end', values=rec)

    # Cập nhật khung hình camera lên Canvas
    imgtk = ImageTk.PhotoImage(image=img_pil)
    canvas.create_image(0, 0, anchor=tk.NW, image=imgtk)

def recognition_thread():
    global frame_counter
    while True:
        success, img = cap.read()
        if not success:
            time.sleep(0.01)
            continue
            
        frame_counter += 1

        # GIẢM LAG: Thu nhỏ tạm thời ảnh xuống 0.5 để AI tính toán siêu nhanh
        small_img = cv2.resize(img, (0, 0), fx=0.5, fy=0.5)
        imgRGB = cv2.cvtColor(small_img, cv2.COLOR_BGR2RGB)
        
        results = face_detection.process(imgRGB)
        current_frame_recognitions = []

        if results.detections:
            for detection in results.detections:
                bboxC = detection.location_data.relative_bounding_box
                ih, iw, _ = small_img.shape
                bbox = int(bboxC.xmin * iw), int(bboxC.ymin * ih), \
                       int(bboxC.width * iw), int(bboxC.height * ih)
                x1, y1, width, height = bbox
                top, right, bottom, left = y1, x1 + width, y1 + height, x1

                encoded_faces = face_recognition.face_encodings(imgRGB, [(top, right, bottom, left)])
                
                if len(encoded_faces) > 0 and len(encoded_face_train) > 0:
                    encoded_face = encoded_faces[0]
                    face_distances = face_recognition.face_distance(encoded_face_train, encoded_face)
                    match_index = np.argmin(face_distances)
                    
                    # SIẾT CHẶT NGƯỠNG: Hạ xuống 0.45 để loại bỏ việc nhận diện khi khuất mặt
                    if face_distances[match_index] < 0.45: 
                        name_class = classNames[match_index]
                        if "_" in name_class:
                            class_ = name_class.split('_')[1]
                            name = name_class.split('_')[0]
                        else:
                            class_ = "Unknown"
                            name = name_class
                        color = (0, 255, 0)  # Khung Xanh lá khi chuẩn mặt
                        
                        # Chỉ ghi file CSV và phát âm thanh khi vượt qua vòng kiểm duyệt gắt gao
                        markAttendance(name, class_)
                        root.after(0, lambda: winsound.Beep(1000, 150))
                    else:
                        name = "Unknown"
                        class_ = "Unknown"
                        color = (0, 0, 255)  # Khung Đỏ cảnh báo khi chưa rõ mặt

                    # Phóng to lại tọa độ nhân đôi (x2) để vẽ khớp lên khung hình gốc ban đầu
                    X1, Y1, W, H = x1 * 2, y1 * 2, width * 2, height * 2
                    cv2.rectangle(img, (X1, Y1), (X1 + W, Y1 + H), color, 2)
                    cv2.rectangle(img, (X1, Y1 + H - 35), (X1 + W, Y1 + H), color, cv2.FILLED)
                    cv2.putText(img, name, (X1 + 6, Y1 + H - 6), cv2.FONT_HERSHEY_COMPLEX, 0.8, (255, 255, 255), 2)
                    
                    current_time = datetime.now().strftime('%H:%M:%S')
                    current_date = datetime.now().strftime('%Y-%m-%d')
                    current_frame_recognitions.append((name, class_, current_time, current_date))

        # Khớp hình ảnh thực tế với kích thước màn hình giao diện Canvas
        img_resized = cv2.resize(img, (CANVAS_WIDTH, CANVAS_HEIGHT))
        cv2image = cv2.cvtColor(img_resized, cv2.COLOR_BGR2RGBA)
        img_pil = Image.fromarray(cv2image)
        
        # Đồng bộ gửi dữ liệu về Main thread xử lý vẽ giao diện
        root.after(0, update_gui, img_pil, current_frame_recognitions)
        
        # Nghỉ 10ms để CPU không bị nghẽn luồng xử lý hình ảnh liên tục (Fix hoàn toàn lag)
        time.sleep(0.01)

# Khởi động tiến trình nhận diện nền
recognition_thread = threading.Thread(target=recognition_thread, daemon=True)
recognition_thread.start()

# Chạy vòng lặp giao diện chính
root.mainloop()

# Giải phóng bộ nhớ webcam khi thoát ứng dụng
cap.release()
import cv2
import face_recognition
import os
import numpy as np
import pandas as pd
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from PIL import ImageTk, Image
import winsound  
import mediapipe as mp
import threading
import tensorflow as tf
import time  # Thêm thư viện time để tạo khoảng nghỉ nhỏ cho CPU tránh lag

# Cấu hình GPU tránh tràn bộ nhớ
physical_devices = tf.config.experimental.list_physical_devices('GPU')
if len(physical_devices) > 0:
    tf.config.experimental.set_memory_growth(physical_devices[0], True)
    
frame_counter = 0

# Khởi tạo MediaPipe Face Detection
mp_face_detection = mp.solutions.face_detection
mp_drawing = mp.solutions.drawing_utils
face_detection = mp_face_detection.FaceDetection(min_detection_confidence=0.5)

# Khởi tạo cửa sổ GUI chính
root = tk.Tk()
root.title("Attendance Checker")

def empty_csv():
    with open(Path(__file__).with_name('Attendance.csv'), mode='w') as file:
        file.write('Name,Class,Time,Date\n')

# Menu bar
menubar = tk.Menu(root)
filemenu = tk.Menu(menubar, tearoff=0)
filemenu.add_command(label="Empty CSV", command=empty_csv)
filemenu.add_separator()
filemenu.add_command(label="Exit", command=root.quit)
menubar.add_cascade(label="File", menu=filemenu)
root.config(menu=menubar)

# Tải và tiền xử lý ảnh mẫu trong thư mục 'Pe'
path = Path(__file__).resolve().parent / 'Pe'
images = []
classNames = []
if os.path.exists(path):
    mylist = os.listdir(path)
    for cl in mylist:
        curImg = cv2.imread(f'{path}/{cl}')
        if curImg is not None:
            images.append(curImg)
            classNames.append(os.path.splitext(cl)[0])

def findEncodings(images):
    encodeList = []
    for img in images:
        imgRGB = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        results = face_detection.process(imgRGB)
        if results.detections:
            for detection in results.detections:
                bboxC = detection.location_data.relative_bounding_box
                ih, iw, _ = img.shape
                bbox = int(bboxC.xmin * iw), int(bboxC.ymin * ih), \
                       int(bboxC.width * iw), int(bboxC.height * ih)
                x1, y1, width, height = bbox
                top, right, bottom, left = y1, x1 + width, y1 + height, x1
                
                encoded_faces = face_recognition.face_encodings(imgRGB, [(top, right, bottom, left)])
                if len(encoded_faces) > 0:
                    encodeList.append(encoded_faces[0])
    return encodeList

print("Mã hóa dữ liệu đầu vào...")
encoded_face_train = findEncodings(images)
print("Mã hóa hoàn tất.")

# Khởi tạo file CSV điểm danh
csv_path = Path(__file__).with_name('Attendance.csv')
if not csv_path.exists():
    empty_csv()

def markAttendance(name, class_):
    current_time = datetime.now().strftime('%H:%M:%S')
    current_date = datetime.now().strftime('%Y-%m-%d')
    unique_identifier = name

    print(f"Marking attendance for: {unique_identifier}, {class_}, {current_time}, {current_date}")

    try:
        script_dir = os.path.dirname(os.path.abspath(__file__))
        csv_file_path = os.path.join(script_dir, 'Attendance.csv')
        with open(csv_file_path, mode='a') as file:
            file.write(f'{unique_identifier},{class_},{current_time},{current_date}\n')
    except Exception as e:
        print(f"Error writing to CSV: {e}")

# ĐỊNH NGHĨA KÍCH THƯỚC GIAO DIỆN (Tỷ lệ góc rộng 16:9)
CANVAS_WIDTH = 800
CANVAS_HEIGHT = 450

# Khởi tạo các thành phần Tkinter widget
canvas = tk.Canvas(root, width=CANVAS_WIDTH, height=CANVAS_HEIGHT)
canvas.pack()

attendance_label = tk.Label(root, text="Attendance Checking...", font=("Helvetica", 20))
attendance_label.pack(pady=10)

tree = ttk.Treeview(root)
tree["columns"] = ("Name", "Class", "Time", "Date")
tree.column("#0", width=50)
tree.column("Name", width=100)
tree.column("Class", width=100)
tree.column("Time", width=100)
tree.column("Date", width=100)
tree.heading("#0", text="Index")
tree.heading("Name", text="Name")
tree.heading("Class", text="Class")
tree.heading("Time", text="Time")
tree.heading("Date", text="Date")
tree.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

# Khởi tạo camera và BẮT BUỘC cấu hình góc rộng chuẩn HD
cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

imgtk = None

def update_gui(img_pil, current_recognitions):
    global imgtk
    
    # Cập nhật danh sách hiển thị trên bảng Treeview
    if current_recognitions:
        for item in tree.get_children():
            tree.delete(item)
        for rec in current_recognitions:
            tree.insert('', 'end', values=rec)

    # Cập nhật khung hình camera lên Canvas
    imgtk = ImageTk.PhotoImage(image=img_pil)
    canvas.create_image(0, 0, anchor=tk.NW, image=imgtk)

def recognition_thread():
    global frame_counter
    while True:
        success, img = cap.read()
        if not success:
            time.sleep(0.01)
            continue
            
        frame_counter += 1

        # GIẢM LAG: Thu nhỏ tạm thời ảnh xuống 0.5 để AI tính toán siêu nhanh
        small_img = cv2.resize(img, (0, 0), fx=0.5, fy=0.5)
        imgRGB = cv2.cvtColor(small_img, cv2.COLOR_BGR2RGB)
        
        results = face_detection.process(imgRGB)
        current_frame_recognitions = []

        if results.detections:
            for detection in results.detections:
                bboxC = detection.location_data.relative_bounding_box
                ih, iw, _ = small_img.shape
                bbox = int(bboxC.xmin * iw), int(bboxC.ymin * ih), \
                       int(bboxC.width * iw), int(bboxC.height * ih)
                x1, y1, width, height = bbox
                top, right, bottom, left = y1, x1 + width, y1 + height, x1

                encoded_faces = face_recognition.face_encodings(imgRGB, [(top, right, bottom, left)])
                
                if len(encoded_faces) > 0 and len(encoded_face_train) > 0:
                    encoded_face = encoded_faces[0]
                    face_distances = face_recognition.face_distance(encoded_face_train, encoded_face)
                    match_index = np.argmin(face_distances)
                    
                    # SIẾT CHẶT NGƯỠNG: Hạ xuống 0.45 để loại bỏ việc nhận diện khi khuất mặt
                    if face_distances[match_index] < 0.45: 
                        name_class = classNames[match_index]
                        if "_" in name_class:
                            class_ = name_class.split('_')[1]
                            name = name_class.split('_')[0]
                        else:
                            class_ = "Unknown"
                            name = name_class
                        color = (0, 255, 0)  # Khung Xanh lá khi chuẩn mặt
                        
                        # Chỉ ghi file CSV và phát âm thanh khi vượt qua vòng kiểm duyệt gắt gao
                        markAttendance(name, class_)
                        root.after(0, lambda: winsound.Beep(1000, 150))
                    else:
                        name = "Unknown"
                        class_ = "Unknown"
                        color = (0, 0, 255)  # Khung Đỏ cảnh báo khi chưa rõ mặt

                    # Phóng to lại tọa độ nhân đôi (x2) để vẽ khớp lên khung hình gốc ban đầu
                    X1, Y1, W, H = x1 * 2, y1 * 2, width * 2, height * 2
                    cv2.rectangle(img, (X1, Y1), (X1 + W, Y1 + H), color, 2)
                    cv2.rectangle(img, (X1, Y1 + H - 35), (X1 + W, Y1 + H), color, cv2.FILLED)
                    cv2.putText(img, name, (X1 + 6, Y1 + H - 6), cv2.FONT_HERSHEY_COMPLEX, 0.8, (255, 255, 255), 2)
                    
                    current_time = datetime.now().strftime('%H:%M:%S')
                    current_date = datetime.now().strftime('%Y-%m-%d')
                    current_frame_recognitions.append((name, class_, current_time, current_date))

        # Khớp hình ảnh thực tế với kích thước màn hình giao diện Canvas
        img_resized = cv2.resize(img, (CANVAS_WIDTH, CANVAS_HEIGHT))
        cv2image = cv2.cvtColor(img_resized, cv2.COLOR_BGR2RGBA)
        img_pil = Image.fromarray(cv2image)
        
        # Đồng bộ gửi dữ liệu về Main thread xử lý vẽ giao diện
        root.after(0, update_gui, img_pil, current_frame_recognitions)
        
        # Nghỉ 10ms để CPU không bị nghẽn luồng xử lý hình ảnh liên tục (Fix hoàn toàn lag)
        time.sleep(0.01)

# Khởi động tiến trình nhận diện nền
recognition_thread = threading.Thread(target=recognition_thread, daemon=True)
recognition_thread.start()

# Chạy vòng lặp giao diện chính
root.mainloop()

# Giải phóng bộ nhớ webcam khi thoát ứng dụng
cap.release()

cv2.destroyAllWindows()