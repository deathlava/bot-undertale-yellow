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

_KEY_TO_DIR = {
    frozenset(): "stay",
    frozenset(["right"]): "right",
    frozenset(["left"]): "left",
    frozenset(["down"]): "down",
    frozenset(["up"]): "up",
    frozenset(["down", "right"]): "down-right",
    frozenset(["down", "left"]): "down-left",
    frozenset(["up", "right"]): "up-right",
    frozenset(["up", "left"]): "up-left",
}


def _bullet_radius(b):
    return max(4.0, math.sqrt(max(1.0, b.get("area", 16))) * 0.8)


def _threats_by_color(bullets):
    always = []
    blue = []
    orange = []
    for b in bullets:
        color = b.get("color", "white")
        if color == "blue":
            blue.append(b)
        elif color == "orange":
            orange.append(b)
        else:
            always.append(b)
    return always, blue, orange


def _predicted_positions(bullets, steps, step_t):
    out = []
    for b in bullets:
        bx, by = b["pos"]
        vx, vy = b["vel"]
        radius = _bullet_radius(b)
        for s in range(1, steps + 1):
            t = s * step_t
            out.append((bx + vx * t, by + vy * t, t, radius))
    return out


def _clamp_to_box(point, box, margin):
    x, y, w, h = box
    return (
        min(max(point[0], x + margin), x + w - margin),
        min(max(point[1], y + margin), y + h - margin),
    )


def choose_target(soul, bullets, box, cfg, hp_scale=1.0):
    d = cfg["dodge"]
    sigma = d["safety_sigma"] * max(0.5, hp_scale)
    speed = d["soul_speed_px_s"]
    horizon = d["lookahead_ms"] / 1000.0
    steps = 4
    step_t = horizon / steps
    margin = d["margin"]
    x, y, w, h = box

    always, blue, orange = _threats_by_color(bullets)
    pred_always = _predicted_positions(always, steps, step_t)
    pred_blue = _predicted_positions(blue, steps, step_t)
    pred_orange = _predicted_positions(orange, steps, step_t)

    reach = speed * horizon
    samples = 5
    best_point = (soul[0], soul[1])
    best_score = None
    for i in range(samples):
        for j in range(samples):
            fx = -reach + (2.0 * reach) * i / (samples - 1) if samples > 1 else 0.0
            fy = -reach + (2.0 * reach) * j / (samples - 1) if samples > 1 else 0.0
            px, py = _clamp_to_box((soul[0] + fx, soul[1] + fy), box, margin)
            moving = abs(px - soul[0]) > 1.0 or abs(py - soul[1]) > 1.0
            threats = pred_always + (pred_blue if moving else pred_orange)
            score = 0.0
            for bx, by, bt, brad in threats:
                eff = sigma + brad
                for s in range(1, steps + 1):
                    t = s * step_t
                    sx = soul[0] + (px - soul[0]) * (t / horizon)
                    sy = soul[1] + (py - soul[1]) * (t / horizon)
                    dx = sx - bx
                    dy = sy - by
                    dist2 = dx * dx + dy * dy
                    weight = 1.0 / (0.5 + t)
                    score += weight * math.exp(-dist2 / (2 * eff * eff))
            moved = math.hypot(px - soul[0], py - soul[1])
            score += 0.004 * moved
            if best_score is None or score < best_score:
                best_score = score
                best_point = (px, py)
    return best_point


def choose_direction(soul, bullets, box, cfg, hp_scale=1.0):
    target = choose_target(soul, bullets, box, cfg, hp_scale)
    keys = target_to_keys(target, soul, cfg)
    return keys_to_direction(keys)


def target_to_keys(target, soul, cfg):
    dead = float(cfg["dodge"].get("key_deadzone_px", 6))
    dx = target[0] - soul[0]
    dy = target[1] - soul[1]
    keys = []
    if dx > dead:
        keys.append("right")
    elif dx < -dead:
        keys.append("left")
    if dy > dead:
        keys.append("down")
    elif dy < -dead:
        keys.append("up")
    return keys


def keys_to_direction(keys):
    return _KEY_TO_DIR.get(frozenset(keys), "stay")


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
