"""BRQ Lag Switch - compact Windows mouse-wheel rate controller."""
from __future__ import annotations

import ctypes
import json
import math
import os
import platform
import sys
import threading
import time
import tkinter as tk
import urllib.error
import urllib.request
import uuid
import webbrowser
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tkinter import messagebox

APP_NAME = "BRQ Lag Switch"
APP_VERSION = "0.1.10"
HTTP_USER_AGENT = f"BRQ-Lag-Switch/{APP_VERSION} (Windows activation client)"
DISCORD_INVITE_URL = "https://discord.gg/qnaywAEx8"
DEFAULT_LICENSE_API_URL = "https://brqscroll-kmvugruo.manus.space"
PURPLE = "#6C3FC5"
PURPLE_DARK = "#4B278F"
PURPLE_NEON = "#9200FF"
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


def get_install_id() -> str:
    path = app_data_dir() / "install_id.txt"
    try:
        value = path.read_text(encoding="utf-8").strip()
        uuid.UUID(value)
        return value
    except (OSError, ValueError):
        value = str(uuid.uuid4())
        path.write_text(value, encoding="utf-8")
        return value


def get_license_api_url() -> str:
    value = os.environ.get("BRQ_LICENSE_API_URL", "").strip()
    if value.startswith("https://") and "YOUR_DOMAIN" not in value:
        return value.rstrip("/")
    exe_dir = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
    config_path = exe_dir / "brq_config.json"
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
        configured = str(data.get("license_api_url", "")).strip().rstrip("/")
        if configured.startswith("https://") and "YOUR_DOMAIN" not in configured:
            return configured
    except (OSError, json.JSONDecodeError):
        pass
    return DEFAULT_LICENSE_API_URL


def normalize_activation_token(token: str) -> str:
    """Normalize activation input without changing its actual credential."""
    return "".join(char for char in token.upper() if char != "-" and not char.isspace())


def parse_run_settings(rate_text: str, duration_text: str) -> tuple[Decimal, float]:
    """Parse ordinary text inputs; no numeric spinner or hidden step controls."""
    rate = Decimal(rate_text.strip())
    duration_value = Decimal(duration_text.strip())
    if not rate.is_finite() or rate <= 0:
        raise ValueError("Enter a positive scroll rate per second.")
    if not duration_value.is_finite() or duration_value < 0:
        raise ValueError("Duration must be zero or a positive number of seconds.")
    duration = float(duration_value)
    if not math.isfinite(duration):
        raise ValueError("Duration value is too large.")
    return rate, duration


