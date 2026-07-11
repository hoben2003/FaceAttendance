"""face_encoder.py — Mã hóa khuôn mặt từ ảnh mẫu (v2)"""
import os
import cv2
import numpy as np
import face_recognition
import mediapipe as mp
from config import IMAGE_DIR, FACE_DETECTION_CONFIDENCE

mp_face_det   = mp.solutions.face_detection
face_detection = mp_face_det.FaceDetection(min_detection_confidence=FACE_DETECTION_CONFIDENCE)

def build_face_database():
    images, raw_names = _load_images()
    return _encode(images, raw_names)

def rebuild_face_database():
    return build_face_database()

def _load_images():
    images, names = [], []
    if not IMAGE_DIR.exists():
        print(f"⚠️  Không tìm thấy thư mục: {IMAGE_DIR}"); return images, names
    for fname in sorted(os.listdir(IMAGE_DIR)):
        if not fname.lower().endswith((".jpg",".jpeg",".png")): continue
        img = cv2.imread(str(IMAGE_DIR / fname))
        if img is None: continue
        images.append(img)
        base  = os.path.splitext(fname)[0]
        parts = base.rsplit("_", 1)
        names.append(parts[0] if (len(parts)==2 and parts[1].isdigit()) else base)
    return images, names

def _encode(images, names):
    enc_by = {}
    for img, name in zip(images, names):
        rgb    = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        result = face_detection.process(rgb)
        if not result.detections:
            print(f"⚠️  Không phát hiện mặt trong ảnh '{name}'"); continue
        det = result.detections[0]
        bb  = det.location_data.relative_bounding_box
        ih, iw = img.shape[:2]
        x1,y1  = int(bb.xmin*iw), int(bb.ymin*ih)
        w, h   = int(bb.width*iw), int(bb.height*ih)
        encs   = face_recognition.face_encodings(rgb, [(y1, x1+w, y1+h, x1)])
        if encs: enc_by.setdefault(name, []).append(encs[0])

    names_out, encs_out = [], []
    for name, el in enc_by.items():
        names_out.append(name)
        encs_out.append(np.mean(el, axis=0))
        if len(el)>1: print(f"  📸 '{name}': gộp {len(el)} ảnh mẫu.")
    return encs_out, names_out