"""Windows keyboard injection and cooperative automation controls."""
import ctypes as C
from ctypes import wintypes as W
import threading
import time
import os

if os.name == 'nt':
    user = C.WinDLL('user32', use_last_error=True)
else:
    user = None

ULONG_PTR = C.c_size_t
class KeyboardInput(C.Structure):
    _fields_ = [('vk', W.WORD), ('scan', W.WORD), ('flags', W.DWORD), ('time', W.DWORD), ('extra', ULONG_PTR)]
class MouseInput(C.Structure):
    _fields_ = [('dx', W.LONG), ('dy', W.LONG), ('data', W.DWORD), ('flags', W.DWORD), ('time', W.DWORD), ('extra', ULONG_PTR)]
class HardwareInput(C.Structure):
    _fields_ = [('msg', W.DWORD), ('lo', W.WORD), ('hi', W.WORD)]
class InputUnion(C.Union):
    _fields_ = [('ki', KeyboardInput), ('mi', MouseInput), ('hi', HardwareInput)]
class Input(C.Structure):
    _fields_ = [('type', W.DWORD), ('u', InputUnion)]

KEYS = {'Tab': 0x09, 'Enter': 0x0D, 'Down': 0x28, 'Up': 0x26, 'Right': 0x27, 'Left': 0x25, 'None': 0}
MODS = {'Ctrl': 0x11, 'Alt': 0x12, 'Shift': 0x10, 'Win': 0x5B}

if user:
    user.GetForegroundWindow.restype = W.HWND
    user.GetWindowTextLengthW.argtypes = [W.HWND]
    user.GetWindowTextW.argtypes = [W.HWND, W.LPWSTR, C.c_int]
    user.GetWindowThreadProcessId.argtypes = [W.HWND, C.POINTER(W.DWORD)]
    user.IsWindowVisible.argtypes = [W.HWND]
    user.SendInput.argtypes = [W.UINT, C.POINTER(Input), C.c_int]
    user.SendInput.restype = W.UINT
    user.GetAsyncKeyState.argtypes = [C.c_int]
    user.WindowFromPoint.argtypes = [W.POINT]
    user.WindowFromPoint.restype = W.HWND
    user.GetAncestor.argtypes = [W.HWND, W.UINT]
    user.GetAncestor.restype = W.HWND

def window_at_pointer():
    if not user:
        raise RuntimeError('Window selection requires Windows.')
    point = W.POINT()
    if not user.GetCursorPos(C.byref(point)):
        raise RuntimeError('Could not read the pointer position.')
    hwnd = user.WindowFromPoint(point)
    hwnd = user.GetAncestor(hwnd, 2) if hwnd else None  # GA_ROOT
    if not hwnd:
        raise RuntimeError('No window was found under the pointer.')
    pid = W.DWORD()
    user.GetWindowThreadProcessId(hwnd, C.byref(pid))
    if not pid.value or pid.value == os.getpid():
        raise RuntimeError('Point at the target software, outside AutoTyper.')
    n = user.GetWindowTextLengthW(hwnd)
    buf = C.create_unicode_buffer(max(n + 1, 2))
    user.GetWindowTextW(hwnd, buf, len(buf))
    return int(hwnd), buf.value or 'Selected window', pid.value

def windows():
    if not user:
        return []
    result = []
    callback_type = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def visit(hwnd, _):
        if user.IsWindowVisible(hwnd):
            n = user.GetWindowTextLengthW(hwnd)
            if n:
                buf = C.create_unicode_buffer(n + 1)
                user.GetWindowTextW(hwnd, buf, n + 1)
                pid = W.DWORD()
                user.GetWindowThreadProcessId(hwnd, C.byref(pid))
                if pid.value != os.getpid() and buf.value:
                    result.append((int(hwnd), buf.value, pid.value))
        return True
    cb = callback_type(visit)
    user.EnumWindows(cb, 0)
    return result

def shortcut_codes(text):
    parts = text.split('+')
    if len(parts) < 2 or any(p not in MODS for p in parts[:-1]) or len(set(parts)) != len(parts):
        raise ValueError('Use modifiers and a key, for example Ctrl+Alt+F12.')
    key = parts[-1]
    if key.startswith('F') and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
        vk = 0x6F + int(key[1:])
    elif len(key) == 1 and key in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789':
        vk = ord(key)
    else:
        raise ValueError('Shortcut key must be A–Z, 0–9 or F1–F24.')
    return [MODS[p] for p in parts[:-1]] + [vk]

