import threading
import time

import keyboard

from . import input_ctl
from .capture import sleep_ms


class BattleAssist:
    def __init__(self, cfg, hwnd_rect_provider):
        self.cfg = cfg
        self.enabled = False
        self.rect_provider = hwnd_rect_provider
        self._last_attack = 0.0
        self._last_dialogue = 0.0
        self._lock = threading.Lock()

    def note_attack(self):
        self._last_attack = time.monotonic()

    def tick(self, attack_bar_x):
        b = self.cfg["battle"]
        now = time.monotonic()
        hold_key = self.cfg["keys"]["hold_dialogue"]
        try:
            holding = keyboard.is_pressed(hold_key)
        except Exception:
            holding = False
        if holding and (now - self._last_dialogue) * 1000.0 >= b["dialogue_interval_ms"]:
            input_ctl.tap(b["dialogue_key"], 30)
            self._last_dialogue = now
        if self.enabled and attack_bar_x is not None:
            roi = b.get("attack_roi")
            if roi:
                target_x = roi[0] + roi[2] * b["attack_target_x_ratio"]
                tol = b["attack_tolerance_px"]
                if abs(attack_bar_x - target_x) <= tol and (now - self._last_attack) * 1000.0 >= b["attack_cooldown_ms"]:
                    input_ctl.tap("z", 30)
                    self._last_attack = now
