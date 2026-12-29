"""Shared activity feedback for background work in desktop windows."""

from tkinter import ttk


class Activity:
    def __init__(self, window):
        self.window = window
        self.bar = ttk.Progressbar(window, mode="indeterminate")
        self.title = None

    def set(self, busy, message="Working…"):
        if busy:
            if self.title is None:
                self.title = self.window.title()
                self.bar.place(x=0, y=0, relwidth=1, height=5)
                self.bar.lift()
                self.bar.start(18)
            self.window.title(f"{message}  |  {self.title}")
        elif self.title is not None:
            self.bar.stop()
            self.bar.place_forget()
            self.window.title(self.title)
            self.title = None
