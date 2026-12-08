import argparse
import json
import math
import os
import sys
import threading
import time

import numpy as np

import keyboard

from uty import input_ctl, vision
from uty.battle import BattleAssist, strike_predicted
from uty.capture import (
    BROWSER_EXES,
    WindowCapture,
    find_game_window_auto,
    focus_window,
    get_client_rect_screen,
    get_window_exe_name,
    list_visible_windows,
    list_windows_detailed,
)
from uty.config import load_boss_profiles, load_config, save_config
from uty.dodge import choose_target, direction_to_keys, keys_to_direction, target_to_keys
from uty.input_ctl import KeyController
from uty.overlay import Overlay
from uty.panel import ControlPanel


def _is_browser(exe_name):
    exe_lower = (exe_name or "").lower()
    return any(b in exe_lower for b in BROWSER_EXES)


def resolve_window(cfg, verbose=True):
    detailed = list_windows_detailed()
    for info in detailed:
        if "undertale" in info["exe"].lower():
            if verbose:
                print(f"Jeu detecte par programme : {info['exe']} ('{info['title']}')")
            return info["hwnd"], info["title"]
    for info in detailed:
        if cfg["window_title"].lower() in info["title"].lower() and not _is_browser(info["exe"]):
            if verbose:
                print(f"Jeu detecte par titre : '{info['title']}' ({info['exe']})")
            return info["hwnd"], info["title"]
    configured_exe = (cfg.get("window_exe") or "").lower()
    if configured_exe:
        for info in detailed:
            if configured_exe in info["exe"].lower():
                if verbose:
                    print(f"Jeu detecte par window_exe : {info['exe']} ('{info['title']}')")
                return info["hwnd"], info["title"]
    auto = find_game_window_auto(cfg)
    if auto:
        if verbose:
            print(f"Jeu detecte automatiquement : '{auto[0][1]}'")
        return auto[0]
    if not verbose:
        return None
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
    prev_frame = None
    saved = 0
    while True:
        frame = cap.grab()
        box = vision.find_battle_box(frame, cfg)
        soul = vision.find_soul(frame, box, cfg, prev_soul) if box else None
        bullets = vision.find_bullets(frame, box, cfg, prev_bullets, prev_frame=prev_frame) if box else []
        prev_bullets = bullets
        prev_soul = soul
        prev_frame = frame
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
            state["window_exe"] = get_window_exe_name(hwnd)
        prev_bullets = []
        prev_soul = None
        prev_soul_time = time.monotonic()
        soul_speed = float(cfg["dodge"]["soul_speed_px_s"])
        frame_interval = 1.0 / max(1, cfg["capture_fps"])
        last_menu_action = 0.0
        kill_phase = "idle"
        kill_phase_time = 0.0
        confirm_key = cfg["battle"].get("dialogue_key", "enter")
        hp_max_width = 0
        heal_phase = "idle"
        heal_phase_time = 0.0
        boss_profiles = load_boss_profiles()
        boss_profile_name = None
        dodge_base = dict(cfg["dodge"])
        last_jump = 0.0
        bar_prev_x = None
        bar_prev_t = 0.0
        bar_vel = 0.0
        frames = 0
        fps_t0 = time.monotonic()
        loop_fps = 0.0
        adv_dir_index = 0
        adv_dir_since = time.monotonic()
        adv_stuck_since = None
        adv_prev_small = None
        adv_cycle = ["up", "right", "down", "left"]
        prev_frame = None

        while running.is_set():
            loop_start = time.monotonic()
            frame = cap.grab()
            box = vision.find_battle_box(frame, cfg)
            soul = vision.find_soul(frame, box, cfg, prev_soul) if box else None
            wanted_profile = state.get("boss_profile")
            if wanted_profile != boss_profile_name:
                boss_profile_name = wanted_profile
                profile = next((p for p in boss_profiles if p["name"] == boss_profile_name), None)
                dodge_base.update(profile.get("dodge", {}) if profile else {})
                print(f"Profil de boss applique : {boss_profile_name or 'aucun'}")
            cfg["dodge"].update(dodge_base)

            bullets = vision.find_bullets(frame, box, cfg, prev_bullets, soul_pos=soul, prev_frame=prev_frame) if box else []
            max_static_age = int(cfg["capture_fps"] * 0.6)
            active_bullets = [b for b in bullets if b.get("age", 0) <= max_static_age]

            in_battle = box is not None
            direction = "stay"
            dodge_target = None
            danger = 0.0
            now = time.monotonic()

            hp_width = vision.estimate_hp_width(frame, cfg)
            if hp_width is not None and hp_width > hp_max_width:
                hp_max_width = hp_width
            hp_ratio = (hp_width / hp_max_width) if (hp_width is not None and hp_max_width > 0) else None
            hp_low = bool(hp_ratio is not None and hp_ratio < float(cfg["battle"].get("low_hp_ratio", 0.35)))

            if in_battle and soul is not None:
                hp_scale = 1.45 if hp_low else 1.0
                sigma = cfg["dodge"]["safety_sigma"]
                for b in active_bullets:
                    px = b["pos"][0] + b["vel"][0]
                    py = b["pos"][1] + b["vel"][1]
                    dist2 = (soul[0] - px) ** 2 + (soul[1] - py) ** 2
                    danger = max(danger, math.exp(-dist2 / (2 * sigma * sigma)))
                base_lookahead = float(dodge_base.get("lookahead_ms", cfg["dodge"]["lookahead_ms"]))
                if danger > 0.7:
                    cfg["dodge"]["lookahead_ms"] = int(base_lookahead * 1.35)
                dodge_target = choose_target(soul, active_bullets, box, cfg, hp_scale=hp_scale)
                cfg["dodge"]["lookahead_ms"] = int(base_lookahead)
                direction = keys_to_direction(target_to_keys(dodge_target, soul, cfg))
                if direction != "stay" and prev_soul is not None:
                    dt = now - prev_soul_time
                    moved = math.hypot(soul[0] - prev_soul[0], soul[1] - prev_soul[1])
                    if dt > 0:
                        measured = moved / dt
                        if 10.0 < measured < 3000.0:
                            soul_speed = 0.9 * soul_speed + 0.1 * measured
                    dodge_base["soul_speed_px_s"] = soul_speed
            prev_soul = soul
            prev_soul_time = now

            battle.enabled = bool(state.get("battle_enabled", False))
            dialogue_auto = bool(state.get("dialogue_enabled", False))
            mercy_auto = bool(state.get("mercy_enabled", False))
            kill_auto = bool(state.get("kill_enabled", False))
            neutral_auto = bool(state.get("neutral_enabled", False))
            fight_auto = kill_auto or neutral_auto
            now_loop = time.monotonic()
            if fight_auto and kill_phase == "target" and now_loop - kill_phase_time > 0.45:
                if neutral_auto and box is not None:
                    yellow = vision.count_yellow_in_box(frame, box, cfg)
                    if yellow >= int(cfg["vision"].get("spare_yellow_pixels", 150)):
                        input_ctl.tap("x", 60)
                        kill_phase = "back_to_menu"
                        kill_phase_time = now_loop
                    else:
                        input_ctl.tap(confirm_key, 50)
                        kill_phase = "attack"
                        kill_phase_time = now_loop
                else:
                    input_ctl.tap(confirm_key, 50)
                    kill_phase = "attack"
                    kill_phase_time = now_loop
            if kill_phase == "attack" and (not in_battle or now_loop - kill_phase_time > 5.0):
                kill_phase = "idle"
            if kill_phase == "back_to_menu" and now_loop - kill_phase_time > 3.0:
                kill_phase = "idle"
            menu_detected = (
                vision.detect_battle_menu(frame, cfg)
                if (in_battle and (dialogue_auto or mercy_auto or fight_auto))
                else False
            )
            if fight_auto and menu_detected and kill_phase in ("idle", "attack"):
                kill_phase = "menu"
                kill_phase_time = now_loop
            if kill_phase == "menu" and now_loop - kill_phase_time > 8.0:
                kill_phase = "idle"
            attack_bar_x = None
            attack_target_x = None
            attack_roi = cfg["battle"].get("attack_roi")
            if battle.enabled and attack_roi and not in_battle:
                attack_bar_x = vision.find_attack_bar(frame, attack_roi)
                if attack_bar_x is not None:
                    attack_bar_x += attack_roi[0]
                    attack_target_x = attack_roi[0] + attack_roi[2] * cfg["battle"]["attack_target_x_ratio"]
            elif in_battle and box:
                bx, by, bw, bh = box
                box_roi = (bx + 8, by + 8, max(10, bw - 16), max(10, bh - 16))
                bar_rel = vision.find_attack_bar(frame, box_roi)
                if bar_rel is not None:
                    attack_bar_x = box_roi[0] + bar_rel
                    attack_target_x = bx + bw / 2.0
            strike_latency = float(cfg["battle"].get("strike_latency_ms", 80)) / 1000.0
            if attack_bar_x is not None:
                if bar_prev_x is not None:
                    bdt = now_loop - bar_prev_t
                    if 0.0 < bdt < 0.25:
                        measured_vel = (attack_bar_x - bar_prev_x) / bdt
                        if abs(measured_vel) < 5000.0:
                            bar_vel = 0.7 * bar_vel + 0.3 * measured_vel
                bar_prev_x = attack_bar_x
                bar_prev_t = now_loop
            else:
                bar_prev_x = None
                bar_vel = 0.0
            attack_bar_pred = (
                attack_bar_x + bar_vel * strike_latency
                if attack_bar_x is not None and attack_target_x is not None
                else None
            )
            heal_auto = bool(state.get("heal_enabled", False))
            adventure = bool(state.get("adventure_enabled", False))
            suppress_dialogue = fight_auto and kill_phase in ("target", "attack", "back_to_menu")
            suppress_dialogue = suppress_dialogue or (heal_auto and heal_phase in ("item_pick", "item_confirm"))
            battle_text = False
            if in_battle and box and (dialogue_auto or adventure) and not suppress_dialogue:
                battle_text = vision.detect_battle_text(frame, box, cfg)
                if battle_text and (soul is not None or menu_detected):
                    selection_now = vision.find_menu_selection(frame, cfg)
                    soul_choosing = selection_now is not None and selection_now[1] is not None
                    if soul_choosing or soul is not None:
                        battle_text = False
            battle.tick(
                attack_bar_pred if attack_bar_pred is not None else attack_bar_x,
                target_x=attack_target_x,
                auto_dialogue=(dialogue_auto or adventure) and not suppress_dialogue,
                menu_detected=menu_detected,
                text_detected=battle_text,
            )

            if fight_auto and menu_detected and kill_phase == "menu":
                selection = vision.find_menu_selection(frame, cfg)
                if selection:
                    centers, selected = selection
                    now_menu = time.monotonic()
                    if selected is None:
                        pass
                    elif selected > 0 and (now_menu - last_menu_action) > 0.2:
                        input_ctl.tap("left", 40)
                        last_menu_action = now_menu
                    elif selected == 0 and (now_menu - last_menu_action) > 0.5:
                        input_ctl.tap(confirm_key, 50)
                        last_menu_action = now_menu
                        kill_phase = "target"
                        kill_phase_time = now_menu
            elif neutral_auto and kill_phase == "back_to_menu" and menu_detected:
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
                    elif selected == last_index and (now_menu - last_menu_action) > 0.4:
                        input_ctl.tap(confirm_key, 50)
                        last_menu_action = now_menu
                        kill_phase = "idle"
            elif fight_auto and kill_phase == "attack" and in_battle and box and attack_bar_x is not None:
                bx, by, bw, bh = box
                target_x = bx + bw / 2.0
                tol = max(10, cfg["battle"]["attack_tolerance_px"])
                if strike_predicted(attack_bar_x, bar_vel, target_x, tol, strike_latency):
                    input_ctl.tap(confirm_key, 50)
                    kill_phase = "idle"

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
                        input_ctl.tap(confirm_key, 50)
                        last_menu_action = now_menu

            if heal_phase == "item_pick" and now_loop - heal_phase_time > 0.4:
                input_ctl.tap(confirm_key, 50)
                heal_phase = "item_confirm"
                heal_phase_time = now_loop
            if heal_phase == "item_confirm" and now_loop - heal_phase_time > 0.6:
                input_ctl.tap(confirm_key, 50)
                heal_phase = "cooldown"
                heal_phase_time = now_loop
            if heal_phase == "cooldown" and now_loop - heal_phase_time > 1.5:
                heal_phase = "idle"
            if heal_auto and hp_low and menu_detected and heal_phase == "idle":
                selection = vision.find_menu_selection(frame, cfg)
                if selection:
                    centers, selected = selection
                    now_menu = time.monotonic()
                    item_index = 2 if len(centers) > 2 else len(centers) - 1
                    if selected is None:
                        pass
                    elif selected != item_index and (now_menu - last_menu_action) > 0.2:
                        input_ctl.tap("right" if selected < item_index else "left", 40)
                        last_menu_action = now_menu
                    elif selected == item_index and (now_menu - last_menu_action) > 0.5:
                        input_ctl.tap(confirm_key, 50)
                        last_menu_action = now_menu
                        heal_phase = "item_pick"
                        heal_phase_time = now_menu

            if flags["dodge"] and in_battle and soul is not None and dodge_target is not None:
                keys = target_to_keys(dodge_target, soul, cfg)
                if cfg["dodge"].get("gravity") and "up" in keys:
                    keys = [k for k in keys if k != "up"]
                    now_jump = time.monotonic()
                    if now_jump - last_jump > 0.35:
                        input_ctl.tap("up", 60)
                        last_jump = now_jump
                controller.set_desired(keys)
            elif adventure and not in_battle:
                if vision.detect_overworld_dialogue(frame, cfg):
                    controller.set_desired([])
                    adv_stuck_since = None
                    adv_dir_since = time.monotonic()
                else:
                    import cv2

                    small = cv2.resize(frame, (32, 24))
                    small = small.astype(np.int16)
                    now_adv = time.monotonic()
                    if adv_prev_small is not None:
                        diff = float(np.abs(small - adv_prev_small).mean())
                        if diff < 1.5:
                            if adv_stuck_since is None:
                                adv_stuck_since = now_adv
                        else:
                            adv_stuck_since = None
                    adv_prev_small = small.copy()
                    held = now_adv - adv_dir_since
                    stuck = adv_stuck_since is not None and (now_adv - adv_stuck_since) > 1.2
                    if stuck or held > 4.0:
                        adv_dir_index = (adv_dir_index + 1) % len(adv_cycle)
                        adv_dir_since = now_adv
                        adv_stuck_since = None
                    controller.set_desired([adv_cycle[adv_dir_index]])
            elif adventure and in_battle and not flags["dodge"]:
                controller.set_desired([])
            else:
                controller.set_desired([])

            with state_lock:
                state["in_battle"] = in_battle
                state["box"] = box if in_battle else None
                state["soul"] = soul if in_battle else None
                state["bullets"] = active_bullets if in_battle else []
                state["direction"] = direction
                state["danger"] = danger
                state["flags"] = {
                    "dodge": flags["dodge"],
                    "battle": battle.enabled,
                    "overlay": flags["overlay"],
                    "dialogue": dialogue_auto,
                    "mercy": mercy_auto,
                    "kill": kill_auto,
                    "neutral": neutral_auto,
                    "heal": heal_auto,
                    "adventure": adventure,
                }
                state["menu"] = menu_detected
                state["hp_ratio"] = hp_ratio
                state["hp_low"] = hp_low
                state["attack_bar"] = (
                    (attack_bar_x, attack_target_x)
                    if attack_bar_x is not None and attack_target_x is not None
                    else None
                )
                state["dodge_target"] = dodge_target if in_battle else None
                state["fps"] = loop_fps

            prev_bullets = bullets
            prev_frame = frame

            frames += 1
            if now - fps_t0 >= 1.0:
                loop_fps = frames / (now - fps_t0)
                frames = 0
                fps_t0 = now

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
        "fullauto_enabled": False,
        "route": "Pacifiste",
        "error": None,
    }
    last = cfg.get("last") if isinstance(cfg.get("last"), dict) else {}
    flags["dodge"] = bool(last.get("dodge", False))
    flags["overlay"] = bool(last.get("overlay", True))
    state["battle_enabled"] = bool(last.get("battle", False))
    state["dialogue_enabled"] = bool(last.get("dialogue", False))
    state["mercy_enabled"] = bool(last.get("mercy", False))
    state["kill_enabled"] = bool(last.get("kill", False))
    state["neutral_enabled"] = bool(last.get("neutral", False))
    state["heal_enabled"] = bool(last.get("heal", False))
    state["adventure_enabled"] = bool(last.get("adventure", False))
    state["route"] = last.get("route", "Pacifiste")
    if last.get("boss"):
        state["boss_profile"] = last["boss"]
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
    overlay.compact = bool(cfg.get("overlay", {}).get("compact", True))
    overlay.vignette = bool(cfg.get("overlay", {}).get("vignette", False))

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
    keyboard.add_hotkey(
        cfg["keys"]["toggle_kill"],
        lambda: state.__setitem__("kill_enabled", not state.get("kill_enabled", False)),
    )
    keyboard.add_hotkey(
        cfg["keys"]["toggle_neutral"],
        lambda: state.__setitem__("neutral_enabled", not state.get("neutral_enabled", False)),
    )
    keyboard.add_hotkey(
        cfg["keys"]["toggle_heal"],
        lambda: state.__setitem__("heal_enabled", not state.get("heal_enabled", False)),
    )
    keyboard.add_hotkey(
        cfg["keys"]["toggle_adventure"],
        lambda: state.__setitem__("adventure_enabled", not state.get("adventure_enabled", False)),
    )

    def set_fullauto(on):
        route = state.get("route", "Pacifiste")
        state["fullauto_enabled"] = bool(on)
        flags["dodge"] = bool(on)
        state["dialogue_enabled"] = bool(on)
        state["adventure_enabled"] = bool(on)
        state["heal_enabled"] = bool(on)
        state["mercy_enabled"] = bool(on) and route == "Pacifiste"
        state["neutral_enabled"] = bool(on) and route == "Neutre"
        state["kill_enabled"] = bool(on) and route == "Génocide"
        print(f"FULL AUTO {'ON' if on else 'OFF'} (route {route})")

    keyboard.add_hotkey(
        cfg["keys"]["toggle_fullauto"],
        lambda: set_fullauto(not state.get("fullauto_enabled", False)),
    )
    keyboard.add_hotkey(cfg["keys"]["panic"], panic_hotkey)

    def overlay_rect():
        with state_lock:
            rect = state.get("window_rect")
        return rect if rect else (0, 0, 0, 0)

    overlay.get_window_rect = overlay_rect

    panel = ControlPanel(
        cfg, flags, state, state_lock, overlay, running, on_panic,
        on_fullauto=set_fullauto, config_path=args.config,
    )

    def rect_pump():
        try:
            result = resolve_window(cfg, verbose=False)
            if result:
                rect = get_client_rect_screen(result[0])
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
