import json
import copy
import os


def load_boss_profiles(path=None):
    if path is None:
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bosses.json")
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f).get("profiles", [])
    except Exception:
        return []

DEFAULTS = {
    "window_title": "UNDERTALE YELLOW",
    "capture_fps": 60,
    "overlay": {
        "compact": True,
        "vignette": False,
    },
    "vision": {
        "box_white_min": 180,
        "min_box_area_ratio": 0.005,
        "max_box_area_ratio": 0.6,
        "bullet_white_min": 180,
        "motion_min": 22,
        "menu_hue_lo": 8,
        "menu_sat_min": 120,
        "menu_val_min": 120,
        "menu_hue_hi": 28,
        "menu_min_pixels": 250,
        "dialogue_val_min": 225,
        "dialogue_sat_max": 45,
        "dialogue_min_ratio": 0.22,
        "battle_text_min_ratio": 0.02,
        "spare_yellow_pixels": 150,
        "bullet_min_area": 2,
        "bullet_max_area": 6000,
        "soul_min_area": 12,
        "soul_max_area": 900,
        "soul_fallback": True,
        "soul_hsv_ranges": [
            {"name": "rouge", "lo": [0, 110, 110], "hi": [10, 255, 255]},
            {"name": "rouge2", "lo": [170, 110, 110], "hi": [180, 255, 255]},
            {"name": "jaune", "lo": [20, 110, 140], "hi": [35, 255, 255]},
        ],
    },
    "dodge": {
        "lookahead_ms": 280,
        "step_ms": 45,
        "cooldown_ms": 15,
        "margin": 8,
        "safety_sigma": 60,
        "soul_speed_px_s": 180,
        "key_deadzone_px": 6,
    },
    "battle": {
        "attack_roi": None,
        "attack_target_x_ratio": 0.5,
        "attack_tolerance_px": 14,
        "attack_cooldown_ms": 600,
        "dialogue_key": "enter",
        "dialogue_interval_ms": 120,
        "low_hp_ratio": 0.35,
        "strike_latency_ms": 80,
    },
    "keys": {
        "toggle_dodge": "f8",
        "toggle_overlay": "f9",
        "toggle_battle": "f10",
        "toggle_dialogue": "f11",
        "toggle_mercy": "f7",
        "toggle_kill": "f6",
        "toggle_neutral": "f5",
        "toggle_heal": "f4",
        "toggle_adventure": "f3",
        "toggle_fullauto": "f2",
        "hold_dialogue": "ctrl",
        "panic": "f12",
    },
}


def _merge(base, override):
    out = copy.deepcopy(base)
    for key, value in override.items():
        if key in out and isinstance(out[key], dict) and isinstance(value, dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


def load_config(path):
    with open(path, "r", encoding="utf-8") as f:
        user = json.load(f)
    return _merge(DEFAULTS, user)


def save_config(path, config):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
