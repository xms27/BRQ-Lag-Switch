"""BRQ Lag Switch - compact Windows mouse-wheel rate controller."""
from __future__ import annotations

import ctypes
import os
import platform
import threading
import time
import tkinter as tk
import webbrowser
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tkinter import messagebox

APP_NAME = "BRQ Lag Switch"
APP_VERSION = "0.1.7"
DISCORD_INVITE_URL = "https://discord.gg/qnaywAEx8"
PURPLE = "#6C3FC5"
PURPLE_DARK = "#4B278F"
BG = "#171421"
PANEL = "#211C2D"
TEXT = "#F4F0FC"
MUTED = "#B6ACC8"


def app_data_dir() -> Path:
    base = os.environ.get("APPDATA") or os.environ.get("XDG_CONFIG_HOME")
    if not base:
        base = str(Path.home() / ".config")
    path = Path(base) / "BRQ" / "BRQ Lag Switch"
    path.mkdir(parents=True, exist_ok=True)
    return path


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
        raise OSError("BRQ Lag Switch is available on Windows only.")
    event = INPUT(type=0, mi=MOUSEINPUT(0, 0, 120, 0x0800, 0, 0))
    if _send_input(1, ctypes.byref(event), ctypes.sizeof(INPUT)) != 1:
        raise ctypes.WinError()


class ScrollApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(APP_NAME)
        self.root.configure(bg=BG)
        self.root.resizable(False, False)
        self.root.geometry("300x258")
        self.stop_event = threading.Event()
        self.worker: threading.Thread | None = None
        self.running = False

        tk.Label(root, text=APP_NAME, bg=BG, fg="#C4A4FF",
                 font=("Segoe UI", 12, "bold")).pack(pady=(7, 0))
        tk.Label(root, text="For Brainrot & Steal a Brainrot maps 😍",
                 bg=BG, fg=MUTED, font=("Segoe UI", 8)).pack(pady=(0, 5))

        panel = tk.Frame(root, bg=PANEL, padx=8, pady=5)
        panel.pack(fill="x", padx=8)

        row = tk.Frame(panel, bg=PANEL)
        row.pack(fill="x")
        tk.Label(row, text="Rate (scrolls/sec)", bg=PANEL, fg=TEXT,
                 font=("Segoe UI", 8)).pack(side="left")
        self.rate_text = tk.StringVar(value="20")
        tk.Entry(row, textvariable=self.rate_text, width=10,
                 justify="center", bg="#332B42", fg=TEXT,
                 insertbackground=TEXT, relief="flat").pack(side="right")

        duration_row = tk.Frame(panel, bg=PANEL)
        duration_row.pack(fill="x")
        tk.Label(duration_row, text="Duration (0 = unlimited)", bg=PANEL,
                 fg=TEXT, font=("Segoe UI", 8)).pack(side="left")
        self.duration_text = tk.StringVar(value="10")
        tk.Entry(duration_row, textvariable=self.duration_text, width=5,
                 justify="center", bg="#332B42", fg=TEXT,
                 insertbackground=TEXT, relief="flat").pack(side="right")

        buttons = tk.Frame(root, bg=BG)
        buttons.pack(fill="x", padx=8, pady=(6, 2))
        self.start_button = tk.Button(buttons, text="Start", command=self.start,
                                      bg=PURPLE, activebackground=PURPLE_DARK,
                                      fg="white", activeforeground="white",
                                      relief="flat", font=("Segoe UI", 10, "bold"),
                                      padx=14, pady=4)
        self.start_button.pack(side="right", expand=True, fill="x", padx=(4, 0))
        self.stop_button = tk.Button(buttons, text="Stop", command=self.stop,
                                     bg="#3A3345", activebackground="#514761",
                                     fg=TEXT, activeforeground=TEXT,
                                     relief="flat", font=("Segoe UI", 10),
                                     padx=14, pady=4, state="disabled")
        self.stop_button.pack(side="left", expand=True, fill="x", padx=(0, 4))

        self.status = tk.StringVar(value="Ready")
        tk.Label(root, textvariable=self.status, bg=BG, fg=MUTED,
                 font=("Segoe UI", 8)).pack(pady=(0, 2))
        self.total_scrolls = 0
        self.counter_text = tk.StringVar(value="Total scrolls: 0")
        tk.Label(root, textvariable=self.counter_text, bg=BG, fg="#C4A4FF",
                 font=("Segoe UI", 8, "bold")).pack(pady=(0, 2))
        tk.Button(root, text="Join BRQ Discord",
                  command=lambda: webbrowser.open(DISCORD_INVITE_URL),
                  bg="#332B42", activebackground=PURPLE_DARK, fg=TEXT,
                  activeforeground="white", relief="flat",
                  font=("Segoe UI", 8, "bold"), padx=10, pady=4).pack(
                      fill="x", padx=8, pady=(1, 7))
        self.root.after(100, self._refresh_counter)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def start(self) -> None:
        if platform.system() != "Windows":
            messagebox.showerror(APP_NAME, "This app is for Windows only.")
            return
        try:
            rate = Decimal(self.rate_text.get().strip())
            duration = float(self.duration_text.get())
            if not rate.is_finite() or rate <= 0:
                raise ValueError("Enter a positive scroll rate per second.")
            if duration < 0:
                raise ValueError("Duration cannot be negative.")
        except (ValueError, InvalidOperation) as exc:
            messagebox.showerror("Invalid value", str(exc) or "Enter valid numbers.")
            return
        if self.running:
            return
        self.stop_event.clear()
        self.running = True
        self.total_scrolls = 0
        self.counter_text.set("Total scrolls: 0")
        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.status.set("Scrolling up…")
        interval = float(Decimal(1) / rate)
        self.worker = threading.Thread(target=self._scroll_loop,
                                       args=(interval, duration), daemon=True)
        self.worker.start()

    def _scroll_loop(self, interval: float, duration: float) -> None:
        deadline = time.monotonic() + duration if duration else None
        next_tick = time.monotonic()
        try:
            while not self.stop_event.is_set():
                now = time.monotonic()
                if deadline is not None and now >= deadline:
                    break
                send_wheel_up()
                self.total_scrolls += 1
                next_tick += interval
                wait = max(0.0, next_tick - time.monotonic())
                if deadline is not None:
                    wait = min(wait, max(0.0, deadline - time.monotonic()))
                if self.stop_event.wait(wait):
                    break
        except Exception as exc:
            self.root.after(0, lambda e=str(exc): self._finish(f"Scroll failed: {e}"))
            return
        self.root.after(0, lambda: self._finish("Stopped" if self.stop_event.is_set() else "Time is up"))

    def _finish(self, status: str) -> None:
        self.running = False
        self.start_button.configure(state="normal")
        self.stop_button.configure(state="disabled")
        self.status.set(status)
        self.counter_text.set(f"Total scrolls: {self.total_scrolls}")

    def _refresh_counter(self) -> None:
        if not self.root.winfo_exists():
            return
        if self.running:
            self.counter_text.set(f"Total scrolls: {self.total_scrolls}")
        self.root.after(100, self._refresh_counter)

    def stop(self) -> None:
        self.stop_event.set()

    def close(self) -> None:
        self.stop_event.set()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    ScrollApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
