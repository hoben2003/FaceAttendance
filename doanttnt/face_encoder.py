"""
face_encoder.py
================
Module mã hóa khuôn mặt từ ảnh mẫu (training data) trong thư mục Pe/.

Hỗ trợ nhiều ảnh mẫu cho cùng 1 người (tự gộp trung bình để tăng độ
chính xác). Quy ước đặt tên file: "Ten_1.jpg", "Ten_2.jpg", ...
Nếu muốn lưu cả lớp: "Ten_Lop_1.jpg", "Ten_Lop_2.jpg", ...
"""
import os

import cv2
import numpy as np
import face_recognition
import mediapipe as mp

from config import IMAGE_DIR, FACE_DETECTION_CONFIDENCE

# Mediapipe Face Detection dùng chung cho cả encode mẫu lẫn nhận diện trực tiếp
mp_face_detection = mp.solutions.face_detection
face_detection = mp_face_detection.FaceDetection(min_detection_confidence=FACE_DETECTION_CONFIDENCE)


def _load_sample_images():
    """Đọc toàn bộ ảnh mẫu trong thư mục Pe/, trả về (images, names)."""
    images, names = [], []
    if not IMAGE_DIR.exists():
        print(f"⚠️ Không tìm thấy thư mục ảnh mẫu: {IMAGE_DIR}")
        return images, names

    for filename in os.listdir(IMAGE_DIR):
        img = cv2.imread(str(IMAGE_DIR / filename))
        if img is None:
            continue
        images.append(img)

        # Hỗ trợ nhiều ảnh/người: "Ten_1.jpg", "Ten_2.jpg" -> gom về "Ten"
        base_name = os.path.splitext(filename)[0]
        parts = base_name.rsplit('_', 1)
        if len(parts) == 2 and parts[1].isdigit():
            base_name = parts[0]
        names.append(base_name)

    return images, names


def build_face_database():
    """
    Mã hóa toàn bộ ảnh mẫu, gộp trung bình vector encoding cho các ảnh
    cùng 1 người để tăng độ chính xác nhận diện.

    Trả về (encoded_face_train, class_names) - hai danh sách song song,
    được dùng trực tiếp bởi camera_worker.py khi so khớp khuôn mặt.
    """
    images, names = _load_sample_images()
    encodings_by_name = {}

    for img, name in zip(images, names):
        imgRGB = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        results = face_detection.process(imgRGB)
        if not results.detections:
            print(f"⚠️ Không phát hiện khuôn mặt trong ảnh mẫu của '{name}', bỏ qua ảnh này.")
            continue

        detection = results.detections[0]  # Lấy khuôn mặt rõ nhất trong ảnh mẫu
        bboxC = detection.location_data.relative_bounding_box
        ih, iw, _ = img.shape
        x1 = int(bboxC.xmin * iw)
        y1 = int(bboxC.ymin * ih)
        width = int(bboxC.width * iw)
        height = int(bboxC.height * ih)

        top, right, bottom, left = y1, x1 + width, y1 + height, x1
        encoded_faces = face_recognition.face_encodings(imgRGB, [(top, right, bottom, left)])
        if encoded_faces:
            encodings_by_name.setdefault(name, []).append(encoded_faces[0])

    class_names, encoded_face_train = [], []
    for name, enc_list in encodings_by_name.items():
        class_names.append(name)
        encoded_face_train.append(np.mean(enc_list, axis=0))  # Trung bình nhiều ảnh mẫu
        if len(enc_list) > 1:
            print(f"📸 '{name}': đã gộp {len(enc_list)} ảnh mẫu để tăng độ chính xác.")

    return encoded_face_train, class_names
