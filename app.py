"""BRQ Lag Switch - compact Windows mouse-wheel rate controller."""
from __future__ import annotations

import ctypes
import platform
import threading
import time
import tkinter as tk
from tkinter import messagebox

APP_NAME = "BRQ Lag Switch"
PURPLE = "#6C3FC5"
PURPLE_DARK = "#4B278F"
BG = "#171421"
PANEL = "#211C2D"
TEXT = "#F4F0FC"
MUTED = "#B6ACC8"

# Windows SendInput declarations. One wheel detent is 120 units.
if platform.system() == "Windows":
    ULONG_PTR = ctypes.c_size_t

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", ctypes.c_long),
            ("dy", ctypes.c_long),
            ("mouseData", ctypes.c_ulong),
            ("dwFlags", ctypes.c_ulong),
            ("time", ctypes.c_ulong),
            ("dwExtraInfo", ULONG_PTR),
        ]

    class _INPUT_UNION(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT)]

    class INPUT(ctypes.Structure):
        _anonymous_ = ("u",)
        _fields_ = [("type", ctypes.c_ulong), ("u", _INPUT_UNION)]

    _send_input = ctypes.windll.user32.SendInput
    _send_input.argtypes = (ctypes.c_uint, ctypes.POINTER(INPUT), ctypes.c_int)
    _send_input.restype = ctypes.c_uint


def send_wheel_up() -> None:
    """Send one standard mouse-wheel step upward through the Windows API."""
    if platform.system() != "Windows":
        raise OSError("BRQ Scroll Control يعمل على Windows فقط.")
    event = INPUT(type=0, mi=MOUSEINPUT(0, 0, 120, 0x0800, 0, 0))
    if _send_input(1, ctypes.byref(event), ctypes.sizeof(INPUT)) != 1:
        raise ctypes.WinError()


class ScrollApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(APP_NAME)
        self.root.configure(bg=BG)
        self.root.resizable(False, False)
        self.root.geometry("290x238")
        self.stop_event = threading.Event()
        self.worker: threading.Thread | None = None
        self.running = False

        tk.Label(root, text=APP_NAME, bg=BG, fg=TEXT,
                 font=("Segoe UI", 14, "bold")).pack(pady=(12, 0))
        tk.Label(root, text="تحكم بسرعة تمرير عجلة الماوس",
                 bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(pady=(1, 8))

        panel = tk.Frame(root, bg=PANEL, padx=12, pady=8)
        panel.pack(fill="x", padx=12)

        row = tk.Frame(panel, bg=PANEL)
        row.pack(fill="x")
        tk.Label(row, text="السرعة (خطوة/ثانية)", bg=PANEL, fg=TEXT,
                 font=("Segoe UI", 9)).pack(side="left")
        self.speed_text = tk.StringVar(value="20")
        speed_entry = tk.Entry(row, textvariable=self.speed_text, width=5,
                               justify="center", bg="#332B42", fg=TEXT,
                               insertbackground=TEXT, relief="flat")
        speed_entry.pack(side="right")
        self.speed = tk.Scale(panel, from_=1, to=100, orient="horizontal",
                              showvalue=False, resolution=1, bg=PANEL,
                              fg=TEXT, troughcolor="#45375D", highlightthickness=0,
                              activebackground=PURPLE, command=self._sync_speed)
        self.speed.set(20)
        self.speed.pack(fill="x", pady=(1, 5))

        duration_row = tk.Frame(panel, bg=PANEL)
        duration_row.pack(fill="x")
        tk.Label(duration_row, text="المدة (ثانية، 0 = مستمر)", bg=PANEL,
                 fg=TEXT, font=("Segoe UI", 9)).pack(side="left")
        self.duration_text = tk.StringVar(value="10")
        tk.Entry(duration_row, textvariable=self.duration_text, width=5,
                 justify="center", bg="#332B42", fg=TEXT,
                 insertbackground=TEXT, relief="flat").pack(side="right")

        buttons = tk.Frame(root, bg=BG)
        buttons.pack(fill="x", padx=12, pady=(9, 4))
        self.start_button = tk.Button(buttons, text="بدء", command=self.start,
                                      bg=PURPLE, activebackground=PURPLE_DARK,
                                      fg="white", activeforeground="white",
                                      relief="flat", font=("Segoe UI", 10, "bold"),
                                      padx=14, pady=4)
        self.start_button.pack(side="right", expand=True, fill="x", padx=(4, 0))
        self.stop_button = tk.Button(buttons, text="إيقاف", command=self.stop,
                                     bg="#3A3345", activebackground="#514761",
                                     fg=TEXT, activeforeground=TEXT,
                                     relief="flat", font=("Segoe UI", 10),
                                     padx=14, pady=4, state="disabled")
        self.stop_button.pack(side="left", expand=True, fill="x", padx=(0, 4))

        self.status = tk.StringVar(value="جاهز")
        tk.Label(root, textvariable=self.status, bg=BG, fg=MUTED,
                 font=("Segoe UI", 8)).pack(pady=(0, 6))
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _sync_speed(self, value: str) -> None:
        self.speed_text.set(str(int(float(value))))

    def start(self) -> None:
        if platform.system() != "Windows":
            messagebox.showerror(APP_NAME, "هذا البرنامج مخصص لنظام Windows.")
            return
        try:
            rate = int(self.speed_text.get())
            duration = float(self.duration_text.get())
            if not 1 <= rate <= 100:
                raise ValueError("السرعة يجب أن تكون بين 1 و100 خطوة في الثانية.")
            if duration < 0:
                raise ValueError("المدة لا يمكن أن تكون سالبة.")
        except ValueError as exc:
            messagebox.showerror("قيمة غير صحيحة", str(exc) or "أدخل أرقاماً صحيحة.")
            return
        if self.running:
            return
        self.stop_event.clear()
        self.running = True
        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.status.set("يتم التمرير للأعلى…")
        self.worker = threading.Thread(target=self._scroll_loop,
                                       args=(rate, duration), daemon=True)
        self.worker.start()

    def _scroll_loop(self, rate: int, duration: float) -> None:
        deadline = time.monotonic() + duration if duration else None
        interval = 1.0 / rate
        next_tick = time.monotonic()
        try:
            while not self.stop_event.is_set():
                now = time.monotonic()
                if deadline is not None and now >= deadline:
                    break
                send_wheel_up()
                next_tick += interval
                wait = max(0.0, next_tick - time.monotonic())
                if deadline is not None:
                    wait = min(wait, max(0.0, deadline - time.monotonic()))
                if self.stop_event.wait(wait):
                    break
        except Exception as exc:
            self.root.after(0, lambda e=str(exc): self._finish(f"تعذر التمرير: {e}"))
            return
        self.root.after(0, lambda: self._finish("تم الإيقاف" if self.stop_event.is_set() else "انتهت المدة"))

    def _finish(self, status: str) -> None:
        self.running = False
        self.start_button.configure(state="normal")
        self.stop_button.configure(state="disabled")
        self.status.set(status)

    def stop(self) -> None:
        self.stop_event.set()

    def close(self) -> None:
        self.stop_event.set()
        self.root.destroy()


def main() -> None:
    if platform.system() != "Windows":
        print("BRQ Scroll Control is designed for Windows.")
    root = tk.Tk()
    ScrollApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
