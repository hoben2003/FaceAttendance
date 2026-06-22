"""
camera_worker.py
==================
Luồng xử lý camera & nhận diện khuôn mặt thời gian thực.

Tách riêng thành class RecognitionWorker để gui.py không cần biết chi
tiết thuật toán detect/encode bên trong - chỉ cần truyền vào 1 callback
để nhận lại (ảnh đã vẽ khung, danh sách điểm danh trong khung hình đó).
"""
import time
from datetime import datetime

import cv2
import numpy as np
import face_recognition

from config import FACE_MATCH_TOLERANCE, RESIZE_SCALE, RECOGNITION_EVERY_N_FRAMES
from database import mark_attendance


class RecognitionWorker:
    def __init__(self, cap, face_detection, encoded_face_train, class_names, update_callback):
        """
        cap               : đối tượng cv2.VideoCapture đã mở sẵn
        face_detection    : đối tượng mediapipe FaceDetection dùng chung
        encoded_face_train: danh sách vector encoding của ảnh mẫu
        class_names       : danh sách tên tương ứng (song song với encoded_face_train)
        update_callback   : hàm callback(img_bgr, recognitions) gọi mỗi khung hình
        """
        self.cap = cap
        self.face_detection = face_detection
        self.encoded_face_train = encoded_face_train
        self.class_names = class_names
        self.update_callback = update_callback
        self.frame_counter = 0
        self.running = False

    def start(self):
        """Chạy vòng lặp xử lý camera (nên gọi trong 1 thread riêng)."""
        self.running = True
        self._loop()

    def stop(self):
        self.running = False

    def _loop(self):
        last_names, last_classes, last_colors = [], [], []
        inv_scale = int(1 / RESIZE_SCALE)  # Hệ số phóng to ngược lại (vd: 0.25 -> 4)

        while self.running:
            success, img = self.cap.read()
            if not success:
                time.sleep(0.01)
                continue

            self.frame_counter += 1

            # Thu nhỏ khung hình để detect vị trí khuôn mặt nhanh hơn
            small_img = cv2.resize(img, (0, 0), fx=RESIZE_SCALE, fy=RESIZE_SCALE)
            small_rgb = cv2.cvtColor(small_img, cv2.COLOR_BGR2RGB)
            results = self.face_detection.process(small_rgb)
            recognitions = []

            if results.detections:
                run_recognition = (
                    self.frame_counter % RECOGNITION_EVERY_N_FRAMES == 0 or not last_names
                )
                temp_names, temp_classes, temp_colors = [], [], []

                for idx, detection in enumerate(results.detections):
                    bboxC = detection.location_data.relative_bounding_box
                    ih, iw, _ = small_img.shape
                    x1 = int(bboxC.xmin * iw)
                    y1 = int(bboxC.ymin * ih)
                    w = int(bboxC.width * iw)
                    h = int(bboxC.height * ih)

                    if run_recognition:
                        name, class_, color = self._recognize_face(img, x1, y1, w, h, inv_scale)
                    else:
                        # Khung hình "nghỉ" -> dùng lại kết quả khung hình trước cho mượt
                        if idx < len(last_names):
                            name, class_, color = last_names[idx], last_classes[idx], last_colors[idx]
                        else:
                            name, class_, color = "Unknown", "Unknown", (0, 0, 255)

                    temp_names.append(name)
                    temp_classes.append(class_)
                    temp_colors.append(color)

                    self._draw_box(img, x1, y1, w, h, inv_scale, name, color)
                    recognitions.append((
                        name, class_,
                        datetime.now().strftime('%H:%M:%S'),
                        datetime.now().strftime('%Y-%m-%d'),
                    ))

                if run_recognition:
                    last_names, last_classes, last_colors = temp_names, temp_classes, temp_colors
            else:
                last_names, last_classes, last_colors = [], [], []

            self.update_callback(img, recognitions)
            time.sleep(0.01)

    def _recognize_face(self, img_full, x1, y1, w, h, inv_scale):
        """
        Mã hóa khuôn mặt từ ẢNH GỐC độ phân giải đầy đủ (không phải ảnh đã
        thu nhỏ để detect) -> tăng độ chính xác so khớp đáng kể.
        """
        X1_full = max(0, x1 * inv_scale)
        Y1_full = max(0, y1 * inv_scale)
        bottom_full = min(img_full.shape[0], (y1 + h) * inv_scale)
        right_full = min(img_full.shape[1], (x1 + w) * inv_scale)

        img_rgb_full = cv2.cvtColor(img_full, cv2.COLOR_BGR2RGB)
        encoded_faces = face_recognition.face_encodings(
            img_rgb_full, [(Y1_full, right_full, bottom_full, X1_full)]
        )

        name, class_, color = "Unknown", "Unknown", (0, 0, 255)
        if encoded_faces and self.encoded_face_train:
            face_distances = face_recognition.face_distance(self.encoded_face_train, encoded_faces[0])
            match_index = np.argmin(face_distances)
            if face_distances[match_index] < FACE_MATCH_TOLERANCE:
                name_class = self.class_names[match_index]
                if "_" in name_class:
                    name, class_ = name_class.split('_', 1)
                else:
                    name = name_class
                color = (0, 255, 0)
                mark_attendance(name, class_)

        return name, class_, color

    @staticmethod
    def _draw_box(img, x1, y1, w, h, inv_scale, name, color):
        """Khôi phục tọa độ về ảnh gốc HD và vẽ khung + tên lên đó."""
        X1, Y1, W, H = x1 * inv_scale, y1 * inv_scale, w * inv_scale, h * inv_scale
        cv2.rectangle(img, (X1, Y1), (X1 + W, Y1 + H), color, 2)
        cv2.rectangle(img, (X1, Y1 + H - 35), (X1 + W, Y1 + H), color, cv2.FILLED)
        cv2.putText(img, name, (X1 + 6, Y1 + H - 6), cv2.FONT_HERSHEY_COMPLEX, 0.8, (255, 255, 255), 2)
