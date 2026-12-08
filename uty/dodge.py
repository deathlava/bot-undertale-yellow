import math

DIRECTIONS = [
    ("stay", (0, 0)),
    ("right", (1, 0)),
    ("left", (-1, 0)),
    ("down", (0, 1)),
    ("up", (0, -1)),
    ("down-right", (1, 1)),
    ("down-left", (-1, 1)),
    ("up-right", (1, -1)),
    ("up-left", (-1, -1)),
]


def _danger_at(point, bullets, sigma):
    danger = 0.0
    for b in bullets:
        bx, by = b["pos"]
        vx, vy = b["vel"]
        dx = point[0] - bx
        dy = point[1] - by
        dist = math.sqrt(dx * dx + dy * dy)
        danger += math.exp(-(dist * dist) / (2 * sigma * sigma))
    return danger


def _clamp_to_box(point, box, margin):
    x, y, w, h = box
    return (
        min(max(point[0], x + margin), x + w - margin),
        min(max(point[1], y + margin), y + h - margin),
    )


def choose_direction(soul, bullets, box, cfg):
    d = cfg["dodge"]
    sigma = d["safety_sigma"]
    speed = d["soul_speed_px_s"]
    horizon = d["lookahead_ms"] / 1000.0
    steps = 3
    step_t = horizon / steps
    margin = d["margin"]
    x, y, w, h = box

    white = [b for b in bullets if b.get("color", "white") in ("white", "green", "purple")]
    blue = [b for b in bullets if b.get("color") == "blue"]
    orange = [b for b in bullets if b.get("color") == "orange"]

    def predicted(threats):
        out = []
        for b in threats:
            bx, by = b["pos"]
            vx, vy = b["vel"]
            for s in range(1, steps + 1):
                t = s * step_t
                out.append(((bx + vx * t), (by + vy * t), t))
        return out

    pred_white = predicted(white)
    pred_blue = predicted(blue)
    pred_orange = predicted(orange)

    best_name = "stay"
    best_score = None
    for name, (dx, dy) in DIRECTIONS:
        moving = (dx, dy) != (0, 0)
        threats = pred_white + (pred_blue if moving else pred_orange)
        score = 0.0
        ok = True
        for s in range(1, steps + 1):
            t = s * step_t
            px = soul[0] + dx * speed * t
            py = soul[1] + dy * speed * t
            if px < x + margin or px > x + w - margin or py < y + margin or py > y + h - margin:
                ok = False
                break
            for bx, by, bt in threats:
                if bt < t - 0.05:
                    continue
                dist = math.sqrt((px - bx) ** 2 + (py - by) ** 2)
                score += math.exp(-(dist * dist) / (2 * sigma * sigma))
        if not ok:
            score += 1000.0
        if name != "stay":
            score += 0.05
        if best_score is None or score < best_score:
            best_score = score
            best_name = name
    return best_name


def direction_to_keys(name):
    mapping = {
        "stay": [],
        "right": ["right"],
        "left": ["left"],
        "down": ["down"],
        "up": ["up"],
        "down-right": ["down", "right"],
        "down-left": ["down", "left"],
        "up-right": ["up", "right"],
        "up-left": ["up", "left"],
    }
    return mapping[name]
