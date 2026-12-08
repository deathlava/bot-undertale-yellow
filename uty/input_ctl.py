import time

try:
    import pydirectinput

    pydirectinput.PAUSE = 0
    pydirectinput.FAILSAFE = False
except Exception:
    pydirectinput = None


def tap(key, duration_ms):
    if pydirectinput is None:
        return
    key = key.lower()
    pydirectinput.keyDown(key)
    time.sleep(duration_ms / 1000.0)
    pydirectinput.keyUp(key)


class KeyController:
    def __init__(self):
        self._held = set()

    def set_desired(self, keys):
        if pydirectinput is None:
            self._held = set()
            return
        keys = {k.lower() for k in keys}
        for key in self._held - keys:
            try:
                pydirectinput.keyUp(key)
            except Exception:
                pass
        for key in keys - self._held:
            try:
                pydirectinput.keyDown(key)
            except Exception:
                pass
        self._held = keys

    def release_all(self):
        self.set_desired(set())

    @property
    def held(self):
        return set(self._held)


def press_keys(keys, duration_ms):
    for key in keys:
        pydirectinput.keyDown(key.lower())
    time.sleep(duration_ms / 1000.0)
    for key in keys:
        pydirectinput.keyUp(key.lower())


def release_all():
    pass
