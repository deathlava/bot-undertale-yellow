import time

import pydirectinput

pydirectinput.PAUSE = 0
pydirectinput.FAILSAFE = False

_PRESSED = set()


def tap(key, duration_ms):
    key = key.lower()
    pydirectinput.keyDown(key)
    time.sleep(duration_ms / 1000.0)
    pydirectinput.keyUp(key)


def press_keys(keys, duration_ms):
    for key in keys:
        pydirectinput.keyDown(key.lower())
    time.sleep(duration_ms / 1000.0)
    for key in keys:
        pydirectinput.keyUp(key.lower())


def release_all():
    for key in list(_PRESSED):
        try:
            pydirectinput.keyUp(key)
        except Exception:
            pass
        _PRESSED.discard(key)