def pressed(codes):
    return bool(user and all(user.GetAsyncKeyState(k) & 0x8000 for k in codes))

def send_key(vk=0, scan=0, unicode=False):
    if not user:
        raise RuntimeError('Keyboard input requires Windows.')
    flags = 4 if unicode else 0
    events = (Input * 2)()
    for i, flag in enumerate((flags, flags | 2)):
        events[i].type = 1
        events[i].u.ki = KeyboardInput(vk, scan, flag, 0, 0)
    if user.SendInput(2, events, C.sizeof(Input)) != 2:
        raise RuntimeError('Windows rejected keyboard input. The target may have higher privileges or restrict input.')

def type_character(char):
    if char == '\n':
        send_key(KEYS['Enter'])
    elif char == '\t':
        send_key(KEYS['Tab'])
    elif char == '\r':
        return
    else:
        data = char.encode('utf-16-le', errors='strict')
        for i in range(0, len(data), 2):
            send_key(scan=int.from_bytes(data[i:i+2], 'little'), unicode=True)

class TypingEngine:
    def __init__(self, notify=lambda *args: None):
        self.notify = notify
        self.stop_event = threading.Event()
        self.pause_event = threading.Event()
        self.thread = None
        self.pause_codes = []
        self.pause_held = False

    def start(self, fields, hwnd, pid, speed, delay, countdown, stop_shortcut, pause_shortcut='Ctrl+Alt+F11'):
        if self.thread and self.thread.is_alive():
            raise RuntimeError('Automation is already running.')
        codes = shortcut_codes(stop_shortcut)
        self.pause_codes = shortcut_codes(pause_shortcut)
        if set(codes) == set(self.pause_codes):
            raise ValueError('Pause and stop shortcuts must differ.')
        self.pause_held = False
        self.stop_event.clear()
        self.pause_event.clear()
        self.thread = threading.Thread(target=self._run, args=(fields, hwnd, pid, speed, delay, countdown, codes), daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_event.set()

    def pause(self):
        self.pause_event.set()

    def resume(self):
        self.pause_event.clear()

    def _check(self, codes, hwnd=None, pid=None):
        if self.stop_event.is_set() or pressed(codes):
            raise InterruptedError('Stopped by user.')
        held = pressed(self.pause_codes) if self.pause_codes else False
        if held and not self.pause_held:
            if self.pause_event.is_set():
                self.resume()
            else:
                self.pause()
        self.pause_held = held
        if hwnd is not None:
            current = user.GetForegroundWindow()
            actual = W.DWORD()
            if current:
                user.GetWindowThreadProcessId(current, C.byref(actual))
            if current != hwnd or actual.value != pid:
                raise RuntimeError('Target lost focus. Automation stopped to protect your data.')

    def _wait(self, seconds, codes, hwnd=None, pid=None):
        remaining = seconds
        while remaining > 0 or self.pause_event.is_set():
            self._check(codes, hwnd, pid)
            if self.pause_event.is_set():
                time.sleep(.03)
                continue
            step = min(.03, remaining)
            time.sleep(step)
            remaining -= step

    def _run(self, fields, hwnd, pid, speed, delay, countdown, codes):
        try:
            for n in range(countdown, 0, -1):
                self.notify('countdown', str(n))
                self._wait(1, codes)
            self._check(codes, hwnd, pid)
            self.notify('running', 'Typing')
            for index, field in enumerate(fields):
                for char in field['text']:
                    self._wait(0, codes, hwnd, pid)
                    self._check(codes, hwnd, pid)
                    type_character(char)
                    self._wait(1 / speed, codes, hwnd, pid)
                if index < len(fields) - 1:
                    self._wait(delay, codes, hwnd, pid)
                    self._check(codes, hwnd, pid)
                    vk = KEYS[field.get('next', 'Tab')]
                    if vk:
                        send_key(vk)
            self.notify('done', 'Keystrokes sent. Field contents were not verified.')
        except InterruptedError as exc:
            self.notify('stopped', str(exc))
        except Exception as exc:
            self.notify('error', str(exc))
