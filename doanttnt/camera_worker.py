"""camera_worker.py — Camera + nhận diện + chống giả mạo (v2)"""
import time
from datetime import datetime
import cv2
import numpy as np
import face_recognition
import mediapipe as mp
from config import (FACE_MATCH_TOLERANCE, RESIZE_SCALE,
                    RECOGNITION_EVERY_N_FRAMES, EAR_THRESHOLD, BLINK_REQUIRED_FRAMES)
from database import mark_attendance

LEFT_EYE  = [362,385,387,263,373,380]
RIGHT_EYE = [33, 160,158,133,153,144]
_INV      = int(1/RESIZE_SCALE)

class LivenessTracker:
    def __init__(self):
        self._mesh = mp.solutions.face_mesh.FaceMesh(
            max_num_faces=1, refine_landmarks=False,
            min_detection_confidence=0.5, min_tracking_confidence=0.5)
        self._st = {}

    def _ear(self, lm):
        def pt(i): return np.array([lm[i].x, lm[i].y])
        def calc(idx):
            p = [pt(i) for i in idx]
            return (np.linalg.norm(p[1]-p[5])+np.linalg.norm(p[2]-p[4])) / (2*np.linalg.norm(p[0]-p[3])+1e-6)
        return (calc(LEFT_EYE)+calc(RIGHT_EYE))/2

    def check(self, crop_rgb, fid):
        s = self._st.setdefault(fid, {"blinks":0,"ear_low":False,"frames":0,"confirmed":False})
        s["frames"] += 1
        if s["confirmed"]: return True, "✓ Đã xác minh"
        if crop_rgb is None or crop_rgb.shape[0]<40: return False, "Lại gần hơn..."
        r = self._mesh.process(crop_rgb)
        if r.multi_face_landmarks:
            ear = self._ear(r.multi_face_landmarks[0].landmark)
            if ear < EAR_THRESHOLD: s["ear_low"] = True
            elif s["ear_low"]: s["blinks"]+=1; s["ear_low"]=False
        if s["blinks"]>=1 and s["frames"]>=BLINK_REQUIRED_FRAMES:
            s["confirmed"]=True; return True,"✓ Đã xác minh"
        return False, f"Hãy nháy mắt ({s['blinks']}/1)"

    def cleanup(self, active):
        for k in list(self._st):
            if k not in active: del self._st[k]

class RecognitionWorker:
    def __init__(self, cap, face_detection, encoded_face_train, class_names, on_frame):
        self.cap                = cap
        self.face_det           = face_detection
        self.encoded_face_train = encoded_face_train
        self.class_names        = class_names
        self.on_frame           = on_frame
        self.liveness           = LivenessTracker()
        self.running            = False
        self._fc                = 0
        self._ln, self._lc, self._lcol = [], [], []

    def start(self):
        self.running = True
        while self.running:
            ok, img = self.cap.read()
            if not ok: time.sleep(0.01); continue
            self._fc += 1
            small    = cv2.resize(img,(0,0),fx=RESIZE_SCALE,fy=RESIZE_SCALE)
            rgb_s    = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
            result   = self.face_det.process(rgb_s)
            records  = []

            if result.detections:
                do_rec = (self._fc % RECOGNITION_EVERY_N_FRAMES==0 or not self._ln)
                tn,tc,tcol = [],[],[]
                active = set()

                for i, det in enumerate(result.detections):
                    bb  = det.location_data.relative_bounding_box
                    ih,iw = small.shape[:2]
                    x1,y1 = int(bb.xmin*iw), int(bb.ymin*ih)
                    bw,bh = int(bb.width*iw), int(bb.height*ih)
                    cx,cy = (x1+bw//2)*_INV, (y1+bh//2)*_INV
                    fid   = (cx//80, cy//80)
                    active.add(fid)

                    X1f = max(0,x1*_INV); Y1f = max(0,y1*_INV)
                    X2f = min(img.shape[1],(x1+bw)*_INV)
                    Y2f = min(img.shape[0],(y1+bh)*_INV)

                    crop = cv2.cvtColor(img[Y1f:Y2f, X1f:X2f], cv2.COLOR_BGR2RGB)
                    live_ok, live_txt = self.liveness.check(crop, fid)

                    if do_rec:
                        name,cls,color = self._recog(img,X1f,Y1f,X2f,Y2f)
                    elif i < len(self._ln):
                        name,cls,color = self._ln[i],self._lc[i],self._lcol[i]
                    else:
                        name,cls,color = "Unknown","Unknown",(0,0,255)

                    if name!="Unknown" and live_ok and do_rec:
                        mark_attendance(name,cls)

                    draw_color = color if live_ok else (0,165,255)
                    tn.append(name); tc.append(cls); tcol.append(draw_color)
                    self._draw(img,x1,y1,bw,bh,name,draw_color,"" if live_ok else live_txt)
                    records.append((name,cls,datetime.now().strftime("%H:%M:%S"),datetime.now().strftime("%Y-%m-%d")))

                if do_rec: self._ln,self._lc,self._lcol = tn,tc,tcol
                self.liveness.cleanup(active)
            else:
                self._ln=self._lc=self._lcol=[]

            self.on_frame(img, records)
            time.sleep(0.01)

    def stop(self): self.running = False

    def _recog(self, img, X1, Y1, X2, Y2):
        rgb  = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        encs = face_recognition.face_encodings(rgb, [(Y1,X2,Y2,X1)])
        if not encs or not self.encoded_face_train:
            return "Unknown","Unknown",(0,0,255)
        dists = face_recognition.face_distance(self.encoded_face_train, encs[0])
        idx   = int(np.argmin(dists))
        if dists[idx] < FACE_MATCH_TOLERANCE:
            nc = self.class_names[idx]
            name,cls = nc.split("_",1) if "_" in nc else (nc,"")
            return name,cls,(0,255,0)
        return "Unknown","Unknown",(0,0,255)

    @staticmethod
    def _draw(img,x1,y1,bw,bh,name,color,hint=""):
        X1,Y1,W,H = x1*_INV,y1*_INV,bw*_INV,bh*_INV
        cv2.rectangle(img,(X1,Y1),(X1+W,Y1+H),color,2)
        cv2.rectangle(img,(X1,Y1+H-35),(X1+W,Y1+H),color,cv2.FILLED)
        cv2.putText(img,name,(X1+6,Y1+H-6),cv2.FONT_HERSHEY_COMPLEX,0.8,(255,255,255),2)
        if hint:
            cv2.putText(img,hint,(X1+4,Y1-8),cv2.FONT_HERSHEY_SIMPLEX,0.5,color,1)