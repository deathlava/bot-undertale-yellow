import argparse
import math
import sys
import threading
import time

import keyboard

from uty import input_ctl, vision
from uty.battle import BattleAssist
from uty.capture import (
    WindowCapture,
    find_game_window,
    find_game_window_auto,
    focus_window,
    get_client_rect_screen,
    list_visible_windows,
    list_windows_detailed,
)
from uty.config import load_config, save_config
from uty.dodge import choose_direction, direction_to_keys
from uty.input_ctl import KeyController
from uty.overlay import Overlay
from uty.panel import ControlPanel


def resolve_window(cfg):
    matches = find_game_window(cfg["window_title"])
    if matches:
        return matches[0]
    auto = find_game_window_auto(cfg)
    if auto:
        print(f"Jeu detecte automatiquement : '{auto[0][1]}'")
        return auto[0]
    print(f"Jeu introuvable (titre '{cfg['window_title']}' et detection auto sans resultat).")
    print("Fenetres visibles actuellement (titre | programme | taille) :")
    for info in list_windows_detailed()[:25]:
        print(f"  - {info['title'][:40]:40s} | {info['exe'][:30]:30s} | {info['size'][0]}x{info['size'][1]}")
    print("-> trouve la ligne du jeu, puis mets son titre dans 'window_title' ou son programme dans 'window_exe' (config.json).")
    sys.exit(1)


def list_windows_mode():
    print("Fenetres visibles (titre | programme | taille) :")
    for info in list_windows_detailed():
        print(f"  - {info['title'][:50]:50s} | {info['exe'][:35]:35s} | {info['size'][0]}x{info['size'][1]}")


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


