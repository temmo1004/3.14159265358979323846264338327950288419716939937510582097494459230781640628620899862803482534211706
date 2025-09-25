import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox
import ctypes
from ctypes import wintypes

# Known correct first 100 decimals of pi
PI_DEC_PREFIX_100 = (
    "14159265358979323846264338327950288419716939937510"
    "58209749445923078164062862089986280348253421170679"
)

# ------------- Pi generators -------------
# Spigot generator (Rabinowitz–Wagon / Crandall), yields integer digits: 3,1,4,1,5...
def _pi_digits_spigot():
    q, r, t, k, n, l = 1, 0, 1, 1, 3, 3
    while True:
        if 4*q + r - t < n*t:
            yield n
            q, r, t, k, n, l = 10*q, 10*(r - n*t), t, k, ((10*(3*q + r)) // t) - 10*n, l
        else:
            q, r, t, k, n, l = q*k, (2*q + r)*l, t*l, k + 1, (q*(7*k + 2) + r*l) // (t*l), l + 2

# Yield decimals only: '1','4','1','5',...
def pi_decimals_spigot():
    gen = _pi_digits_spigot()
    next(gen)  # skip leading 3
    for d in gen:
        yield str(d)

# Optional mpmath backend
try:
    import mpmath as _mp
    HAS_MPMATH = True
except Exception:
    HAS_MPMATH = False

def pi_decimals_mpmath(chunk=2000):
    offset = 0
    while True:
        _mp.mp.dps = offset + chunk + 25
        s = str(+_mp.pi)  # '3.1415...'
        digits = s[2 + offset: 2 + offset + chunk]
        for ch in digits:
            yield ch
        if not digits:
            time.sleep(0.01)
        offset += len(digits)

# Validate: build '3.' + first N decimals from a decimals-only generator and compare
def validate_generator(gen_func, decimals=100):
    gen = gen_func()
    out = []
    for _ in range(decimals):
        try:
            out.append(next(gen))
        except StopIteration:
            break
    got_decs = ''.join(out)
    ok = got_decs == PI_DEC_PREFIX_100[:len(got_decs)] and len(got_decs) >= 50
    return ok, got_decs

# ------------- Windows SendInput helpers -------------
user32 = ctypes.windll.user32

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

VK_OEM_PERIOD = 0xBE
VK_DECIMAL = 0x6E
VK_NUMPAD0 = 0x60

ULONG_PTR = wintypes.WPARAM

class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]

class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk",      wintypes.WORD),
        ("wScan",    wintypes.WORD),
        ("dwFlags",  wintypes.DWORD),
        ("time",     wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]

class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]

class INPUT(ctypes.Structure):
    class _I(ctypes.Union):
        _fields_ = [
            ("mi", MOUSEINPUT),
            ("ki", KEYBDINPUT),
            ("hi", HARDWAREINPUT),
        ]
    _anonymous_ = ("i",)
    _fields_ = [("type", wintypes.DWORD), ("i", _I)]

def send_unicode_char(ch: str):
    # For basic ASCII digits and period, use VK mode for reliability
    if ch == '.' or ('0' <= ch <= '9'):
        send_vk_char(ch)
        return

    code = ord(ch)
    down = INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(wVk=0, wScan=code, dwFlags=KEYEVENTF_UNICODE, time=0, dwExtraInfo=0))
    up   = INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(wVk=0, wScan=code, dwFlags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, time=0, dwExtraInfo=0))
    arr = (INPUT * 2)(down, up)
    user32.SendInput(2, ctypes.byref(arr), ctypes.sizeof(INPUT))

def send_vk_char(ch: str):
    if ch == '.':
        vk = VK_OEM_PERIOD
    elif '0' <= ch <= '9':
        vk = 0x30 + (ord(ch) - ord('0'))  # VK_0 to VK_9 are 0x30 to 0x39
    else:
        send_unicode_char(ch)
        return
    down = INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(wVk=vk, wScan=0, dwFlags=0, time=0, dwExtraInfo=0))
    up   = INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(wVk=vk, wScan=0, dwFlags=KEYEVENTF_KEYUP, time=0, dwExtraInfo=0))
    arr = (INPUT * 2)(down, up)
    user32.SendInput(2, ctypes.byref(arr), ctypes.sizeof(INPUT))

