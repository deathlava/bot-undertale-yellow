import cv2
import numpy as np


def find_battle_box(frame, cfg):
    v = cfg["vision"]
    height, width = frame.shape[:2]
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    _, mask = cv2.threshold(gray, v["box_white_min"], 255, cv2.THRESH_BINARY)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best = None
    best_area = 0.0
    for contour in contours:
        area = cv2.contourArea(contour)
        if area < v["min_box_area_ratio"] * width * height:
            continue
        if area > v["max_box_area_ratio"] * width * height:
            continue
        x, y, w, h = cv2.boundingRect(contour)
        if w < h or w < width * 0.08:
            continue
        fill = area / float(w * h)
        if fill < 0.5:
            continue
        if area > best_area:
            best_area = area
            best = (int(x), int(y), int(w), int(h))
    return best


def inner_region(box, inset):
    x, y, w, h = box
    return (x + inset, y + inset, w - 2 * inset, h - 2 * inset)


def _clip_roi(roi, frame_shape):
    x, y, w, h = roi
    fh, fw = frame_shape[:2]
    x = max(0, min(x, fw - 1))
    y = max(0, min(y, fh - 1))
    w = max(1, min(w, fw - x))
    h = max(1, min(h, fh - y))
    return x, y, w, h


def find_soul(frame, box, cfg, prev_pos=None):
    v = cfg["vision"]
    if box is None:
        return None
    height, width = frame.shape[:2]
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = np.zeros((height, width), dtype=np.uint8)
    for entry in v["soul_hsv_ranges"]:
        lo = np.array(entry["lo"], dtype=np.uint8)
        hi = np.array(entry["hi"], dtype=np.uint8)
        mask |= cv2.inRange(hsv, lo, hi)
    soul = _pick_soul_blob(mask, box, cfg, prev_pos)
    if soul is None and v.get("soul_fallback", True):
        sat = hsv[:, :, 1]
        val = hsv[:, :, 2]
        for s_min, v_min in ((120, 90), (95, 70)):
            mask = ((sat > s_min) & (val > v_min)).astype(np.uint8) * 255
            soul = _pick_soul_blob(mask, box, cfg, prev_pos)
            if soul is not None:
                break
    return soul


def _pick_soul_blob(mask, box, cfg, prev_pos):
    v = cfg["vision"]
    height, width = mask.shape[:2]
    x, y, w, h = _clip_roi(inner_region(box, 2), mask.shape)
    roi_mask = np.zeros_like(mask)
    roi_mask[y : y + h, x : x + w] = mask[y : y + h, x : x + w]
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(roi_mask, 8)
    candidates = []
    for i in range(1, count):
        area = int(stats[i, cv2.CC_STAT_AREA])
        if area < v["soul_min_area"] or area > v["soul_max_area"]:
            continue
        cx, cy = centroids[i]
        candidates.append((cx, cy, area))
    if not candidates:
        return None
    if prev_pos is not None:
        px, py = prev_pos

        def score(c):
            return (c[0] - px) ** 2 + (c[1] - py) ** 2

        candidates.sort(key=score)
        cx, cy, _ = candidates[0]
        return (float(cx), float(cy))
    cx, cy, _ = max(candidates, key=lambda c: c[2])
    return (float(cx), float(cy))


def _classify_hue(hue):
    if 90 <= hue <= 135:
        return "blue"
    if 8 <= hue <= 19:
        return "orange"
    if 36 <= hue <= 89:
        return "green"
    if 136 <= hue <= 169:
        return "purple"
    return "white"


