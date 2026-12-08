import subprocess
import sys
import tkinter as tk
from tkinter import ttk

from .config import load_boss_profiles

COLOR_BG = "#12141a"
COLOR_CARD = "#1b1f29"
COLOR_FG = "#e8eaf0"
COLOR_DIM = "#8a8f98"
COLOR_OK = "#39ff6a"
COLOR_BAD = "#ff4141"
COLOR_WARN = "#ffd23f"
COLOR_ACCENT = "#3fd8ff"


class ControlPanel:
    def __init__(self, cfg, flags, state, state_lock, overlay, running, on_panic, on_fullauto=None):
        self.cfg = cfg
        self.flags = flags
        self.state = state
        self.state_lock = state_lock
        self.overlay = overlay
        self.running = running
        self.on_panic = on_panic
        self.on_fullauto = on_fullauto or (lambda on: None)

        self.root = tk.Tk()
        self.root.title("UTY Bot")
        self.root.configure(bg=COLOR_BG)
        self.root.geometry("360x730")
        self.root.resizable(False, False)
        self.root.attributes("-topmost", True)

        title = tk.Label(
            self.root, text="🛡️  UTY Bot — Assistance", bg=COLOR_BG, fg=COLOR_FG,
            font=("Segoe UI", 14, "bold"),
        )
        title.pack(pady=(14, 4))

        self.status_label = tk.Label(
            self.root, text="Démarrage...", bg=COLOR_BG, fg=COLOR_DIM, font=("Segoe UI", 9)
        )
        self.status_label.pack()

        card = tk.Frame(self.root, bg=COLOR_CARD, padx=14, pady=10)
        card.pack(fill="x", padx=14, pady=10)

        self.detect_label = tk.Label(
            card, text="Détection : —", bg=COLOR_CARD, fg=COLOR_FG, font=("Consolas", 10)
        )
        self.detect_label.pack(anchor="w")

        self.danger_canvas = tk.Canvas(card, width=290, height=14, bg="#0d0f14", highlightthickness=0)
        self.danger_canvas.pack(fill="x", pady=(8, 2))
        self.danger_label = tk.Label(
            card, text="Danger : —", bg=COLOR_CARD, fg=COLOR_DIM, font=("Segoe UI", 8)
        )
        self.danger_label.pack(anchor="w")
        self.hp_label = tk.Label(
            card, text="HP : —", bg=COLOR_CARD, fg=COLOR_DIM, font=("Segoe UI", 8, "bold")
        )
        self.hp_label.pack(anchor="w")

        toggles = tk.Frame(self.root, bg=COLOR_BG)
        toggles.pack(fill="x", padx=14, pady=2)

        boss_row = tk.Frame(self.root, bg=COLOR_BG)
        boss_row.pack(fill="x", padx=14)
        tk.Label(boss_row, text="Boss / zone :", bg=COLOR_BG, fg=COLOR_FG, font=("Segoe UI", 9)).pack(side="left")
        self.profiles = load_boss_profiles()
        self.profile_names = [p["name"] for p in self.profiles] or ["Aucun (auto)"]
        self.boss_var = tk.StringVar(value=self.profile_names[0])
        combo = ttk.Combobox(
            boss_row, textvariable=self.boss_var, values=self.profile_names,
            state="readonly", width=26, font=("Segoe UI", 9),
        )
        combo.pack(side="left", padx=8)
        self.boss_desc = tk.Label(
            self.root, text="", bg=COLOR_BG, fg=COLOR_DIM, font=("Segoe UI", 8),
            wraplength=320, justify="left",
        )
        self.boss_desc.pack(anchor="w", padx=16)

        def on_boss_selected(event=None):
            name = self.boss_var.get()
            self.state["boss_profile"] = name
            for p in self.profiles:
                if p["name"] == name:
                    self.boss_desc.config(text=p.get("description", ""))
                    break

        combo.bind("<<ComboboxSelected>>", on_boss_selected)
        on_boss_selected()
        self.vars = {
            "dodge": tk.BooleanVar(value=flags["dodge"]),
            "overlay": tk.BooleanVar(value=flags["overlay"]),
            "battle": tk.BooleanVar(value=False),
            "dialogue": tk.BooleanVar(value=False),
            "mercy": tk.BooleanVar(value=False),
            "kill": tk.BooleanVar(value=False),
            "neutral": tk.BooleanVar(value=False),
            "heal": tk.BooleanVar(value=False),
            "adventure": tk.BooleanVar(value=False),
        }
        self._make_toggle(toggles, "Esquive automatique", "F8", "dodge")
        self._make_toggle(toggles, "Aide visuelle (overlay)", "F9", "overlay")
        self._make_toggle(toggles, "Assist combat (auto-frappe)", "F10", "battle")
        self._make_toggle(toggles, "Dialogue auto (avance tout seul)", "F11", "dialogue")
        self._make_toggle(toggles, "Mercy auto (épargne l'ennemi)", "F7", "mercy")
        self._make_toggle(toggles, "Auto-kill (attaque tout seul)", "F6", "kill")
        self._make_toggle(toggles, "Auto neutre (tue puis épargne)", "F5", "neutral")
        self._make_toggle(toggles, "Auto-soin (objet 1 si HP bas)", "F4", "heal")
        self._make_toggle(toggles, "Auto-aventure (marche + parle, expérimental)", "F3", "adventure")

        buttons = tk.Frame(self.root, bg=COLOR_BG)
        buttons.pack(fill="x", padx=14, pady=(10, 4))
        tk.Button(
            buttons, text="🔍 Debug", command=self._open_debug, bg=COLOR_CARD, fg=COLOR_FG,
            activebackground="#262b38", activeforeground=COLOR_FG, relief="flat", width=12,
            font=("Segoe UI", 9, "bold"), cursor="hand2",
        ).pack(side="left", expand=True, fill="x", padx=(0, 6))
        tk.Button(
            buttons, text="🎯 Calibrer", command=self._open_calibrate, bg=COLOR_CARD, fg=COLOR_FG,
            activebackground="#262b38", activeforeground=COLOR_FG, relief="flat", width=12,
            font=("Segoe UI", 9, "bold"), cursor="hand2",
        ).pack(side="left", expand=True, fill="x", padx=(0, 6))
        tk.Button(
            buttons, text="🛑 Panique", command=self._panic, bg="#3a1418", fg=COLOR_BAD,
            activebackground="#571a20", activeforeground=COLOR_BAD, relief="flat", width=12,
            font=("Segoe UI", 9, "bold"), cursor="hand2",
        ).pack(side="left", expand=True, fill="x")

        hint = tk.Label(
            self.root,
            text="Maintiens Ctrl pour faire défiler le texte.\nF12 = arrêt d'urgence. Clique sur le jeu avant de jouer.",
            bg=COLOR_BG, fg=COLOR_DIM, font=("Segoe UI", 8), justify="center",
        )
        hint.pack(pady=(8, 10))

        fullauto_frame = tk.Frame(self.root, bg=COLOR_CARD)
        fullauto_frame.pack(fill="x", padx=14, pady=(8, 2))
        self.vars["fullauto"] = tk.BooleanVar(value=False)
        fa_cb = tk.Checkbutton(
            fullauto_frame, text="🤖 FULL AUTO (tout le jeu tout seul)", variable=self.vars["fullauto"],
            bg=COLOR_CARD, fg=COLOR_ACCENT, selectcolor="#0d0f14",
            activebackground=COLOR_CARD, activeforeground=COLOR_ACCENT,
            font=("Segoe UI", 10, "bold"), command=self._apply_fullauto, cursor="hand2",
        )
        fa_cb.pack(anchor="w", padx=6)
        tk.Label(fullauto_frame, text="F2", bg=COLOR_CARD, fg=COLOR_ACCENT, font=("Consolas", 9, "bold")).pack(anchor="e", padx=8)

        route_frame = tk.Frame(self.root, bg=COLOR_BG)
        route_frame.pack(fill="x", padx=14)
        tk.Label(route_frame, text="Route :", bg=COLOR_BG, fg=COLOR_FG, font=("Segoe UI", 9)).pack(side="left")
        self.route_var = tk.StringVar(value=self.state.get("route", "Pacifiste"))
        for name in ("Pacifiste", "Neutre", "Génocide"):
            tk.Radiobutton(
                route_frame, text=name, value=name, variable=self.route_var,
                bg=COLOR_BG, fg=COLOR_FG, selectcolor="#0d0f14",
                activebackground=COLOR_BG, activeforeground=COLOR_FG,
                font=("Segoe UI", 9), command=self._apply_route, cursor="hand2",
            ).pack(side="left", padx=4)

        self.root.protocol("WM_DELETE_WINDOW", self._panic)
        self._refresh()

    def _make_toggle(self, parent, label, hotkey, key):
        row = tk.Frame(parent, bg=COLOR_CARD)
        row.pack(fill="x", pady=3, ipadx=4, ipady=2)
        cb = tk.Checkbutton(
            row, text=label, variable=self.vars[key], bg=COLOR_CARD, fg=COLOR_FG,
            selectcolor="#0d0f14", activebackground=COLOR_CARD, activeforeground=COLOR_FG,
            font=("Segoe UI", 10), command=lambda: self._apply_toggle(key), cursor="hand2",
        )
        cb.pack(side="left", padx=6)
        tk.Label(row, text=hotkey, bg=COLOR_CARD, fg=COLOR_ACCENT, font=("Consolas", 9, "bold")).pack(side="right", padx=8)

    def _apply_toggle(self, key):
        value = self.vars[key].get()
        if key == "dodge":
            self.flags["dodge"] = value
        elif key == "overlay":
            self.overlay.enabled = value
            self.flags["overlay"] = value
        elif key == "battle":
            self.state["battle_enabled"] = value
        elif key == "dialogue":
            self.state["dialogue_enabled"] = value
        elif key == "mercy":
            self.state["mercy_enabled"] = value
        elif key == "kill":
            self.state["kill_enabled"] = value
        elif key == "neutral":
            self.state["neutral_enabled"] = value
        elif key == "heal":
            self.state["heal_enabled"] = value
        elif key == "adventure":
            self.state["adventure_enabled"] = value

    def _sync_toggles(self):
        self.vars["dodge"].set(bool(self.flags["dodge"]))
        self.vars["overlay"].set(bool(self.flags.get("overlay", False)))
        self.vars["battle"].set(bool(self.state.get("battle_enabled", False)))
        self.vars["dialogue"].set(bool(self.state.get("dialogue_enabled", False)))
        self.vars["mercy"].set(bool(self.state.get("mercy_enabled", False)))
        self.vars["kill"].set(bool(self.state.get("kill_enabled", False)))
        self.vars["neutral"].set(bool(self.state.get("neutral_enabled", False)))
        self.vars["heal"].set(bool(self.state.get("heal_enabled", False)))
        self.vars["adventure"].set(bool(self.state.get("adventure_enabled", False)))
        self.vars["fullauto"].set(bool(self.state.get("fullauto_enabled", False)))
        self.route_var.set(self.state.get("route", "Pacifiste"))

    def _apply_fullauto(self):
        self.on_fullauto(self.vars["fullauto"].get())

    def _apply_route(self):
        self.state["route"] = self.route_var.get()

    def _open_debug(self):
        subprocess.Popen([sys.executable, sys.argv[0], "--debug"], cwd=".")

    def _open_calibrate(self):
        subprocess.Popen([sys.executable, sys.argv[0], "--calibrate"], cwd=".")

    def _panic(self):
        self.on_panic()
        try:
            self.root.destroy()
        except Exception:
            pass

    def _refresh(self):
        with self.state_lock:
            snapshot = dict(self.state)
        self._sync_toggles()
        if snapshot.get("error"):
            self.status_label.config(text=f"❌ {snapshot['error']}", fg=COLOR_BAD)
        elif snapshot.get("window_title"):
            exe = snapshot.get("window_exe")
            label = snapshot["window_title"]
            if exe:
                label = f"{label} ({exe})"
            self.status_label.config(text=f"✅ Jeu trouvé : {label}", fg=COLOR_OK)
        else:
            self.status_label.config(text="Recherche du jeu...", fg=COLOR_DIM)
        box = "✔" if snapshot.get("in_battle") and snapshot.get("box") else "✖"
        soul = "✔" if snapshot.get("soul") else "✖"
        menu = "✔" if snapshot.get("menu") else "✖"
        bullets = len(snapshot.get("bullets", [])) if snapshot.get("in_battle") else 0
        color = COLOR_OK if snapshot.get("in_battle") else COLOR_DIM
        self.detect_label.config(
            text=f"Détection :  Boîte {box}  Âme {soul}  Menu {menu}  Proj {bullets}", fg=color
        )
        self.danger_canvas.delete("all")
        danger = float(snapshot.get("danger", 0.0))
        if snapshot.get("in_battle"):
            w = 290
            fill_w = max(2, int(w * min(1.0, danger)))
            color = COLOR_OK if danger < 0.15 else (COLOR_WARN if danger < 0.5 else COLOR_BAD)
            self.danger_canvas.create_rectangle(0, 0, w, 14, outline="#2a2f3a", width=1)
            self.danger_canvas.create_rectangle(2, 2, fill_w, 12, fill=color, outline="")
            label = "SANS DANGER" if danger < 0.15 else ("DANGER" if danger < 0.5 else "DANGER CRITIQUE")
            self.danger_label.config(text=f"Danger : {label}", fg=color)
        else:
            self.danger_label.config(text="Danger : — (hors combat)", fg=COLOR_DIM)
        hp_ratio = snapshot.get("hp_ratio")
        if hp_ratio is not None:
            pct = int(hp_ratio * 100)
            if snapshot.get("hp_low"):
                self.hp_label.config(text=f"HP : {pct}%  ⚠ BAS", fg=COLOR_BAD)
            else:
                self.hp_label.config(text=f"HP : {pct}%", fg=COLOR_OK if pct > 60 else COLOR_WARN)
        else:
            self.hp_label.config(text="HP : —", fg=COLOR_DIM)
        self.root.after(200, self._refresh)

    def run(self):
        self.root.mainloop()