def send_numpad_char(ch: str):
    if ch == '.':
        vk = VK_DECIMAL
    elif '0' <= ch <= '9':
        vk = VK_NUMPAD0 + (ord(ch) - ord('0'))
    else:
        send_unicode_char(ch)
        return
    down = INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(wVk=vk, wScan=0, dwFlags=0, time=0, dwExtraInfo=0))
    up   = INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(wVk=vk, wScan=0, dwFlags=KEYEVENTF_KEYUP, time=0, dwExtraInfo=0))
    arr = (INPUT * 2)(down, up)
    user32.SendInput(2, ctypes.byref(arr), ctypes.sizeof(INPUT))

# ------------- Global hotkey -------------
WM_HOTKEY = 0x0312
MOD_ALT = 0x0001
MOD_SHIFT = 0x0004
VK_P = 0x50
VK_R = 0x52
VK_Q = 0x51

class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("message", wintypes.UINT),
        ("wParam", wintypes.WPARAM),
        ("lParam", wintypes.LPARAM),
        ("time", wintypes.DWORD),
        ("pt", wintypes.POINT),
    ]

# ------------- Core app -------------
class PiTyper:
    def __init__(self, on_status):
        self.on_status = on_status
        self.lock = threading.Lock()
        self.running = False
        self.delay_ms = 10
        self._worker = None
        self.use_vk_mode = False      # Unicode by default
        self.always_restart = True    # Start from '3.' every time
        self.prefix_sent = False
        self.backend = None
        self.char_gen_factory = None
        self._select_backend()
        self.reset_state()

    def _select_backend(self):
        if HAS_MPMATH:
            ok, _ = validate_generator(pi_decimals_mpmath)
            if ok:
                self.backend = 'mpmath'
                self.char_gen_factory = pi_decimals_mpmath
            else:
                ok2, _ = validate_generator(pi_decimals_spigot)
                if ok2:
                    self.backend = 'spigot'
                    self.char_gen_factory = pi_decimals_spigot
                else:
                    self.backend = 'invalid'
                    self.char_gen_factory = pi_decimals_spigot
        else:
            ok2, _ = validate_generator(pi_decimals_spigot)
            if ok2:
                self.backend = 'spigot'
                self.char_gen_factory = pi_decimals_spigot
            else:
                self.backend = 'invalid'
                self.char_gen_factory = pi_decimals_spigot

    def reset_state(self):
        with self.lock:
            self.gen = self.char_gen_factory()
            self.total_typed = 0
            self.after_decimal = 0
            self.prefix_sent = False
        self._notify()

    def _notify(self):
        self.on_status(self.running, self.total_typed, self.after_decimal, self.delay_ms, self.backend, self.use_vk_mode)

    def set_delay(self, ms: int):
        with self.lock:
            self.delay_ms = max(1, int(ms))
        self._notify()

    def toggle(self):
        if self.running:
            self.stop()
        else:
            self.start()

    def start(self):
        with self.lock:
            if self.running:
                return
            if self.always_restart:
                self.gen = self.char_gen_factory()
                self.total_typed = 0
                self.after_decimal = 0
                self.prefix_sent = False
            self.running = True
        self._notify()
        if self._worker is None or not self._worker.is_alive():
            self._worker = threading.Thread(target=self._run, daemon=True)
            self._worker.start()

    def stop(self):
        with self.lock:
            self.running = False
        self._notify()

    def _send_char(self, ch: str):
        if self.use_vk_mode:
            # Prefer numpad to avoid IME issues
            send_vk_char(ch)
        else:
            send_unicode_char(ch)

    def _send_prefix_if_needed(self):
        with self.lock:
            if not self.prefix_sent:
                should_send = True
                self.prefix_sent = True
            else:
                should_send = False

        if should_send:
            self._send_char('3')
            time.sleep(0.01)
            self._send_char('.')
            with self.lock:
                self.total_typed += 2

    def _run(self):
        while True:
            with self.lock:
                if not self.running:
                    break
                delay = self.delay_ms
                need_prefix = not self.prefix_sent
            if need_prefix:
                self._send_prefix_if_needed()
            try:
                ch = next(self.gen)
            except Exception:
                with self.lock:
                    self.running = False
                self._notify()
                break
            self._send_char(ch)
            with self.lock:
                self.total_typed += 1
                self.after_decimal += 1
            self._notify()
            time.sleep(delay / 1000.0)

