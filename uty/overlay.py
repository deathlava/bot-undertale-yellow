import ctypes
import threading
import tkinter as tk

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_NOACTIVATE = 0x08000000
HWND_TOPMOST = -1
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_NOACTIVATE = 0x0010


class Overlay:
    def __init__(self, get_state, get_window_rect):
        self.get_state = get_state
        self.get_window_rect = get_window_rect
        self.enabled = False
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._started = threading.Event()
        self._thread.start()
        self._started.wait(timeout=5)

    def _run(self):
        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-transparentcolor", "black")
        self.root.config(bg="black")
        self.canvas = tk.Canvas(self.root, bg="black", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
        style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        ctypes.windll.user32.SetWindowLongW(
            hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE
        )
        self._started.set()
        self._tick()
        self.root.mainloop()

    def _tick(self):
        try:
            state = self.get_state()
            wl, wt, wr, wb = self.get_window_rect()
            w = max(1, wr - wl)
            h = max(1, wb - wt)
            self.root.geometry(f"{w}x{h}+{wl}+{wt}")
            if self.enabled and state.get("in_battle"):
                self.canvas.delete("all")
                box = state.get("box")
                if box:
                    bx, by, bw, bh = box
                    self.canvas.create_rectangle(bx, by, bx + bw, by + bh, outline="#00ff00", width=2)
                for b in state.get("bullets", []):
                    cx, cy = b["pos"]
                    r = max(3, int(b.get("area", 9) ** 0.5) + 3)
                    self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r, outline="#ff3030", width=2)
                soul = state.get("soul")
                if soul:
                    cx, cy = soul
                    self.canvas.create_oval(cx - 10, cy - 10, cx + 10, cy + 10, outline="#00e5ff", width=2)
            else:
                self.canvas.delete("all")
        except Exception:
            pass
        self.root.after(66, self._tick)

    def close(self):
        try:
            self.root.quit()
            self.root.destroy()
        except Exception:
            pass