def find_bullets(frame, box, cfg, prev_bullets=None, match_radius=45.0, soul_pos=None, prev_frame=None):
    v = cfg["vision"]
    if box is None:
        return []
    x, y, w, h = _clip_roi(inner_region(box, 5), frame.shape)
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    _, white_mask = cv2.threshold(gray, v["bullet_white_min"], 255, cv2.THRESH_BINARY)
    motion = None
    if prev_frame is not None and prev_frame.shape == frame.shape:
        prev_gray = cv2.cvtColor(prev_frame, cv2.COLOR_BGR2GRAY)
        diff = cv2.absdiff(gray, prev_gray)
        _, motion = cv2.threshold(diff, int(v.get("motion_min", 22)), 255, cv2.THRESH_BINARY)
        motion = cv2.dilate(motion, np.ones((3, 3), np.uint8))
        motion[:y, :] = 0
        motion[y + h :, :] = 0
        motion[:, :x] = 0
        motion[:, x + w :] = 0
    sat_min = int(v.get("bullet_sat_min", 120))
    val_min = int(v.get("bullet_val_min", 110))
    colored = cv2.inRange(hsv, np.array([8, sat_min, val_min], dtype=np.uint8), np.array([19, 255, 255], dtype=np.uint8))
    colored |= cv2.inRange(hsv, np.array([36, sat_min, val_min], dtype=np.uint8), np.array([169, 255, 255], dtype=np.uint8))
    colored[:y, :] = 0
    colored[y + h :, :] = 0
    colored[:, :x] = 0
    colored[:, x + w :] = 0

    def blobs_from_mask(mask, default_color):
        count, labels, stats, centroids = cv2.connectedComponentsWithStats(mask, 8)
        out = []
        for i in range(1, count):
            area = int(stats[i, cv2.CC_STAT_AREA])
            if area < v["bullet_min_area"] or area > v["bullet_max_area"]:
                continue
            bw = int(stats[i, cv2.CC_STAT_WIDTH])
            bh = int(stats[i, cv2.CC_STAT_HEIGHT])
            if bw > w * 0.9 or bh > h * 0.9:
                continue
            cx, cy = centroids[i]
            if soul_pos is not None:
                dx = cx - soul_pos[0]
                dy = cy - soul_pos[1]
                if dx * dx + dy * dy < 20 * 20:
                    continue
            color = default_color
            if default_color is None:
                ys, xs = np.where(labels == i)
                hues = hsv[ys, xs, 0]
                color = _classify_hue(int(np.median(hues)))
            motion_ratio = 0.0
            if motion is not None:
                blob = labels == i
                moved = int(np.count_nonzero(blob & (motion > 0)))
                motion_ratio = moved / float(area)
            out.append(
                {"pos": (float(cx), float(cy)), "vel": (0.0, 0.0), "area": area, "color": color, "motion": motion_ratio}
            )
        return out

    bullets = blobs_from_mask(white_mask, "white")
    seen = {(round(b["pos"][0]), round(b["pos"][1])) for b in bullets}
    bullets += [b for b in blobs_from_mask(colored, None) if (round(b["pos"][0]), round(b["pos"][1])) not in seen]
    seen = {(round(b["pos"][0]), round(b["pos"][1])) for b in bullets}
    if motion is not None:
        motion_only = cv2.bitwise_and(motion, cv2.bitwise_not(cv2.bitwise_or(white_mask, colored)))
        motion_only[:y, :] = 0
        motion_only[y + h :, :] = 0
        motion_only[:, :x] = 0
        motion_only[:, x + w :] = 0
        bullets += [b for b in blobs_from_mask(motion_only, "white") if (round(b["pos"][0]), round(b["pos"][1])) not in seen]
    if prev_bullets:
        for b in bullets:
            best = None
            best_dist = match_radius
            for pb in prev_bullets:
                dx = b["pos"][0] - pb["pos"][0]
                dy = b["pos"][1] - pb["pos"][1]
                dist = (dx * dx + dy * dy) ** 0.5
                if dist < best_dist:
                    best_dist = dist
                    best = pb
            if best is not None:
                b["vel"] = (b["pos"][0] - best["pos"][0], b["pos"][1] - best["pos"][1])
                speed = (b["vel"][0] ** 2 + b["vel"][1] ** 2) ** 0.5
                if speed < 1.0:
                    b["age"] = best.get("age", 0) + (2 if b.get("motion", 0.0) < 0.05 else 1)
                else:
                    b["age"] = 0
    return bullets


def find_menu_selection(frame, cfg):
    v = cfg["vision"]
    height = frame.shape[0]
    bottom = frame[int(height * 0.6) :, :]
    hsv = cv2.cvtColor(bottom, cv2.COLOR_BGR2HSV)
    orange = cv2.inRange(
        hsv,
        np.array(
            [v.get("menu_hue_lo", 8), v.get("menu_sat_min", 120), v.get("menu_val_min", 120)],
            dtype=np.uint8,
        ),
        np.array([v.get("menu_hue_hi", 28), 255, 255], dtype=np.uint8),
    )
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(orange, 8)
    buttons = []
    min_area = int(v.get("menu_min_pixels", 300))
    for i in range(1, count):
        area = int(stats[i, cv2.CC_STAT_AREA])
        if area < min_area:
            continue
        if int(stats[i, cv2.CC_STAT_WIDTH]) < 30:
            continue
        buttons.append((float(centroids[i][0]), float(centroids[i][1]), area))
    buttons.sort(key=lambda b: b[0])
    if len(buttons) < 2:
        return None
    centers = [(b[0], b[1]) for b in buttons]
    red = cv2.inRange(hsv, np.array([0, 110, 110], dtype=np.uint8), np.array([10, 255, 255], dtype=np.uint8))
    red |= cv2.inRange(hsv, np.array([170, 110, 110], dtype=np.uint8), np.array([180, 255, 255], dtype=np.uint8))
    count2, _, stats2, cent2 = cv2.connectedComponentsWithStats(red, 8)
    soul_x = None
    best_area = 0
    for i in range(1, count2):
        area = int(stats2[i, cv2.CC_STAT_AREA])
        bw = int(stats2[i, cv2.CC_STAT_WIDTH])
        bh = int(stats2[i, cv2.CC_STAT_HEIGHT])
        if bw > 3 * max(1, bh) or bw > 60:
            continue
        if v["soul_min_area"] <= area <= v["soul_max_area"] and area > best_area:
            best_area = area
            soul_x = float(cent2[i][0])
    if soul_x is None:
        return (centers, None)
    selected = None
    best_dist = None
    for idx, (cx, cy) in enumerate(centers):
        dist = abs(soul_x - cx)
        if best_dist is None or dist < best_dist:
            best_dist = dist
            selected = idx
    if best_dist is not None and best_dist > 120:
        selected = None
    return (centers, selected)


