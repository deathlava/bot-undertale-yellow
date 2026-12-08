import ctypes
import math
import threading
import tkinter as tk

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_NOACTIVATE = 0x08000000

COLOR_BOX = "#39ff6a"
COLOR_BULLET = "#ff4141"
COLOR_SOUL = "#3fd8ff"
COLOR_SAFE = "#39ff6a"
COLOR_WARN = "#ffd23f"
COLOR_DANGER = "#ff4141"
COLOR_PANEL_BG = "#0d0f14"


def rounded_rect(canvas, x1, y1, x2, y2, r, **kwargs):
    points = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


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
        self.canvas = tk.Canvas(self.root, bg="black", highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
        style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        ctypes.windll.user32.SetWindowLongW(
            hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE
        )
        self._started.set()
        self._tick()
        self.root.mainloop()

    def _draw_badge(self, x, y, label, sub, on):
        fg = COLOR_SAFE if on else "#8a8f98"
        bg = COLOR_PANEL_BG
        w = 132
        h = 34
        rounded_rect(self.canvas, x, y, x + w, y + h, 10, fill=bg, outline=fg, width=2)
        dot = fg if on else "#4a4f58"
        self.canvas.create_oval(x + 12, y + 13, x + 22, y + 23, fill=dot, outline="")
        self.canvas.create_text(x + 30, y + 17, text=label, anchor="w", fill=fg, font=("Segoe UI", 10, "bold"))
        self.canvas.create_text(x + 30, y + 27, text=sub, anchor="w", fill="#8a8f98", font=("Segoe UI", 7))

    def _danger_color(self, danger):
        if danger < 0.15:
            return COLOR_SAFE
        if danger < 0.5:
            return COLOR_WARN
        return COLOR_DANGER

    def _draw_hud(self, state, window_w):
        flags = state.get("flags", {})
        x = 12
        y = 12
        self._draw_badge(x, y, "ESQUIVE", "F8", flags.get("dodge", False))
        self._draw_badge(x + 142, y, "VISUEL", "F9", self.enabled)
        self._draw_badge(x + 284, y, "ASSIST COMBAT", "F10", flags.get("battle", False))

        danger = state.get("danger", 0.0)
        if state.get("in_battle"):
            bx, by = x, y + 44
            bw = 416
            bh = 12
            rounded_rect(self.canvas, bx, by, bx + bw, by + bh, 6, fill=COLOR_PANEL_BG, outline="#2a2f3a", width=1)
            fill_w = max(2, int(bw * min(1.0, danger)))
            color = self._danger_color(danger)
            rounded_rect(self.canvas, bx + 2, by + 2, bx + 2 + fill_w, by + bh - 2, 4, fill=color, outline="")
            label = "SANS DANGER" if danger < 0.15 else ("DANGER" if danger < 0.5 else "DANGER CRITIQUE")
            self.canvas.create_text(bx, by + bh + 12, text=label, anchor="w", fill=color, font=("Segoe UI", 8, "bold"))

    def _draw_scene(self, state):
        box = state.get("box")
        if not box:
            return
        bx, by, bw, bh = box
        self.canvas.create_rectangle(bx, by, bx + bw, by + bh, outline=COLOR_BOX, width=2)
        corner = min(18, bw // 4, bh // 4)
        for cx, cy, dx, dy in [(bx, by, 1, 1), (bx + bw, by, -1, 1), (bx, by + bh, 1, -1), (bx + bw, by + bh, -1, -1)]:
            self.canvas.create_line(cx, cy, cx + dx * corner, cy, fill=COLOR_BOX, width=4)
            self.canvas.create_line(cx, cy, cx, cy + dy * corner, fill=COLOR_BOX, width=4)

        for b in state.get("bullets", []):
            cx, cy = b["pos"]
            r = max(4, int(b.get("area", 16) ** 0.5) + 3)
            vx, vy = b.get("vel", (0.0, 0.0))
            speed = math.hypot(vx, vy)
            if speed > 0.5:
                scale = min(90.0, speed * 22.0) / speed
                tx, ty = cx + vx * scale, cy + vy * scale
                self.canvas.create_line(cx, cy, tx, ty, fill=COLOR_BULLET, width=2, dash=(4, 3))
            self.canvas.create_oval(
                cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3,
                outline=COLOR_BULLET, width=1, stipple="gray50", fill=COLOR_BULLET,
            )
            self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r, outline=COLOR_BULLET, width=2)

        soul = state.get("soul")
        if soul:
            cx, cy = soul
            direction = state.get("direction", "stay")
            if direction != "stay":
                vectors = {
                    "up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0),
                    "up-left": (-0.707, -0.707), "up-right": (0.707, -0.707),
                    "down-left": (-0.707, 0.707), "down-right": (0.707, 0.707),
                }
                dx, dy = vectors[direction]
                ax, ay = cx + dx * 46, cy + dy * 46
                self.canvas.create_line(cx + dx * 14, cy + dy * 14, ax, ay, fill=COLOR_SOUL, width=3, arrow="last")
            self.canvas.create_oval(cx - 11, cy - 11, cx + 11, cy + 11, outline=COLOR_SOUL, width=2)
            self.canvas.create_oval(cx - 4, cy - 4, cx + 4, cy + 4, fill=COLOR_SOUL, outline="")

    def _tick(self):
        try:
            state = self.get_state()
            wl, wt, wr, wb = self.get_window_rect()
            w = max(1, wr - wl)
            h = max(1, wb - wt)
            self.root.geometry(f"{w}x{h}+{wl}+{wt}")
            self.root.attributes("-topmost", True)
            self.canvas.delete("all")
            if self.enabled:
                if state.get("in_battle"):
                    self._draw_scene(state)
                    self._draw_attack_bar(state)
                if state.get("hp_low"):
                    self.canvas.create_rectangle(3, 3, w - 3, h - 3, outline=COLOR_DANGER, width=6)
                self._draw_hud(state, w)
                self._draw_status(state)
        except Exception:
            pass
        self.root.after(33, self._tick)

    def _draw_attack_bar(self, state):
        bar = state.get("attack_bar")
        if not bar:
            return
        bar_x, target_x = bar
        box = state.get("box")
        if not box:
            return
        bx, by, bw, bh = box
        self.canvas.create_line(target_x, by, target_x, by + bh, fill=COLOR_SAFE, width=2, dash=(3, 3))
        self.canvas.create_line(bar_x, by, bar_x, by + bh, fill="#ffffff", width=3)

    def _draw_status(self, state):
        y = self.root.winfo_height() - 30
        box = "Boite OK" if state.get("box") else "Boite --"
        soul = "Ame OK" if state.get("soul") else "Ame --"
        menu = "Menu OK" if state.get("menu") else "Menu --"
        n = len(state.get("bullets", []))
        color = COLOR_SAFE if state.get("in_battle") else "#8a8f98"
        self.canvas.create_text(
            12, y, anchor="w",
            text=f"{box}   {soul}   {menu}   Projectiles {n}",
            fill=color, font=("Segoe UI", 9, "bold"),
        )

    def close(self):
        try:
            self.root.quit()
            self.root.destroy()
        except Exception:
            pass
