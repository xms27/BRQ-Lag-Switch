"""Support fallback entry point for the BRQ Lag Switch UI without activation."""
import tkinter as tk

from app import ScrollApp


def main() -> None:
    root = tk.Tk()
    ScrollApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