def run_bot(cfg, flags, state, state_lock, running):
    controller = KeyController()
    battle = BattleAssist(cfg, None)
    cap = None
    try:
        hwnd, title = resolve_window(cfg)
        focus_window(hwnd)
        cap = WindowCapture(hwnd)
        with state_lock:
            state["window_title"] = title
        prev_bullets = []
        prev_soul = None
        prev_soul_time = time.monotonic()
        soul_speed = float(cfg["dodge"]["soul_speed_px_s"])
        frame_interval = 1.0 / max(1, cfg["capture_fps"])
        last_menu_action = 0.0

        while running.is_set():
            loop_start = time.monotonic()
            frame = cap.grab()
            box = vision.find_battle_box(frame, cfg)
            soul = vision.find_soul(frame, box, cfg, prev_soul) if box else None
            bullets = vision.find_bullets(frame, box, cfg, prev_bullets) if box else []

            in_battle = box is not None
            direction = "stay"
            danger = 0.0
            now = time.monotonic()
            if in_battle and soul is not None:
                direction = choose_direction(soul, bullets, box, cfg)
                sigma = cfg["dodge"]["safety_sigma"]
                for b in bullets:
                    px = b["pos"][0] + b["vel"][0]
                    py = b["pos"][1] + b["vel"][1]
                    dist2 = (soul[0] - px) ** 2 + (soul[1] - py) ** 2
                    danger = max(danger, math.exp(-dist2 / (2 * sigma * sigma)))
                if direction != "stay" and prev_soul is not None:
                    dt = now - prev_soul_time
                    moved = math.hypot(soul[0] - prev_soul[0], soul[1] - prev_soul[1])
                    if dt > 0:
                        measured = moved / dt
                        if 10.0 < measured < 3000.0:
                            soul_speed = 0.9 * soul_speed + 0.1 * measured
                    cfg["dodge"]["soul_speed_px_s"] = soul_speed
            prev_soul = soul
            prev_soul_time = now

            battle.enabled = bool(state.get("battle_enabled", False))
            dialogue_auto = bool(state.get("dialogue_enabled", False))
            mercy_auto = bool(state.get("mercy_enabled", False))
            menu_detected = vision.detect_battle_menu(frame, cfg) if (dialogue_auto or mercy_auto) else False
            attack_bar_x = None
            attack_roi = cfg["battle"].get("attack_roi")
            if battle.enabled and attack_roi and not in_battle:
                attack_bar_x = vision.find_attack_bar(frame, attack_roi)
            battle.tick(attack_bar_x, auto_dialogue=dialogue_auto, menu_detected=menu_detected)

            if mercy_auto and menu_detected:
                selection = vision.find_menu_selection(frame, cfg)
                if selection:
                    centers, selected = selection
                    last_index = len(centers) - 1
                    now_menu = time.monotonic()
                    if selected is None:
                        pass
                    elif selected < last_index and (now_menu - last_menu_action) > 0.2:
                        input_ctl.tap("right", 40)
                        last_menu_action = now_menu
                    elif selected == last_index and (now_menu - last_menu_action) > 0.5:
                        input_ctl.tap("z", 40)
                        last_menu_action = now_menu

            if flags["dodge"] and in_battle and soul is not None and direction != "stay":
                controller.set_desired(direction_to_keys(direction))
            else:
                controller.set_desired([])

            with state_lock:
                state["in_battle"] = in_battle
                state["box"] = box if in_battle else None
                state["soul"] = soul if in_battle else None
                state["bullets"] = bullets if in_battle else []
                state["direction"] = direction
                state["danger"] = danger
                state["flags"] = {
                    "dodge": flags["dodge"],
                    "battle": battle.enabled,
                    "overlay": flags["overlay"],
                    "dialogue": dialogue_auto,
                }
                state["menu"] = menu_detected

            prev_bullets = bullets
            elapsed = time.monotonic() - loop_start
            remaining = frame_interval - elapsed
            if remaining > 0:
                time.sleep(remaining)
    except SystemExit:
        with state_lock:
            state["error"] = "Fenetre du jeu introuvable"
    except Exception as exc:
        with state_lock:
            state["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        controller.release_all()
        if cap:
            cap.close()


def main():
    parser = argparse.ArgumentParser(description="Bot d'assistance Undertale Yellow")
    parser.add_argument("--config", default="config.json")
    parser.add_argument("--calibrate", action="store_true", help="Selectionner la zone de la barre d'attaque")
    parser.add_argument("--debug", action="store_true", help="Voir ce que le bot detecte en temps reel")
    parser.add_argument("--list-windows", action="store_true", help="Lister les fenetres ouvertes et leur programme")
    args = parser.parse_args()

    cfg = load_config(args.config)

    if args.list_windows:
        list_windows_mode()
        return

    if args.debug:
        debug_mode(cfg)
        return
    if args.calibrate:
        calibrate(cfg, args.config)
        return

    flags = {"dodge": False, "overlay": True}
    state = {
        "in_battle": False,
        "box": None,
        "soul": None,
        "bullets": [],
        "direction": "stay",
        "danger": 0.0,
        "flags": dict(flags),
        "battle_enabled": False,
        "error": None,
    }
    state_lock = threading.Lock()
    running = threading.Event()
    running.set()

    kctrl = KeyController()

    def on_panic():
        print("Arret du bot.")
        kctrl.release_all()
        running.clear()

    panic_hotkey = on_panic

    bot_thread = threading.Thread(target=run_bot, args=(cfg, flags, state, state_lock, running), daemon=True)
    bot_thread.start()

    overlay = Overlay(lambda: dict(state), lambda: (0, 0, 0, 0))

    keyboard.add_hotkey(cfg["keys"]["toggle_dodge"], lambda: flags.__setitem__("dodge", not flags["dodge"]))
    keyboard.add_hotkey(cfg["keys"]["toggle_overlay"], lambda: overlay.__setattr__("enabled", not overlay.enabled))
    keyboard.add_hotkey(
        cfg["keys"]["toggle_battle"],
        lambda: state.__setitem__("battle_enabled", not state.get("battle_enabled", False)),
    )
    keyboard.add_hotkey(
        cfg["keys"]["toggle_dialogue"],
        lambda: state.__setitem__("dialogue_enabled", not state.get("dialogue_enabled", False)),
    )
    keyboard.add_hotkey(
        cfg["keys"]["toggle_mercy"],
        lambda: state.__setitem__("mercy_enabled", not state.get("mercy_enabled", False)),
    )
    keyboard.add_hotkey(cfg["keys"]["panic"], panic_hotkey)

    def overlay_rect():
        with state_lock:
            rect = state.get("window_rect")
        return rect if rect else (0, 0, 0, 0)

    overlay.get_window_rect = overlay_rect

    panel = ControlPanel(cfg, flags, state, state_lock, overlay, running, on_panic)

    def rect_pump():
        try:
            matches = find_game_window(cfg["window_title"])
            if not matches:
                matches = find_game_window_auto(cfg)
            if matches:
                rect = get_client_rect_screen(matches[0][0])
                with state_lock:
                    state["window_rect"] = rect
        except Exception:
            pass
        if running.is_set() and panel.root.winfo_exists():
            panel.root.after(500, rect_pump)

    rect_pump()
    panel.run()

    running.clear()
    bot_thread.join(timeout=3)
    print("Bot arrete.")


if __name__ == "__main__":
    main()