# ------------- Tkinter UI + Hotkeys -------------
class AppUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("π 自動輸入（全域快捷鍵）")
        self.root.geometry("740x270")
        self.pi = PiTyper(self.update_status)

        self.status_var = tk.StringVar()
        lbl = ttk.Label(self.root, textvariable=self.status_var, anchor="w", justify="left")
        lbl.pack(fill="x", padx=10, pady=(10, 6))

        frm = ttk.Frame(self.root)
        frm.pack(fill="x", padx=10, pady=6)

        self.start_btn = ttk.Button(frm, text="開始 (Alt+Shift+P)", command=self.pi.toggle)
        self.start_btn.pack(side="left")
        ttk.Button(frm, text="重置 (Alt+Shift+R)", command=self.on_reset).pack(side="left", padx=6)
        ttk.Button(frm, text="離開 (Alt+Shift+Q)", command=self.on_quit).pack(side="left", padx=6)

        self.vk_var = tk.BooleanVar(value=False)
        vk_chk = ttk.Checkbutton(frm, text="VK 模式 (鍵碼輸出，使用主鍵列)", variable=self.vk_var, command=self.on_toggle_vk)
        vk_chk.pack(side="left", padx=12)

        self.restart_var = tk.BooleanVar(value=True)
        rst_chk = ttk.Checkbutton(frm, text="開始一律從 3. 開始", variable=self.restart_var, command=self.on_toggle_restart)
        rst_chk.pack(side="left", padx=12)

        spf = ttk.Frame(self.root)
        spf.pack(fill="x", padx=10, pady=6)
        ttk.Label(spf, text="間隔 (ms/字)：").pack(side="left")
        self.scale = ttk.Scale(spf, from_=1, to=300, value=self.pi.delay_ms, command=self.on_speed_change, length=240)
        self.scale.pack(side="left", padx=6)

        self._hotkey_thread = threading.Thread(target=self._hotkey_loop, daemon=True)
        self._hotkey_thread.start()

        self.root.protocol("WM_DELETE_WINDOW", self.on_quit)

        self.update_status(False, 0, 0, self.pi.delay_ms, self.pi.backend, self.pi.use_vk_mode)

        if self.pi.backend == 'invalid':
            self.root.after(100, lambda: messagebox.showerror(
                "產生器異常",
                "無法驗證 π 產生器，請重開程式或安裝 mpmath 後再試。"
            ))

    def on_toggle_vk(self):
        self.pi.use_vk_mode = self.vk_var.get()
        self.pi._notify()

    def on_toggle_restart(self):
        self.pi.always_restart = self.restart_var.get()
        self.pi._notify()

    def on_reset(self):
        self.pi.stop()
        self.pi.reset_state()

    def on_quit(self):
        try:
            user32.UnregisterHotKey(None, 1)
            user32.UnregisterHotKey(None, 2)
            user32.UnregisterHotKey(None, 3)
        except Exception:
            pass
        self.root.destroy()

    def on_speed_change(self, val):
        self.pi.set_delay(int(float(val)))

    def update_status(self, running, total_typed, after_decimal, delay_ms, backend, use_vk_mode):
        method = backend
        mode = 'VK (主鍵列)' if use_vk_mode else 'Unicode'
        txt = (
            f"狀態：{'執行中' if running else '已停止'}\n"
            f"已輸入：{total_typed} 字（小數位 {after_decimal}）\n"
            f"產生器：{method}（啟動已驗證）\n"
            f"輸出模式：{mode}（遇輸入法干擾可切換 VK；或改回 Unicode）\n"
            f"熱鍵：Alt+Shift+P 開始/停止，Alt+Shift+R 重置，Alt+Shift+Q 離開\n"
            f"提示：滑鼠選好輸入框 → Alt+Shift+P 開始"
        )
        self.root.after(0, self._apply_status, txt, running)

    def _apply_status(self, txt, running):
        self.status_var.set(txt)
        self.start_btn.config(text="停止 (Alt+Shift+P)" if running else "開始 (Alt+Shift+P)")

    def _hotkey_loop(self):
        if not user32.RegisterHotKey(None, 1, MOD_ALT | MOD_SHIFT, VK_P):
            print("註冊 Alt+Shift+P 失敗")
        if not user32.RegisterHotKey(None, 2, MOD_ALT | MOD_SHIFT, VK_R):
            print("註冊 Alt+Shift+R 失敗")
        if not user32.RegisterHotKey(None, 3, MOD_ALT | MOD_SHIFT, VK_Q):
            print("註冊 Alt+Shift+Q 失敗")

        msg = MSG()
        while True:
            ret = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if ret == 0 or ret == -1:
                break
            if msg.message == WM_HOTKEY:
                hotkey_id = msg.wParam
                if hotkey_id == 1:
                    self.pi.toggle()
                elif hotkey_id == 2:
                    self.on_reset()
                elif hotkey_id == 3:
                    self.root.after(0, self.on_quit)
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    def run(self):
        self.root.mainloop()

if __name__ == "__main__":
    AppUI().run()

