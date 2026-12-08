import ctypes
import time

import win32con
import win32gui
import mss
import numpy as np

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def get_window_exe_name(hwnd):
    import win32process

    try:
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
    except Exception:
        return ""
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    k32 = ctypes.windll.kernel32
    handle = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = ctypes.c_ulong(1024)
        if k32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return buf.value.rsplit("\\", 1)[-1]
    except Exception:
        pass
    finally:
        try:
            k32.CloseHandle(handle)
        except Exception:
            pass
    return ""


def find_game_window(title_substring):
    matches = []

    def callback(hwnd, _):
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if title and title_substring.lower() in title.lower():
                matches.append((hwnd, title))

    win32gui.EnumWindows(callback, None)
    return matches


def list_windows_detailed():
    windows = []

    def callback(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd):
            return
        title = win32gui.GetWindowText(hwnd)
        if not title.strip():
            return
        left, top, right, bottom = win32gui.GetClientRect(hwnd)
        width, height = right - left, bottom - top
        if width < 100 or height < 80:
            return
        exe = get_window_exe_name(hwnd)
        windows.append({"hwnd": hwnd, "title": title, "exe": exe, "size": (width, height)})

    win32gui.EnumWindows(callback, None)
    return windows


BROWSER_EXES = (
    "opera", "chrome", "msedge", "edge", "firefox", "brave", "vivaldi",
    "discord", "steam", "spotify", "explorer", "notepad", "code",
)


def find_game_window_auto(cfg):
    configured_exe = (cfg.get("window_exe") or "").lower()
    candidates = []
    for info in list_windows_detailed():
        exe_lower = info["exe"].lower()
        title_lower = info["title"].lower()
        is_browser = any(b in exe_lower for b in BROWSER_EXES)
        exe_match = configured_exe and configured_exe in exe_lower
        if is_browser and not exe_match:
            continue
        score = 0
        if "undertale" in exe_lower:
            score += 100
        if exe_match:
            score += 200
        if "undertale" in title_lower:
            score += 30
        elif "yellow" in title_lower:
            score += 20
        if score > 0:
            candidates.append((score, info))
    if not candidates:
        return []
    candidates.sort(key=lambda item: -item[0])
    return [(item[1]["hwnd"], item[1]["title"]) for item in candidates]


def list_visible_windows():
    windows = []

    def callback(hwnd, _):
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if title.strip():
                windows.append(title)

    win32gui.EnumWindows(callback, None)
    return windows


def get_client_rect_screen(hwnd):
    left, top, right, bottom = win32gui.GetClientRect(hwnd)
    x, y = win32gui.ClientToScreen(hwnd, (left, top))
    return (x, y, x + (right - left), y + (bottom - top))


def focus_window(hwnd):
    try:
        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        win32gui.SetForegroundWindow(hwnd)
    except Exception:
        pass


class WindowCapture:
    def __init__(self, hwnd):
        self.hwnd = hwnd
        self.rect = get_client_rect_screen(hwnd)
        self.sct = mss.mss()

    def refresh_rect(self):
        self.rect = get_client_rect_screen(self.hwnd)

    def grab(self):
        self.refresh_rect()
        left, top, right, bottom = self.rect
        region = {"left": left, "top": top, "width": max(1, right - left), "height": max(1, bottom - top)}
        img = np.asarray(self.sct.grab(region))
        return img[:, :, :3]

    def window_rect(self):
        return self.rect

    def close(self):
        try:
            self.sct.close()
        except Exception:
            pass


def sleep_ms(ms):
    time.sleep(ms / 1000.0)
