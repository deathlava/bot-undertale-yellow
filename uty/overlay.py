import ctypes
import math
import threading
import time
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
COLOR_DIM = "#8a8f98"

BULLET_COLORS = {
    "white": "#ff4141",
    "blue": "#3f9bff",
    "orange": "#ff9f3f",
    "green": "#39ff6a",
    "purple": "#b36bff",
}

BADGES = [
    ("dodge", "ESQUIVE", "F8"),
    ("overlay", "VISUEL", "F9"),
    ("battle", "FRAPPE", "F10"),
    ("dialogue", "DIALOGUE", "F11"),
    ("mercy", "MERCY", "F7"),
    ("kill", "KILL", "F6"),
    ("neutral", "NEUTRE", "F5"),
    ("heal", "SOIN", "F4"),
    ("adventure", "AVENTURE", "F3"),
]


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
        self.compact = True
        self.vignette = False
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

    def _danger_color(self, danger):
        if danger < 0.15:
            return COLOR_SAFE
        if danger < 0.5:
            return COLOR_WARN
        return COLOR_DANGER

    def _draw_badge(self, x, y, label, sub, on, accent=False):
        if on:
            fg = COLOR_WARN if accent else COLOR_SAFE
        else:
            fg = "#5a5f68"
        w = 96
        h = 30
        rounded_rect(self.canvas, x, y, x + w, y + h, 8, fill=COLOR_PANEL_BG, outline=fg, width=2 if on else 1)
        dot = fg if on else "#3a3f48"
        self.canvas.create_oval(x + 9, y + 12, x + 17, y + 20, fill=dot, outline="")
        self.canvas.create_text(x + 24, y + 9, text=label, anchor="w", fill=fg, font=("Segoe UI", 9, "bold"))
        self.canvas.create_text(x + 24, y + 20, text=sub, anchor="w", fill="#6a6f78", font=("Segoe UI", 7))

    def _draw_hud(self, state, window_w):
        flags = state.get("flags", {})
        x = 12
        y = 12
        cols = 3
        bw = 96
        bh = 30
        gap = 8
        panel_w = cols * bw + (cols - 1) * gap + 24
        rows = (len(BADGES) + cols - 1) // cols
        extra = 88
        panel_h = 16 + rows * (bh + gap) + extra
        rounded_rect(self.canvas, x - 6, y - 6, x - 6 + panel_w, y - 6 + panel_h, 12, fill=COLOR_PANEL_BG, outline="#2a2f3a", width=1)

        self.canvas.create_text(x + 6, y + 2, text="UTY BOT", anchor="w", fill="#ffffff", font=("Segoe UI", 10, "bold"))
        route = state.get("route")
        if state.get("fullauto_enabled") and route:
            self.canvas.create_text(
                x + panel_w - 18, y + 4, text=f"FULL AUTO · {route}", anchor="e",
                fill=COLOR_WARN, font=("Segoe UI", 8, "bold"),
            )
        y += 22
        for i, (key, label, hotkey) in enumerate(BADGES):
            col = i % cols
            row = i // cols
            on = self.enabled if key == "overlay" else bool(flags.get(key, False))
            self._draw_badge(x + 6 + col * (bw + gap), y + row * (bh + gap), label, hotkey, on, accent=key == "dodge")

        y += rows * (bh + gap) + 2

        in_battle = state.get("in_battle")
        danger = float(state.get("danger", 0.0))
        gw = panel_w - 24
        self.canvas.create_text(x + 6, y, text="DANGER", anchor="w", fill=COLOR_DIM, font=("Segoe UI", 7, "bold"))
        gy = y + 12
        rounded_rect(self.canvas, x + 6, gy, x + 6 + gw, gy + 10, 5, fill="#161a22", outline="#2a2f3a", width=1)
        if in_battle:
            fill_w = max(3, int((gw - 4) * min(1.0, danger)))
            color = self._danger_color(danger)
            rounded_rect(self.canvas, x + 8, gy + 2, x + 8 + fill_w, gy + 8, 3, fill=color, outline="")
            label = "CALME" if danger < 0.15 else ("DANGER" if danger < 0.5 else "CRITIQUE")
            self.canvas.create_text(x + 6 + gw, y, text=label, anchor="e", fill=color, font=("Segoe UI", 7, "bold"))
        else:
            self.canvas.create_text(x + 6 + gw, y, text="—", anchor="e", fill="#4a4f58", font=("Segoe UI", 7, "bold"))
        y = gy + 16

        hp_ratio = state.get("hp_ratio")
        self.canvas.create_text(x + 6, y, text="HP", anchor="w", fill=COLOR_DIM, font=("Segoe UI", 7, "bold"))
        hy = y + 12
        rounded_rect(self.canvas, x + 6, hy, x + 6 + gw, hy + 10, 5, fill="#161a22", outline="#2a2f3a", width=1)
        if hp_ratio is not None:
            pct = max(0.0, min(1.0, float(hp_ratio)))
            fill_w = max(3, int((gw - 4) * pct))
            color = COLOR_SAFE if pct > 0.6 else (COLOR_WARN if pct > 0.35 else COLOR_DANGER)
            rounded_rect(self.canvas, x + 8, hy + 2, x + 8 + fill_w, hy + 8, 3, fill=color, outline="")
            self.canvas.create_text(
                x + 6 + gw, y, text=f"{int(pct * 100)}%", anchor="e",
                fill=color, font=("Segoe UI", 7, "bold"),
            )
        else:
            self.canvas.create_text(x + 6 + gw, y, text="—", anchor="e", fill="#4a4f58", font=("Segoe UI", 7, "bold"))

    def _draw_scene(self, state, compact=True):
        box = state.get("box")
        if not box:
            return
        bx, by, bw, bh = box
        lw = 1 if compact else 2
        self.canvas.create_rectangle(bx, by, bx + bw, by + bh, outline=COLOR_BOX, width=lw)
        if not compact:
            corner = min(18, bw // 4, bh // 4)
            for cx, cy, dx, dy in [(bx, by, 1, 1), (bx + bw, by, -1, 1), (bx, by + bh, 1, -1), (bx + bw, by + bh, -1, -1)]:
                self.canvas.create_line(cx, cy, cx + dx * corner, cy, fill=COLOR_BOX, width=4)
                self.canvas.create_line(cx, cy, cx, cy + dy * corner, fill=COLOR_BOX, width=4)

        for b in state.get("bullets", []):
            cx, cy = b["pos"]
            color = BULLET_COLORS.get(b.get("color", "white"), COLOR_BULLET)
            r = max(4, int(b.get("area", 16) ** 0.5) + 3)
            vx, vy = b.get("vel", (0.0, 0.0))
            speed = math.hypot(vx, vy)
            if speed > 0.5:
                scale = min(50.0 if compact else 90.0, speed * 22.0) / speed
                tx, ty = cx + vx * scale, cy + vy * scale
                self.canvas.create_line(cx, cy, tx, ty, fill=color, width=1 if compact else 2, dash=(4, 3))
            if not compact:
                self.canvas.create_oval(
                    cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3,
                    outline=color, width=1, stipple="gray50", fill=color,
                )
            self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r, outline=color, width=lw)

        soul = state.get("soul")
        if soul:
            cx, cy = soul
            target = state.get("dodge_target")
            direction = state.get("direction", "stay")
            sr = 8 if compact else 11
            if target and direction != "stay":
                tx, ty = target
                self.canvas.create_line(cx, cy, tx, ty, fill=COLOR_SOUL, width=1 if compact else 2, dash=(5, 4))
                self.canvas.create_oval(tx - 6, ty - 6, tx + 6, ty + 6, outline=COLOR_SOUL, width=1 if compact else 2)
            elif direction != "stay":
                vectors = {
                    "up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0),
                    "up-left": (-0.707, -0.707), "up-right": (0.707, -0.707),
                    "down-left": (-0.707, 0.707), "down-right": (0.707, 0.707),
                }
                dx, dy = vectors[direction]
                ax, ay = cx + dx * 46, cy + dy * 46
                self.canvas.create_line(cx + dx * 14, cy + dy * 14, ax, ay, fill=COLOR_SOUL, width=3, arrow="last")
            self.canvas.create_oval(cx - sr, cy - sr, cx + sr, cy + sr, outline=COLOR_SOUL, width=1 if compact else 2)
            self.canvas.create_oval(cx - 3, cy - 3, cx + 3, cy + 3, fill=COLOR_SOUL, outline="")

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

    def _draw_vignette(self, state, w, h):
        danger = float(state.get("danger", 0.0))
        if state.get("in_battle") and danger > 0.5:
            width = 2 + int((danger - 0.5) * 16)
            stipple = "gray75" if danger < 0.8 else "gray50"
            for args in [(0, 0, w, 8), (0, h - 8, w, h), (0, 0, 8, h), (w - 8, 0, w, h)]:
                self.canvas.create_rectangle(*args, fill=COLOR_DANGER, outline="", stipple=stipple)
        if state.get("hp_low"):
            blink = int(time.monotonic() * 2.5) % 2 == 0
            if blink:
                self.canvas.create_rectangle(3, 3, w - 3, h - 3, outline=COLOR_DANGER, width=6)

    def _draw_status(self, state):
        y = self.root.winfo_height() - 28
        box = "Boite OK" if state.get("box") else "Boite --"
        soul = "Ame OK" if state.get("soul") else "Ame --"
        menu = "Menu OK" if state.get("menu") else "Menu --"
        n = len(state.get("bullets", []))
        fps = state.get("fps")
        fps_text = f"  {fps:.0f} img/s" if isinstance(fps, (int, float)) and fps > 0 else ""
        color = COLOR_SAFE if state.get("in_battle") else COLOR_DIM
        self.canvas.create_text(
            12, y, anchor="w",
            text=f"{box}   {soul}   {menu}   Projectiles {n}{fps_text}",
            fill=color, font=("Segoe UI", 9, "bold"),
        )

    def _draw_mini(self, state):
        on = bool(state.get("fullauto_enabled"))
        flags = state.get("flags", {})
        active = on or flags.get("dodge") or flags.get("battle")
        color = COLOR_WARN if on else (COLOR_SAFE if active else "#4a4f58")
        self.canvas.create_oval(10, 10, 20, 20, fill=color, outline="")

    def _draw_compact_hud(self, state):
        x = 12
        y = 10
        gw = 150
        hp_ratio = state.get("hp_ratio")
        danger = float(state.get("danger", 0.0))
        rounded_rect(self.canvas, x - 4, y - 4, x + gw + 34, y + 22, 8, fill=COLOR_PANEL_BG, outline="#2a2f3a", width=1)
        if hp_ratio is not None:
            pct = max(0.0, min(1.0, float(hp_ratio)))
            fill_w = max(3, int(gw * pct))
            color = COLOR_SAFE if pct > 0.6 else (COLOR_WARN if pct > 0.35 else COLOR_DANGER)
            self.canvas.create_rectangle(x, y, x + gw, y + 8, fill="#161a22", outline="")
            self.canvas.create_rectangle(x, y, x + fill_w, y + 8, fill=color, outline="")
        else:
            self.canvas.create_text(x + gw / 2, y + 4, text="HP --", fill="#4a4f58", font=("Segoe UI", 7))
        dcolor = self._danger_color(danger)
        self.canvas.create_oval(x + gw + 10, y - 1, x + gw + 20, y + 9, fill=dcolor, outline="")
        n = len(state.get("bullets", []))
        self.canvas.create_text(x + gw + 26, y + 4, text=str(n), fill=COLOR_DIM, font=("Segoe UI", 7))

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
                in_battle = state.get("in_battle")
                if self.compact:
                    if in_battle:
                        self._draw_scene(state, compact=True)
                        self._draw_attack_bar(state)
                        self._draw_compact_hud(state)
                    else:
                        self._draw_mini(state)
                else:
                    if in_battle:
                        self._draw_scene(state, compact=False)
                        self._draw_attack_bar(state)
                    self._draw_vignette(state, w, h)
                    self._draw_hud(state, w)
                    self._draw_status(state)
        except Exception:
            pass
        self.root.after(33, self._tick)

    def close(self):
        try:
            self.root.quit()
            self.root.destroy()
        except Exception:
            pass
