import subprocess
import sys
import tkinter as tk
from tkinter import ttk

from .config import load_boss_profiles, save_config

COLOR_BG = "#12141a"
COLOR_CARD = "#1b1f29"
COLOR_FG = "#e8eaf0"
COLOR_DIM = "#8a8f98"
COLOR_OK = "#39ff6a"
COLOR_BAD = "#ff4141"
COLOR_WARN = "#ffd23f"
COLOR_ACCENT = "#3fd8ff"

TOGGLE_KEYS = ("dodge", "overlay", "battle", "dialogue", "mercy", "kill", "neutral", "heal", "adventure")

HELP_TEXT = """COMMENT UTILISER LE BOT

1. Lance Undertale Yellow en mode FENETRE (pas plein ecran exclusif).
2. Clique sur la fenetre du jeu pour lui donner le focus.
3. Dans ce panneau :
   - Choisis ta ROUTE (Pacifiste / Neutre / Genocide).
   - Choisis le BOSS en cours dans la liste (reglages d'esquive).
   - Coche ce que tu veux, ou appuie sur F2 : FULL AUTO.
4. Astuce : F9 affiche par-dessus le jeu ce que le bot voit.

RACCOURCIS
  F2  FULL AUTO (tout selon la route)      F3  Auto-aventure
  F4  Auto-soin         F5  Auto neutre    F6  Auto-kill
  F7  Mercy auto        F8  Esquive        F9  Visuel
  F10 Assist combat    F11 Dialogue auto  F12 PANIQUE (tout coupe)

Le bot retient tes reglages d'une session a l'autre.
Maintiens Ctrl pour faire defiler le texte rapidement.
"""


