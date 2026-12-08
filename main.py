import argparse
import math
import sys
import threading
import time

import keyboard

from uty import input_ctl, vision
from uty.battle import BattleAssist
from uty.capture import WindowCapture, find_game_window, focus_window, list_visible_windows
from uty.config import load_config, save_config
from uty.dodge import choose_direction, direction_to_keys
from uty.overlay import Overlay


def resolve_window(cfg):
    matches = find_game_window(cfg["window_title"])
    if matches:
        return matches[0]
    print(f"Fenetre '{cfg['window_title']}' introuvable.")
    titles = list_visible_windows()
    fuzzy = [t for t in titles if any(k in t.lower() for k in ("undertale", "yellow", "game maker"))]
    if fuzzy:
        print("Fenetres probables :")
        for t in fuzzy:
            print(f"  - {t}")
        print("-> mets a jour 'window_title' dans config.json avec un de ces titres.")
    else:
        print("Fenetres visibles actuellement (20 max) :")
        for t in titles[:20]:
            print(f"  - {t}")
    sys.exit(1)


def debug_mode(cfg):
    import cv2
    import os

    hwnd, title = resolve_window(cfg)
    print(f"DEBUG - fenetre : {title}")
    focus_window(hwnd)
    time.sleep(0.5)
    cap = WindowCapture(hwnd)
    os.makedirs("debug_frames", exist_ok=True)
    print(
        "Fenetre DEBUG ouverte. Vert = boite de combat, rouge = projectiles, "
        "jaune/cyan = ame. Appuie sur 's' dans la fenetre debug pour sauver une image "
        "dans debug_frames/, Echap pour quitter."
    )
    prev_bullets = []
    prev_soul = None
    saved = 0
    while True:
        frame = cap.grab()
        box = vision.find_battle_box(frame, cfg)
        soul = vision.find_soul(frame, box, cfg, prev_soul) if box else None
        bullets = vision.find_bullets(frame, box, cfg, prev_bullets) if box else []
        prev_bullets = bullets
        prev_soul = soul
        vis = vision.draw_debug(frame, box, soul, bullets)
        status = f"frame={frame.shape[1]}x{frame.shape[0]} boite={'OUI' if box else 'NON'} ame={'OUI' if soul else 'NON'} projectiles={len(bullets)}"
        cv2.rectangle(vis, (0, 0), (vis.shape[1], 26), (30, 30, 30), -1)
        cv2.putText(vis, status, (8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        cv2.imshow("Bot debug", vis)
        key = cv2.waitKey(1) & 0xFF
        if key == ord("s"):
            saved += 1
            path = os.path.join("debug_frames", f"capture_{saved:03d}.png")
            cv2.imwrite(path, frame)
            print(f"Image sauvegardee : {path}")
        if key == 27:
            break
    cap.close()
    cv2.destroyAllWindows()


def calibrate(cfg, config_path):
    import cv2

    hwnd, _ = resolve_window(cfg)
    hwnd = matches[0][0]
    focus_window(hwnd)
    time.sleep(0.5)
    cap = WindowCapture(hwnd)
    frame = cap.grab()
    cap.close()
    print("Selectionne la zone de la barre d'attaque (l'endroit ou la ligne blanche doit etre frappee), puis ENTREE.")
    x, y, w, h = cv2.selectROI("Calibration", frame, False, False)
    cv2.destroyAllWindows()
    if w > 0 and h > 0:
        cfg["battle"]["attack_roi"] = [int(x), int(y), int(w), int(h)]
        save_config(config_path, cfg)
        print(f"attack_roi enregistre : {cfg['battle']['attack_roi']}")


def main():
    parser = argparse.ArgumentParser(description="Bot d'assistance Undertale Yellow")
    parser.add_argument("--config", default="config.json")
    parser.add_argument("--calibrate", action="store_true", help="Selectionner la zone de la barre d'attaque")
    parser.add_argument("--debug", action="store_true", help="Voir ce que le bot detecte en temps reel")
    args = parser.parse_args()

    cfg = load_config(args.config)

    if args.debug:
        debug_mode(cfg)
        return

    if args.calibrate:
        calibrate(cfg, args.config)
        return

    hwnd, title = resolve_window(cfg)
    print(f"Fenetre trouvee : {title}")
    focus_window(hwnd)

    cap = WindowCapture(hwnd)
    running = threading.Event()
    running.set()

    state = {
        "in_battle": False,
        "box": None,
        "soul": None,
        "bullets": [],
    }
    state_lock = threading.Lock()
    flags = {"dodge": False, "overlay": True}

    battle = BattleAssist(cfg, lambda: cap.window_rect())

    def print_status():
        print(
            f"[esquive={'ON' if flags['dodge'] else 'OFF'}] "
            f"[overlay={'ON' if overlay.enabled else 'OFF'}] "
            f"[assist combat={'ON' if battle.enabled else 'OFF'}]"
        )

    def toggle_dodge():
        flags["dodge"] = not flags["dodge"]
        print_status()

    def toggle_overlay():
        overlay.enabled = not overlay.enabled
        print_status()

    def toggle_battle():
        battle.enabled = not battle.enabled
        print_status()

    def panic():
        print("Arret d'urgence.")
        input_ctl.release_all()
        running.clear()

    overlay = Overlay(lambda: dict(state), lambda: cap.window_rect())
    overlay.enabled = flags["overlay"]

    keyboard.add_hotkey(cfg["keys"]["toggle_dodge"], toggle_dodge)
    keyboard.add_hotkey(cfg["keys"]["toggle_overlay"], toggle_overlay)
    keyboard.add_hotkey(cfg["keys"]["toggle_battle"], toggle_battle)
    keyboard.add_hotkey(cfg["keys"]["panic"], panic)

    print_status()
    print(
        "Raccourcis : "
        f"{cfg['keys']['toggle_dodge'].upper()} esquive, "
        f"{cfg['keys']['toggle_overlay'].upper()} overlay, "
        f"{cfg['keys']['toggle_battle'].upper()} assist combat, "
        f"{cfg['keys']['hold_dialogue']} (maintenu) avance le texte, "
        f"{cfg['keys']['panic'].upper()} quitter."
    )

    prev_bullets = []
    prev_soul = None
    frame_interval = 1.0 / max(1, cfg["capture_fps"])
    last_dodge = 0.0

    try:
        while running.is_set():
            loop_start = time.monotonic()
            frame = cap.grab()
            box = vision.find_battle_box(frame, cfg)
            soul = vision.find_soul(frame, box, cfg, prev_soul) if box else None
            bullets = vision.find_bullets(frame, box, cfg, prev_bullets) if box else []

            in_battle = box is not None
            with state_lock:
                state["in_battle"] = in_battle
                if in_battle:
                    state["box"] = box
                    state["soul"] = soul
                    state["bullets"] = bullets
                else:
                    state["box"] = None
                    state["soul"] = None
                    state["bullets"] = []

            direction = "stay"
            danger = 0.0
            if in_battle and soul is not None:
                direction = choose_direction(soul, bullets, box, cfg)
                sigma = cfg["dodge"]["safety_sigma"]
                for b in bullets:
                    bx_pred = b["pos"][0] + b["vel"][0]
                    by_pred = b["pos"][1] + b["vel"][1]
                    dist2 = (soul[0] - bx_pred) ** 2 + (soul[1] - by_pred) ** 2
                    danger = max(danger, math.exp(-dist2 / (2 * sigma * sigma)))

            with state_lock:
                state["direction"] = direction
                state["danger"] = danger
                state["flags"] = {
                    "dodge": flags["dodge"],
                    "battle": battle.enabled,
                    "overlay": overlay.enabled,
                }

            attack_bar_x = None
            attack_roi = cfg["battle"].get("attack_roi")
            if battle.enabled and attack_roi and not in_battle:
                attack_bar_x = vision.find_attack_bar(frame, attack_roi)
            battle.tick(attack_bar_x)

            if flags["dodge"] and in_battle and soul is not None:
                now = time.monotonic()
                if (now - last_dodge) * 1000.0 >= cfg["dodge"]["cooldown_ms"]:
                    if direction != "stay":
                        keys = direction_to_keys(direction)
                        input_ctl.press_keys(keys, cfg["dodge"]["step_ms"])
                    last_dodge = now

            prev_bullets = bullets
            prev_soul = soul

            elapsed = time.monotonic() - loop_start
            remaining = frame_interval - elapsed
            if remaining > 0:
                time.sleep(remaining)
    except KeyboardInterrupt:
        pass
    finally:
        input_ctl.release_all()
        overlay.close()
        cap.close()
        print("Bot arrete.")


if __name__ == "__main__":
    main()
