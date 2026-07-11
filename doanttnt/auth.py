"""auth.py — Xác thực đăng nhập Admin"""
import hashlib
import tkinter as tk
from config import (ADMIN_USERNAME, ADMIN_PASSWORD_HASH,
                    COLOR_BG, COLOR_SURFACE, COLOR_PRIMARY,
                    COLOR_TEXT, COLOR_SUBTEXT, COLOR_DANGER)

def _hash(pw): return hashlib.sha256(pw.encode()).hexdigest()

class LoginDialog:
    def __init__(self):
        self.success = False
        self.root = tk.Tk()
        self.root.title("Đăng nhập hệ thống")
        self.root.resizable(False, False)
        self.root.configure(bg=COLOR_BG)
        w, h = 340, 340
        self.root.geometry(f"{w}x{h}")
        self.root.update_idletasks()
        x = (self.root.winfo_screenwidth()  - w) // 2
        y = (self.root.winfo_screenheight() - h) // 2
        self.root.geometry(f"{w}x{h}+{x}+{y}")
        self._build()

    def _build(self):
        tk.Label(self.root, text="🔐", font=("Segoe UI", 36),
                 bg=COLOR_BG, fg=COLOR_PRIMARY).pack(pady=(30, 4))
        tk.Label(self.root, text="Attendance System",
                 font=("Segoe UI", 15, "bold"), bg=COLOR_BG, fg=COLOR_TEXT).pack()
        tk.Label(self.root, text="Đăng nhập để tiếp tục",
                 font=("Segoe UI", 10), bg=COLOR_BG, fg=COLOR_SUBTEXT).pack(pady=(2, 18))

        frame = tk.Frame(self.root, bg=COLOR_SURFACE, padx=20, pady=16)
        frame.pack(fill=tk.X, padx=30)

        for label, attr, show in [("Tài khoản", "_eu", ""), ("Mật khẩu", "_ep", "●")]:
            tk.Label(frame, text=label, font=("Segoe UI", 9),
                     bg=COLOR_SURFACE, fg=COLOR_SUBTEXT, anchor="w").pack(fill=tk.X)
            e = tk.Entry(frame, show=show, font=("Segoe UI", 11),
                         bg=COLOR_BG, fg=COLOR_TEXT, insertbackground=COLOR_TEXT,
                         relief=tk.FLAT, bd=4)
            e.pack(fill=tk.X, pady=(2, 10))
            setattr(self, attr, e)

        self._eu.insert(0, ADMIN_USERNAME)
        self._err = tk.Label(self.root, text="", font=("Segoe UI", 9),
                             bg=COLOR_BG, fg=COLOR_DANGER)
        self._err.pack()

        tk.Button(self.root, text="ĐĂNG NHẬP", font=("Segoe UI", 11, "bold"),
                  bg=COLOR_PRIMARY, fg="white", relief=tk.FLAT, cursor="hand2",
                  command=self._login).pack(fill=tk.X, padx=30, pady=(6,0), ipady=8)
        self._ep.bind("<Return>", lambda _: self._login())

    def _login(self):
        if self._eu.get().strip() == ADMIN_USERNAME and _hash(self._ep.get()) == ADMIN_PASSWORD_HASH:
            self.success = True
            self.root.destroy()
        else:
            self._err.config(text="❌ Sai tài khoản hoặc mật khẩu")
            self._ep.delete(0, tk.END)

    def run(self):
        self.root.mainloop()
        return self.success