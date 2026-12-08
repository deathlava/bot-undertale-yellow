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


def find_game_window(title_substring):
    matches = []

    def callback(hwnd, _):
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if title and title_substring.lower() in title.lower():
                matches.append((hwnd, title))

    win32gui.EnumWindows(callback, None)
    return matches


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
