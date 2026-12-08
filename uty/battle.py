import threading
import time

try:
    import keyboard
except Exception:
    keyboard = None

from . import input_ctl


def strike_predicted(bar_x, vel, target_x, tol, latency_s=0.08):
    pred = bar_x + vel * latency_s
    if abs(pred - target_x) <= tol:
        return True
    return (bar_x - target_x) * (pred - target_x) <= 0


class BattleAssist:
    def __init__(self, cfg, hwnd_rect_provider=None):
        self.cfg = cfg
        self.enabled = False
        self._last_attack = 0.0
        self._last_dialogue = 0.0
        self._lock = threading.Lock()

    def note_attack(self):
        self._last_attack = time.monotonic()

    def tick(self, attack_bar_x, target_x=None, auto_dialogue=False, menu_detected=False, text_detected=False):
        b = self.cfg["battle"]
        now = time.monotonic()
        hold_key = self.cfg["keys"]["hold_dialogue"]
        try:
            holding = keyboard.is_pressed(hold_key)
        except Exception:
            holding = False
        wants_dialogue = holding or (auto_dialogue and (text_detected or not menu_detected))
        confirm_key = b.get("dialogue_key", "enter")
        if wants_dialogue and attack_bar_x is None:
            if (now - self._last_dialogue) * 1000.0 >= b["dialogue_interval_ms"]:
                input_ctl.tap(confirm_key, 50)
                self._last_dialogue = now
        if self.enabled and attack_bar_x is not None and target_x is not None:
            tol = b["attack_tolerance_px"]
            if abs(attack_bar_x - target_x) <= tol and (now - self._last_attack) * 1000.0 >= b["attack_cooldown_ms"]:
                input_ctl.tap(confirm_key, 50)
                self._last_attack = now