def _text_ratio(roi, val_min, sat_max):
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(
        hsv,
        np.array([0, 0, val_min], dtype=np.uint8),
        np.array([180, sat_max, 255], dtype=np.uint8),
    )
    return cv2.countNonZero(mask) / float(roi.shape[0] * roi.shape[1])


def detect_battle_text(frame, box, cfg):
    v = cfg["vision"]
    x, y, w, h = _clip_roi(inner_region(box, 6), frame.shape)
    roi = frame[y : y + h, x : x + w]
    sat_max = int(v.get("dialogue_sat_max", 45))
    threshold = float(v.get("battle_text_min_ratio", 0.02))
    for val_min in (int(v.get("dialogue_val_min", 225)), 200, 180):
        if _text_ratio(roi, val_min, sat_max) > threshold:
            return True
    return False


def detect_overworld_dialogue(frame, cfg):
    v = cfg["vision"]
    height = frame.shape[0]
    bottom = frame[int(height * 0.55) :, :]
    sat_max = int(v.get("dialogue_sat_max", 45))
    threshold = float(v.get("dialogue_min_ratio", 0.22))
    for val_min in (int(v.get("dialogue_val_min", 225)), 200, 180):
        if _text_ratio(bottom, val_min, sat_max) > threshold:
            return True
    return False


def estimate_hp_width(frame, cfg):
    height = frame.shape[0]
    bottom = frame[int(height * 0.86) :, :]
    hsv = cv2.cvtColor(bottom, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(
        hsv,
        np.array([20, 140, 140], dtype=np.uint8),
        np.array([35, 255, 255], dtype=np.uint8),
    )
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(mask, 8)
    best = 0
    for i in range(1, count):
        area = int(stats[i, cv2.CC_STAT_AREA])
        if area < 150:
            continue
        w = int(stats[i, cv2.CC_STAT_WIDTH])
        if w > best:
            best = w
    return best if best > 0 else None


def count_yellow_in_box(frame, box, cfg):
    v = cfg["vision"]
    x, y, w, h = _clip_roi(inner_region(box, 6), frame.shape)
    roi = frame[y : y + h, x : x + w]
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(
        hsv,
        np.array([20, 140, 140], dtype=np.uint8),
        np.array([35, 255, 255], dtype=np.uint8),
    )
    return int(cv2.countNonZero(mask))


def detect_battle_menu(frame, cfg):
    v = cfg["vision"]
    height = frame.shape[0]
    bottom = frame[int(height * 0.6) :, :]
    hsv = cv2.cvtColor(bottom, cv2.COLOR_BGR2HSV)
    lo = np.array(
        [v.get("menu_hue_lo", 8), v.get("menu_sat_min", 120), v.get("menu_val_min", 120)],
        dtype=np.uint8,
    )
    hi = np.array([v.get("menu_hue_hi", 28), 255, 255], dtype=np.uint8)
    mask = cv2.inRange(hsv, lo, hi)
    return int(cv2.countNonZero(mask)) > int(v.get("menu_min_pixels", 250))


def draw_debug(frame, box, soul, bullets):
    vis = frame.copy()
    if box:
        x, y, w, h = box
        cv2.rectangle(vis, (x, y), (x + w, y + h), (106, 255, 57), 2)
    for b in bullets:
        cx, cy = int(b["pos"][0]), int(b["pos"][1])
        r = max(4, int(b.get("area", 16) ** 0.5) + 3)
        cv2.circle(vis, (cx, cy), r, (65, 65, 255), 2)
        vx, vy = b.get("vel", (0.0, 0.0))
        if abs(vx) + abs(vy) > 0.5:
            cv2.line(vis, (cx, cy), (int(cx + vx * 20), int(cy + vy * 20)), (65, 65, 255), 1)
    if soul:
        cx, cy = int(soul[0]), int(soul[1])
        cv2.circle(vis, (cx, cy), 12, (255, 216, 63), 2)
        cv2.circle(vis, (cx, cy), 3, (255, 216, 63), -1)
    return vis


def find_attack_bar(frame, roi):
    x, y, w, h = roi
    strip = frame[y : y + h, x : x + w]
    gray = cv2.cvtColor(strip, cv2.COLOR_BGR2GRAY)
    _, mask = cv2.threshold(gray, 220, 255, cv2.THRESH_BINARY)
    column_counts = mask.sum(axis=0) / 255.0
    if column_counts.max() < h * 0.4:
        return None
    return int(np.argmax(column_counts))