class ControlPanel:
    def __init__(self, cfg, flags, state, state_lock, overlay, running, on_panic, on_fullauto=None, config_path="config.json"):
        self.cfg = cfg
        self.flags = flags
        self.state = state
        self.state_lock = state_lock
        self.overlay = overlay
        self.running = running
        self.on_panic = on_panic
        self.on_fullauto = on_fullauto or (lambda on: None)
        self._config_path = config_path

        self.root = tk.Tk()
        self.root.title("UTY Bot")
        self.root.configure(bg=COLOR_BG)
        screen_h = self.root.winfo_screenheight()
        panel_h = max(420, min(760, screen_h - 80))
        self.root.geometry(f"396x{panel_h}")
        self.root.resizable(False, False)
        self.root.attributes("-topmost", True)

        canvas = tk.Canvas(self.root, bg=COLOR_BG, highlightthickness=0)
        scrollbar = tk.Scrollbar(self.root, orient="vertical", command=canvas.yview)
        self.body = tk.Frame(canvas, bg=COLOR_BG)
        self.body.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=self.body, anchor="nw", width=376)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        def _on_wheel(event):
            canvas.yview_scroll(-1 * (event.delta // 120), "units")

        canvas.bind_all("<MouseWheel>", _on_wheel)

        title = tk.Label(
            self.body, text="\U0001f6e1\ufe0f  UTY Bot \u2014 Assistance", bg=COLOR_BG, fg=COLOR_FG,
            font=("Segoe UI", 14, "bold"),
        )
        title.pack(pady=(10, 2))

        self.status_label = tk.Label(
            self.body, text="D\u00e9marrage...", bg=COLOR_BG, fg=COLOR_DIM, font=("Segoe UI", 9)
        )
        self.status_label.pack()

        card = tk.Frame(self.body, bg=COLOR_CARD, padx=14, pady=8)
        card.pack(fill="x", padx=10, pady=(8, 4))

        self.detect_label = tk.Label(
            card, text="D\u00e9tection : \u2014", bg=COLOR_CARD, fg=COLOR_FG, font=("Consolas", 9)
        )
        self.detect_label.pack(anchor="w")

        self.danger_canvas = tk.Canvas(card, width=300, height=12, bg="#0d0f14", highlightthickness=0)
        self.danger_canvas.pack(fill="x", pady=(6, 2))
        self.danger_label = tk.Label(
            card, text="Danger : \u2014", bg=COLOR_CARD, fg=COLOR_DIM, font=("Segoe UI", 8)
        )
        self.danger_label.pack(anchor="w")
        self.hp_label = tk.Label(
            card, text="HP : \u2014", bg=COLOR_CARD, fg=COLOR_DIM, font=("Segoe UI", 9, "bold")
        )
        self.hp_label.pack(anchor="w")

        view_row = tk.Frame(card, bg=COLOR_CARD)
        view_row.pack(fill="x", pady=(6, 0))
        self.compact_var = tk.BooleanVar(value=bool(self.cfg.get("overlay", {}).get("compact", True)))
        tk.Checkbutton(
            view_row, text="HUD discret", variable=self.compact_var, bg=COLOR_CARD, fg=COLOR_FG,
            selectcolor="#0d0f14", activebackground=COLOR_CARD, activeforeground=COLOR_FG,
            font=("Segoe UI", 8), command=self._apply_compact, cursor="hand2",
        ).pack(side="left")
        self.vignette_var = tk.BooleanVar(value=bool(self.cfg.get("overlay", {}).get("vignette", False)))
        tk.Checkbutton(
            view_row, text="Vignette danger", variable=self.vignette_var, bg=COLOR_CARD, fg=COLOR_FG,
            selectcolor="#0d0f14", activebackground=COLOR_CARD, activeforeground=COLOR_FG,
            font=("Segoe UI", 8), command=self._apply_vignette, cursor="hand2",
        ).pack(side="left", padx=(10, 0))

        fullauto_frame = tk.Frame(self.body, bg=COLOR_CARD)
        fullauto_frame.pack(fill="x", padx=10, pady=(6, 2))
        self.vars = {}
        self.vars["fullauto"] = tk.BooleanVar(value=False)
        fa_cb = tk.Checkbutton(
            fullauto_frame, text="\U0001f916 FULL AUTO (tout le jeu tout seul)", variable=self.vars["fullauto"],
            bg=COLOR_CARD, fg=COLOR_ACCENT, selectcolor="#0d0f14",
            activebackground=COLOR_CARD, activeforeground=COLOR_ACCENT,
            font=("Segoe UI", 11, "bold"), command=self._apply_fullauto, cursor="hand2",
        )
        fa_cb.pack(anchor="w", padx=6, pady=(2, 0))
        fa_row = tk.Frame(fullauto_frame, bg=COLOR_CARD)
        fa_row.pack(fill="x", padx=6, pady=(0, 4))
        tk.Label(fa_row, text="Route :", bg=COLOR_CARD, fg=COLOR_FG, font=("Segoe UI", 9)).pack(side="left")
        self.route_var = tk.StringVar(value=self.state.get("route", "Pacifiste"))
        for name in ("Pacifiste", "Neutre", "G\u00e9nocide"):
            tk.Radiobutton(
                fa_row, text=name, value=name, variable=self.route_var,
                bg=COLOR_CARD, fg=COLOR_FG, selectcolor="#0d0f14",
                activebackground=COLOR_CARD, activeforeground=COLOR_FG,
                font=("Segoe UI", 9), command=self._apply_route, cursor="hand2",
            ).pack(side="left", padx=4)
        tk.Label(fa_row, text="F2", bg=COLOR_CARD, fg=COLOR_ACCENT, font=("Consolas", 9, "bold")).pack(side="right")

        tk.Label(self.body, text="\u2014  COMBAT  \u2014", bg=COLOR_BG, fg=COLOR_DIM, font=("Segoe UI", 8, "bold")).pack(pady=(8, 0))
        toggles = tk.Frame(self.body, bg=COLOR_BG)
        toggles.pack(fill="x", padx=10)

        self.vars["dodge"] = tk.BooleanVar(value=bool(flags["dodge"]))
        self.vars["overlay"] = tk.BooleanVar(value=bool(flags.get("overlay", True)))
        self.vars["battle"] = tk.BooleanVar(value=bool(state.get("battle_enabled", False)))
        self.vars["dialogue"] = tk.BooleanVar(value=bool(state.get("dialogue_enabled", False)))
        self.vars["mercy"] = tk.BooleanVar(value=bool(state.get("mercy_enabled", False)))
        self.vars["kill"] = tk.BooleanVar(value=bool(state.get("kill_enabled", False)))
        self.vars["neutral"] = tk.BooleanVar(value=bool(state.get("neutral_enabled", False)))
        self.vars["heal"] = tk.BooleanVar(value=bool(state.get("heal_enabled", False)))
        self.vars["adventure"] = tk.BooleanVar(value=bool(state.get("adventure_enabled", False)))

        self._make_toggle(toggles, "Esquive automatique", "F8", "dodge")
        self._make_toggle(toggles, "Aide visuelle (overlay)", "F9", "overlay")
        self._make_toggle(toggles, "Assist combat (auto-frappe)", "F10", "battle")
        self._make_toggle(toggles, "Dialogue auto (avance tout seul)", "F11", "dialogue")
        self._make_toggle(toggles, "Mercy auto (\u00e9pargne l'ennemi)", "F7", "mercy")
        self._make_toggle(toggles, "Auto-kill (attaque tout seul)", "F6", "kill")
        self._make_toggle(toggles, "Auto neutre (tue puis \u00e9pargne)", "F5", "neutral")
        self._make_toggle(toggles, "Auto-soin (objet 1 si HP bas)", "F4", "heal")

        tk.Label(self.body, text="\u2014  EXPLORATION  \u2014", bg=COLOR_BG, fg=COLOR_DIM, font=("Segoe UI", 8, "bold")).pack(pady=(8, 0))
        adv_frame = tk.Frame(self.body, bg=COLOR_BG)
        adv_frame.pack(fill="x", padx=10)
        self._make_toggle(adv_frame, "Auto-aventure (marche + parle)", "F3", "adventure")

        boss_row = tk.Frame(self.body, bg=COLOR_BG)
        boss_row.pack(fill="x", padx=10, pady=(6, 0))
        tk.Label(boss_row, text="Boss / zone :", bg=COLOR_BG, fg=COLOR_FG, font=("Segoe UI", 9)).pack(side="left")
        self.profiles = load_boss_profiles()
        self.profile_names = [p["name"] for p in self.profiles] or ["Aucun (auto)"]
        current_boss = self.state.get("boss_profile") or self.profile_names[0]
        if current_boss not in self.profile_names:
            current_boss = self.profile_names[0]
        self.boss_var = tk.StringVar(value=current_boss)
        combo = ttk.Combobox(
            boss_row, textvariable=self.boss_var, values=self.profile_names,
            state="readonly", width=24, font=("Segoe UI", 9),
        )
        combo.pack(side="left", padx=8)
        self.boss_desc = tk.Label(
            self.body, text="", bg=COLOR_BG, fg=COLOR_DIM, font=("Segoe UI", 8),
            wraplength=340, justify="left",
        )
        self.boss_desc.pack(anchor="w", padx=12)

        def on_boss_selected(event=None):
            name = self.boss_var.get()
            self.state["boss_profile"] = name
            for p in self.profiles:
                if p["name"] == name:
                    self.boss_desc.config(text=p.get("description", ""))
                    break
            self._persist()

        combo.bind("<<ComboboxSelected>>", on_boss_selected)
        on_boss_selected()

        buttons = tk.Frame(self.body, bg=COLOR_BG)
        buttons.pack(fill="x", padx=10, pady=(10, 4))
        tk.Button(
            buttons, text="\U0001f50d Debug", command=self._open_debug, bg=COLOR_CARD, fg=COLOR_FG,
            activebackground="#262b38", activeforeground=COLOR_FG, relief="flat", width=10,
            font=("Segoe UI", 9, "bold"), cursor="hand2",
        ).pack(side="left", expand=True, fill="x", padx=(0, 5))
        tk.Button(
            buttons, text="\U0001faf5 Calibrer", command=self._open_calibrate, bg=COLOR_CARD, fg=COLOR_FG,
            activebackground="#262b38", activeforeground=COLOR_FG, relief="flat", width=10,
            font=("Segoe UI", 9, "bold"), cursor="hand2",
        ).pack(side="left", expand=True, fill="x", padx=(0, 5))
        tk.Button(
            buttons, text="\u2753 Aide", command=self._open_help, bg=COLOR_CARD, fg=COLOR_ACCENT,
            activebackground="#262b38", activeforeground=COLOR_ACCENT, relief="flat", width=10,
            font=("Segoe UI", 9, "bold"), cursor="hand2",
        ).pack(side="left", expand=True, fill="x", padx=(0, 5))
        tk.Button(
            buttons, text="\U0001f6d1 Panique", command=self._panic, bg="#3a1418", fg=COLOR_BAD,
            activebackground="#571a20", activeforeground=COLOR_BAD, relief="flat", width=10,
            font=("Segoe UI", 9, "bold"), cursor="hand2",
        ).pack(side="left", expand=True, fill="x")

        hint = tk.Label(
            self.body,
            text="F12 = arr\u00eat d'urgence \u00b7 Clique sur le jeu avant de jouer.\nTes r\u00e9glages sont m\u00e9moris\u00e9s pour la prochaine fois.",
            bg=COLOR_BG, fg=COLOR_DIM, font=("Segoe UI", 8), justify="center",
        )
        hint.pack(pady=(6, 10))

        self.root.protocol("WM_DELETE_WINDOW", self._panic)
        self._refresh()

    def _make_toggle(self, parent, label, hotkey, key):
        row = tk.Frame(parent, bg=COLOR_CARD)
        row.pack(fill="x", pady=2, ipadx=4, ipady=2)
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
        self._persist()

    def _apply_compact(self):
        try:
            self.overlay.compact = bool(self.compact_var.get())
        except Exception:
            pass
        self.cfg["overlay"] = dict(self.cfg.get("overlay", {}))
        self.cfg["overlay"]["compact"] = bool(self.compact_var.get())
        self._persist()

    def _apply_vignette(self):
        try:
            self.overlay.vignette = bool(self.vignette_var.get())
        except Exception:
            pass
        self.cfg["overlay"] = dict(self.cfg.get("overlay", {}))
        self.cfg["overlay"]["vignette"] = bool(self.vignette_var.get())
        self._persist()

    def _persist(self):
        try:
            self.cfg["last"] = {key: bool(self.vars[key].get()) for key in TOGGLE_KEYS}
            self.cfg["last"]["route"] = self.state.get("route", "Pacifiste")
            self.cfg["last"]["boss"] = self.state.get("boss_profile", "")
            save_config(self._config_path, self.cfg)
        except Exception:
            pass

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
        self._persist()

    def _apply_route(self):
        self.state["route"] = self.route_var.get()
        self._persist()

    def _open_debug(self):
        subprocess.Popen([sys.executable, sys.argv[0], "--debug"], cwd=".")

    def _open_calibrate(self):
        subprocess.Popen([sys.executable, sys.argv[0], "--calibrate"], cwd=".")

    def _open_help(self):
        win = tk.Toplevel(self.root)
        win.title("Aide \u2014 UTY Bot")
        win.configure(bg=COLOR_BG)
        win.geometry("460x520")
        win.attributes("-topmost", True)
        text = tk.Text(
            win, bg=COLOR_BG, fg=COLOR_FG, font=("Consolas", 10),
            wrap="word", relief="flat", padx=14, pady=12,
        )
        text.pack(fill="both", expand=True)
        text.insert("1.0", HELP_TEXT)
        text.config(state="disabled")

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
            self.status_label.config(text=f"\u274c {snapshot['error']}", fg=COLOR_BAD)
        elif snapshot.get("window_title"):
            exe = snapshot.get("window_exe")
            label = snapshot["window_title"]
            if exe:
                label = f"{label} ({exe})"
            self.status_label.config(text=f"\u2705 Jeu trouv\u00e9 : {label}", fg=COLOR_OK)
        else:
            self.status_label.config(text="Recherche du jeu...", fg=COLOR_DIM)
        if snapshot.get("in_battle"):
            mode = "\u2694\ufe0f EN COMBAT"
        elif snapshot.get("menu"):
            mode = "\U0001f4cb MENU"
        else:
            mode = "\U0001f5fa EXPLORATION"
        box = "\u2714" if snapshot.get("in_battle") and snapshot.get("box") else "\u2716"
        soul = "\u2714" if snapshot.get("soul") else "\u2716"
        bullets = len(snapshot.get("bullets", [])) if snapshot.get("in_battle") else 0
        color = COLOR_OK if snapshot.get("in_battle") else COLOR_DIM
        text = f"{mode}   Bo\u00eete {box}  \u00c2me {soul}  Proj {bullets}"
        if snapshot.get("in_battle") and snapshot.get("box") and not snapshot.get("soul"):
            color = COLOR_WARN
            text += "   \u26a0 \u00e2me invisible (essaie Debug)"
        self.detect_label.config(text=text, fg=color)
        self.danger_canvas.delete("all")
        danger = float(snapshot.get("danger", 0.0))
        if snapshot.get("in_battle"):
            w = 300
            fill_w = max(2, int(w * min(1.0, danger)))
            color = COLOR_OK if danger < 0.15 else (COLOR_WARN if danger < 0.5 else COLOR_BAD)
            self.danger_canvas.create_rectangle(0, 0, w, 12, outline="#2a2f3a", width=1)
            self.danger_canvas.create_rectangle(2, 2, fill_w, 10, fill=color, outline="")
            label = "SANS DANGER" if danger < 0.15 else ("DANGER" if danger < 0.5 else "DANGER CRITIQUE")
            self.danger_label.config(text=f"Danger : {label}", fg=color)
        else:
            self.danger_label.config(text="Danger : \u2014 (hors combat)", fg=COLOR_DIM)
        hp_ratio = snapshot.get("hp_ratio")
        if hp_ratio is not None:
            pct = int(hp_ratio * 100)
            if snapshot.get("hp_low"):
                self.hp_label.config(text=f"HP : {pct}%  \u26a0 BAS", fg=COLOR_BAD)
            else:
                self.hp_label.config(text=f"HP : {pct}%", fg=COLOR_OK if pct > 60 else COLOR_WARN)
        else:
            self.hp_label.config(text="HP : \u2014", fg=COLOR_DIM)
        self.root.after(200, self._refresh)

    def run(self):
        self.root.mainloop()