def ask_for_token(parent: tk.Tk) -> str | None:
    dialog = tk.Toplevel(parent)
    dialog.title("BRQ Activation")
    dialog.configure(bg=BG)
    dialog.resizable(False, False)
    dialog.grab_set()
    result: dict[str, str | None] = {"token": None}

    tk.Label(dialog, text="Enter your Discord token. Hyphens and spaces are ignored.",
             bg=BG, fg=TEXT, font=("Segoe UI", 9)).pack(padx=14, pady=(16, 8))
    token_text = tk.StringVar()
    entry = tk.Entry(dialog, textvariable=token_text, show="*", width=34,
                     bg="#332B42", fg=TEXT, insertbackground=TEXT, relief="flat")
    entry.pack(padx=14, pady=(0, 10), ipady=5)

    def submit() -> None:
        token = token_text.get().strip()
        if token:
            result["token"] = token
            dialog.destroy()

    def cancel() -> None:
        dialog.destroy()

    buttons = tk.Frame(dialog, bg=BG)
    buttons.pack(fill="x", padx=14, pady=(0, 14))
    tk.Button(buttons, text="Join BRQ Discord",
              command=lambda: webbrowser.open(DISCORD_INVITE_URL),
              bg=PURPLE, activebackground=PURPLE_DARK, fg="white",
              relief="flat", font=("Segoe UI", 8, "bold")).pack(
                  side="left", expand=True, fill="x", padx=(0, 4), ipady=3)
    tk.Button(buttons, text="Continue", command=submit,
              bg="#3A3345", activebackground="#514761", fg=TEXT,
              relief="flat", font=("Segoe UI", 8, "bold")).pack(
                  side="left", expand=True, fill="x", padx=(4, 0), ipady=3)
    dialog.bind("<Return>", lambda _event: submit())
    dialog.protocol("WM_DELETE_WINDOW", cancel)
    dialog.update_idletasks()
    x = max(0, (dialog.winfo_screenwidth() - dialog.winfo_width()) // 2)
    y = max(0, (dialog.winfo_screenheight() - dialog.winfo_height()) // 2)
    dialog.geometry(f"+{x}+{y}")
    entry.focus_set()
    parent.wait_window(dialog)
    return result["token"]


def activate_license(root: tk.Tk) -> bool:
    endpoint = get_license_api_url()
    if not endpoint.startswith("https://"):
        messagebox.showerror(APP_NAME, "License server URL is not configured. Add a brq_config.json file next to the app with license_api_url.", parent=root)
        return False
    while True:
        token = ask_for_token(root)
        if not token:
            return False
        payload = json.dumps({"token": normalize_activation_token(token), "install_id": get_install_id()}).encode("utf-8")
        request = urllib.request.Request(
            endpoint + "/v1/activate", data=payload,
            headers={"Content-Type": "application/json", "Accept": "application/json",
                     "User-Agent": HTTP_USER_AGENT}, method="POST"
        )
        try:
            with urllib.request.urlopen(request, timeout=12) as response:
                result = json.loads(response.read().decode("utf-8"))
            if result.get("ok") is True or result.get("valid") is True:
                return True
            detail = str(result.get("detail") or result.get("message") or "The token is invalid or has been revoked.")
        except urllib.error.HTTPError as exc:
            try:
                body = json.loads(exc.read().decode("utf-8"))
                detail = str(body.get("detail") or body.get("message") or "Could not verify the token.")
            except Exception:
                detail = "Could not verify the token. Check your connection and try again."
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            detail = f"Could not connect to the activation server: {exc}"
        messagebox.showerror("Activation Failed", detail, parent=root)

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
        self.root.geometry("760x660")
        self.stop_event = threading.Event()
        self.worker: threading.Thread | None = None
        self.running = False
        self.closing = False
        self.counter_lock = threading.Lock()

        header = tk.Frame(root, bg=BG)
        header.pack(fill="x", pady=(15, 8))
        tk.Label(header, text="BRQ", bg=BG, fg="#C4A4FF",
                 font=("Segoe UI", 31, "bold")).pack()
        tk.Label(header, text="T O O L S", bg=BG, fg=MUTED,
                 font=("Segoe UI", 9, "bold")).pack(pady=(0, 8))
        tk.Label(header, text=APP_NAME, bg=BG, fg=TEXT,
                 font=("Segoe UI", 20, "bold")).pack()
        tk.Label(header, text="For Brainrot & Steal a Brainrot maps",
                 bg=BG, fg=MUTED, font=("Segoe UI", 10)).pack(pady=(2, 0))

        panel = tk.Frame(root, bg="#171024", padx=22, pady=14,
                         highlightthickness=1, highlightbackground="#39205B")
        panel.pack(fill="x", padx=35, pady=(0, 8))

        settings = tk.Frame(panel, bg="#171024")
        settings.pack(fill="x", pady=(0, 8))
        row = tk.Frame(settings, bg="#171024")
        row.pack(fill="x", pady=6)
        tk.Label(row, text="Rate (scrolls/sec)", bg="#171024", fg=TEXT,
                 font=("Segoe UI", 11, "bold")).pack(side="left")
        self.rate_text = tk.StringVar(value="20")
        tk.Entry(row, textvariable=self.rate_text, width=12,
                 justify="center", bg="#100A1D", fg=TEXT,
                 insertbackground=TEXT, relief="flat", font=("Segoe UI", 12, "bold"),
                 highlightthickness=1, highlightbackground="#39205B",
                 highlightcolor=PURPLE_NEON).pack(side="right", ipady=8)

        duration_row = tk.Frame(settings, bg="#171024")
        duration_row.pack(fill="x", pady=6)
        tk.Label(duration_row, text="Duration (0 = unlimited)", bg="#171024",
                 fg=TEXT, font=("Segoe UI", 11, "bold")).pack(side="left")
        self.duration_text = tk.StringVar(value="10")
        tk.Entry(duration_row, textvariable=self.duration_text, width=12,
                 justify="center", bg="#100A1D", fg=TEXT,
                 insertbackground=TEXT, relief="flat", font=("Segoe UI", 12, "bold"),
                 highlightthickness=1, highlightbackground="#39205B",
                 highlightcolor=PURPLE_NEON).pack(side="right", ipady=8)

        self.start_button = tk.Button(
            panel, text="▶   START", command=self.start,
            bg="#7800FF", activebackground="#A855F7", fg="white",
            activeforeground="white", relief="flat", bd=0,
            font=("Segoe UI", 13, "bold"), height=2, cursor="hand2",
            highlightthickness=1, highlightbackground="#A855F7",
            highlightcolor="#A855F7")
        self.start_button.pack(fill="x", pady=5)
        self.stop_button = tk.Button(
            panel, text="■   STOP", command=self.stop,
            bg="#241A35", activebackground="#49305F", fg=TEXT,
            activeforeground="white", relief="flat", bd=0,
            font=("Segoe UI", 13, "bold"), height=2, state="disabled",
            cursor="hand2", highlightthickness=1,
            highlightbackground="#7800FF", highlightcolor="#A855F7")
        self.stop_button.pack(fill="x", pady=5)

        self.status = tk.StringVar(value="●  READY")
        tk.Label(panel, textvariable=self.status, bg="#171024", fg="#A855F7",
                 font=("Segoe UI", 12, "bold")).pack(pady=(6, 3))
        self.total_scrolls = 0
        self.counter_text = tk.StringVar(value="Total Scrolls: 0")
        tk.Label(panel, textvariable=self.counter_text, bg="#171024", fg=MUTED,
                 font=("Segoe UI", 11, "bold")).pack(pady=(0, 4))
        tk.Button(root, text="Join BRQ Discord",
                  command=lambda: webbrowser.open(DISCORD_INVITE_URL),
                  bg="#100A1D", activebackground="#171024", fg=TEXT,
                  activeforeground="white", relief="flat",
                  font=("Segoe UI", 11, "bold"), padx=10, pady=6,
                  highlightthickness=1, highlightbackground=PURPLE,
                  highlightcolor=PURPLE_NEON).pack(
                      fill="x", padx=35, pady=(0, 8))
        tk.Label(root,
                 text="⚡ BRQ  •  Powerful Tools, Unlimited Possibilities.",
                 bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(side="bottom", pady=8)
        self.root.after(100, self._refresh_counter)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def start(self) -> None:
        if self.running or (self.worker is not None and self.worker.is_alive()):
            return
        if platform.system() != "Windows":
            messagebox.showerror(APP_NAME, "This app is for Windows only.")
            return
        try:
            rate, duration = parse_run_settings(self.rate_text.get(), self.duration_text.get())
        except (ValueError, InvalidOperation) as exc:
            messagebox.showerror("Invalid value", str(exc) or "Enter valid numbers.")
            return
        self.stop_event.clear()
        self.running = True
        self.total_scrolls = 0
        self.counter_text.set("Total scrolls: 0")
        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.status.set("●  Running")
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
                with self.counter_lock:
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
        self.status.set(f"●  {status}")
        with self.counter_lock:
            total = self.total_scrolls
        self.counter_text.set(f"Total scrolls: {total}")

    def _refresh_counter(self) -> None:
        if self.closing or not self.root.winfo_exists():
            return
        if self.running:
            with self.counter_lock:
                total = self.total_scrolls
            self.counter_text.set(f"Total scrolls: {total}")
        self.root.after(100, self._refresh_counter)

    def stop(self) -> None:
        if self.running:
            self.status.set("●  Stopping…")
            self.stop_event.set()

    def close(self) -> None:
        self.closing = True
        self.stop_event.set()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    root.withdraw()
    if not activate_license(root):
        root.destroy()
        return
    ScrollApp(root)
    root.deiconify()
    root.mainloop()


if __name__ == "__main__":
    main()
