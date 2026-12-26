


import win32gui
import win32con
import time
from ctypes import windll, wintypes
import ctypes as ct
import config as cfg
from window_effect import WindowEffect,set_window_rounded_corners
from . import tool
import darkdetect
from .ucfg import ucfg
from .ucfg import get_windowSize,update_windowSize
from . import screen
import webview
from threading import Thread, Event, Lock

# DPI 感知由入口 easyDesktop.py 统一在导入 GUI 模块前初始化


SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004


# ========== 纯 ctypes 窗口过程回调类型 ==========
WNDPROC = ct.WINFUNCTYPE(ct.c_longlong, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

class WNDCLASSEXW(ct.Structure):
    _fields_ = [
        ("cbSize",        wintypes.UINT),
        ("style",         wintypes.UINT),
        ("lpfnWndProc",   WNDPROC),
        ("cbClsExtra",    ct.c_int),
        ("cbWndExtra",    ct.c_int),
        ("hInstance",     wintypes.HINSTANCE),
        ("hIcon",         wintypes.HICON),
        ("hCursor",       wintypes.HANDLE),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName",  wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
        ("hIconSm",       wintypes.HICON),
    ]

# ---- 低级键盘钩子相关类型和常量 ----
HOOKPROC = ct.WINFUNCTYPE(ct.c_longlong, ct.c_int, wintypes.WPARAM, wintypes.LPARAM)

class KBDLLHOOKSTRUCT(ct.Structure):
    _fields_ = [
        ("vkCode",      wintypes.DWORD),
        ("scanCode",    wintypes.DWORD),
        ("flags",       wintypes.DWORD),
        ("time",        wintypes.DWORD),
        ("dwExtraInfo", ct.c_ulonglong),
    ]

_VK_LWIN   = 0x5B
_VK_RWIN   = 0x5C
_VK_LSHIFT = 0xA0
_VK_RSHIFT = 0xA1
_WH_KEYBOARD_LL = 13


class hotkeyMgr:

    _WND_CLASS_NAME = "EasyDesktop_HotkeyWindow_V2"

    def __init__(self):
        self.hotKey = ""
        self._hk_id = 1
        self._run = False
        self._thread = None
        self._hwnd = None
        # 键盘钩子相关
        self._hook_handle = None
        self._hook_proc = None
        self._win_pressed = False
        self._shift_pressed = False

    # ---------- 热键字符串 → 修饰符 + 虚拟键码 ----------

    @staticmethod
    def _parse_hotkey(hotKey: str):
        """将 'left windows+shift' 或 'ctrl+alt+a' 解析为 (mod, vk)"""
        parts = [p.strip().lower() for p in hotKey.split("+")]

        MOD_MAP = {
            "left windows":  win32con.MOD_WIN,
            "right windows": win32con.MOD_WIN,
            "windows":       win32con.MOD_WIN,
            "win":           win32con.MOD_WIN,
            "ctrl":          win32con.MOD_CONTROL,
            "control":       win32con.MOD_CONTROL,
            "alt":           win32con.MOD_ALT,
            "shift":         win32con.MOD_SHIFT,
        }

        VK_MAP = {
            "shift":        win32con.VK_SHIFT,
            "escape":       win32con.VK_ESCAPE,
            "esc":          win32con.VK_ESCAPE,
            "space":        win32con.VK_SPACE,
            "tab":          win32con.VK_TAB,
            "enter":        win32con.VK_RETURN,
            "return":       win32con.VK_RETURN,
            "backspace":    win32con.VK_BACK,
            "delete":       win32con.VK_DELETE,
            "insert":       win32con.VK_INSERT,
            "home":         win32con.VK_HOME,
            "end":          win32con.VK_END,
            "page up":      win32con.VK_PRIOR,
            "page down":    win32con.VK_NEXT,
            "up":           win32con.VK_UP,
            "down":         win32con.VK_DOWN,
            "left":         win32con.VK_LEFT,
            "right":        win32con.VK_RIGHT,
            "caps lock":    win32con.VK_CAPITAL,
            "print screen": win32con.VK_SNAPSHOT,
            "pause":        win32con.VK_PAUSE,
            "num lock":     win32con.VK_NUMLOCK,
            "scroll lock":  win32con.VK_SCROLL,
        }
        for i in range(1, 25):
            VK_MAP[f"f{i}"] = getattr(win32con, f"VK_F{i}", 0x6F + i)

        # 找出哪个键是"主键"（非修饰键）
        key_name = None
        for p in parts:
            if p not in MOD_MAP:
                key_name = p
                break
        # 全是修饰键 → 最后一个作为主键，其余作为修饰键
        if key_name is None and parts:
            key_name = parts[-1]

        mod = 0
        for p in parts:
            if p == key_name:
                continue
            mod |= MOD_MAP.get(p, 0)

        # 解析主键 → 虚拟键码
        vk = VK_MAP.get(key_name) if key_name else None
        if vk is None and key_name and len(key_name) == 1:
            vk = ord(key_name.upper())

        return mod, vk

    # ---------- 纯 ctypes 消息窗口 + 热键注册 ----------

    def _msg_loop(self):
        mod, vk = self._parse_hotkey(self.hotKey)
        if vk is None:
            print(f"[hotkeyMgr] 无法解析热键: '{self.hotKey}'")
            return

        hk_id = self._hk_id
        u32 = ct.windll.user32
        k32 = ct.windll.kernel32
        hinst = k32.GetModuleHandleW(None)

        # ---- 窗口过程 (ctypes 回调，保证能被 DispatchMessageW 调用) ----
        mgr = self  # 闭包引用，避免 self 在回调中绑定问题

        @WNDPROC
        def _wnd_proc(hwnd, msg, wparam, lparam):
            if msg == win32con.WM_HOTKEY:
                if wparam == hk_id:
                    print(f"[hotkeyMgr] 热键触发: {mgr.hotKey}")
                    mgr.hotKey_action()
                else:
                    print(f"[hotkeyMgr] WM_HOTKEY wparam={wparam:#x} (未知)")
            return u32.DefWindowProcW(hwnd, msg, wparam, lparam)
        # 保持回调引用，避免重新注册或线程退出时被 GC 回收导致野指针崩溃
        self._wnd_proc = _wnd_proc

        # 设置 *W 函数的 argtypes，确保参数类型正确
        u32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        u32.DefWindowProcW.restype = ct.c_longlong

        u32.CreateWindowExW.argtypes = [
            wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
            ct.c_int, ct.c_int, ct.c_int, ct.c_int,
            wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
        ]
        u32.CreateWindowExW.restype = wintypes.HWND

        # ---- 注册窗口类 ----
        cls_name = self._WND_CLASS_NAME
        wc = WNDCLASSEXW()
        wc.cbSize = ct.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = _wnd_proc
        wc.hInstance = hinst
        wc.lpszClassName = cls_name

        if not u32.RegisterClassExW(ct.byref(wc)):
            err = k32.GetLastError()
            if err != 1410:  # ERROR_CLASS_ALREADY_EXISTS
                print(f"[hotkeyMgr] RegisterClassExW 失败，错误码: {err}")
                return

        # ---- 创建消息窗口 ----
        hwnd = u32.CreateWindowExW(
            0, cls_name, "", 0, 0, 0, 0, 0,
            win32con.HWND_MESSAGE, None, hinst, None
        )
        if not hwnd:
            print(f"[hotkeyMgr] CreateWindowExW 失败，错误码: {k32.GetLastError()}")
            return

        self._hwnd = hwnd

        # ---- 检测 Win+Shift 系统保留热键，使用低级键盘钩子 ---- #
        use_hook = False
        if mod & win32con.MOD_WIN:
            if vk in (win32con.VK_SHIFT,):
                use_hook = True
                print(f"[hotkeyMgr] '{self.hotKey}' 是系统保留热键，使用低级键盘钩子")

        if use_hook:
            # ---- 安装低级键盘钩子 ---- #
            u32.SetWindowsHookExW.argtypes = [
                ct.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD
            ]
            u32.SetWindowsHookExW.restype = ct.c_void_p
            u32.UnhookWindowsHookEx.argtypes = [ct.c_void_p]
            u32.UnhookWindowsHookEx.restype = wintypes.BOOL
            u32.CallNextHookEx.argtypes = [ct.c_void_p, ct.c_int, wintypes.WPARAM, wintypes.LPARAM]
            u32.CallNextHookEx.restype = ct.c_longlong

            @HOOKPROC
            def _hook_proc(nCode, wParam, lParam):
                if nCode == 0:  # HC_ACTION
                    p = ct.cast(lParam, ct.POINTER(KBDLLHOOKSTRUCT)).contents
                    down = wParam in (win32con.WM_KEYDOWN, win32con.WM_SYSKEYDOWN)
                    up   = wParam in (win32con.WM_KEYUP,   win32con.WM_SYSKEYUP)
                    if down or up:
                        vk_code = p.vkCode
                        if vk_code in (_VK_LWIN, _VK_RWIN):
                            # 放行 Win 键，不干扰系统快捷键（Win+R、Win+E 等）
                            mgr._win_pressed = down
                        elif vk_code in (_VK_LSHIFT, _VK_RSHIFT, win32con.VK_SHIFT):
                            mgr._shift_pressed = down
                            if down and mgr._win_pressed:
                                # Win+Shift 触发 → 关掉开始菜单 + 吃掉 Shift
                                print("[hotkeyMgr] 系统热键触发 (via Hook): Win+Shift")
                                u32.keybd_event(win32con.VK_ESCAPE, 0, 0, 0)
                                u32.keybd_event(win32con.VK_ESCAPE, 0, win32con.KEYEVENTF_KEYUP, 0)
                                mgr.hotKey_action()
                                return 1  # 吃掉 Shift，阻止切换键盘布局
                return u32.CallNextHookEx(None, nCode, wParam, lParam)

            self._hook_proc = _hook_proc  # 保持引用，防止 GC
            hook_handle = u32.SetWindowsHookExW(_WH_KEYBOARD_LL, _hook_proc, None, 0)
            if hook_handle:
                self._hook_handle = hook_handle
                print("[hotkeyMgr] 键盘钩子已安装")
            else:
                err = k32.GetLastError()
                print(f"[hotkeyMgr] 键盘钩子安装失败，错误码: {err}")
                u32.DestroyWindow(hwnd)
                self._hwnd = None
                return

            test_ok = False
        else:
            # ---- 注册系统热键 (RegisterHotKey) ---- #
            if not u32.RegisterHotKey(hwnd, hk_id, mod, vk):
                print(f"[hotkeyMgr] RegisterHotKey 失败: '{self.hotKey}' (可能被其他程序占用)")
                u32.DestroyWindow(hwnd)
                self._hwnd = None
                return

            print(f"[hotkeyMgr] 热键已注册: {self.hotKey} (mod={mod:#x}, vk={vk:#x})")
            test_ok = False

        # ---- 给自己发一条测试消息，验证消息循环是否正常 ---- #
        u32.PostMessageW(hwnd, win32con.WM_USER, 0xDEAD, 0xBEEF)
        print("[hotkeyMgr] 已发送 WM_USER 测试消息，如果收到说明消息循环正常")

        # ---- 消息循环 ---- #
        u32.GetMessageW.argtypes = [wintypes.LPMSG, wintypes.HWND, wintypes.UINT, wintypes.UINT]
        u32.GetMessageW.restype = wintypes.BOOL
        u32.TranslateMessage.argtypes = [ct.POINTER(wintypes.MSG)]
        u32.TranslateMessage.restype = wintypes.BOOL
        u32.DispatchMessageW.argtypes = [ct.POINTER(wintypes.MSG)]
        u32.DispatchMessageW.restype = ct.c_longlong

        msg = wintypes.MSG()
        try:
            while self._run:
                ret = u32.GetMessageW(ct.byref(msg), None, 0, 0)
                if ret == 0:
                    print("[hotkeyMgr] GetMessageW 返回 0 (WM_QUIT)，退出循环")
                    break
                if ret == -1:
                    err = k32.GetLastError()
                    print(f"[hotkeyMgr] GetMessageW 返回 -1，错误码: {err}，退出循环")
                    break
                u32.TranslateMessage(ct.byref(msg))
                u32.DispatchMessageW(ct.byref(msg))
        finally:
            if self._hook_handle:
                u32.UnhookWindowsHookEx(self._hook_handle)
                self._hook_handle = None
                self._hook_proc = None
                print("[hotkeyMgr] 键盘钩子已卸载")
            if not use_hook:
                u32.UnregisterHotKey(hwnd, hk_id)
                if test_ok:
                    u32.UnregisterHotKey(hwnd, 99)
            u32.DestroyWindow(hwnd)
            u32.UnregisterClassW(cls_name, hinst)
            self._hwnd = None
            print("[hotkeyMgr] 热键已注销")

    # ---------- 对外接口 ----------

    def hotKey_action(self):
        # 移除对 ignore_action 的拦截，手动热键应该始终有效
        try:
            if windowMgr.window_state == False:
                windowMgr.key_quick_start = True
            else:
                windowMgr.fullscreen_close = True
        except Exception as e:
            print(f"[hotkeyMgr] hotKey_action 异常: {e}")

    def startTread(self):
        print("start hotkey thread")
        self._run = True
        self._thread = Thread(target=self._msg_loop, daemon=True)
        self._thread.start()

    def register(self, hotKey):
        self.hotKey = hotKey
        # 先停止旧线程（不要跨线程卸载钩子，让 finally 同线程清理）
        self._run = False
        if self._hwnd:
            try:
                ct.windll.user32.PostMessageW(self._hwnd, win32con.WM_QUIT, 0, 0)
            except:
                pass
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)
        # 启动新线程
        self.startTread()

    def _clear(self):
        self._run = False

    def hotkey_init(self):
        if ucfg.data["cf_type"] == "2":
            self.register("left windows+shift")
        if ucfg.data["cf_type"] == "3":
            self.register("left windows+escape")
        if ucfg.data["cf_type"] == "4":
            self.register(ucfg.data["cf_hotkey"])

    def cleanup(self):
        self._run = False
        # 先发 WM_QUIT，让线程的 finally 同线程清理钩子
        if self._hwnd:
            try:
                ct.windll.user32.PostMessageW(self._hwnd, win32con.WM_QUIT, 0, 0)
            except:
                pass
        if self._thread:
            self._thread.join(timeout=2)
        # 兜底：如果线程未能正常退出，跨线程卸载钩子
        if self._hook_handle:
            try:
                ct.windll.user32.UnhookWindowsHookEx(self._hook_handle)
            except:
                pass
            self._hook_handle = None
            self._hook_proc = None


hotkeyReg = hotkeyMgr()


class resize_widnow_api:
    def fit_window_end(self):
        resize_win.fit_window_end()
    def fit_resize(self):
        # global fit_hwnd
        width, height, end_x, end_y = tool.get_window_inf("easyDesktop-fit")
        sw,sh = screen.get_active_screen_size()
        if (width+end_x)>sw:
            width = sw-end_x
        if (height+end_y)>sh:
            height = sh-end_y
        win32gui.MoveWindow(resize_win.fit_hwnd, end_x, end_y, width, height, True)
    def get_version(self):
        return {"success":True,"version":cfg.APP_VERSION}
        
class resize_window():
    def __init__(self):
        self.resize_window = None
        self.has_cleared_fit = False
        self.fit_hwnd = None
        self.resizeApi = resize_widnow_api()
    def fit_window_start(self):
        # global ignore_action, ucfg.data, resize_window, hwnd, has_cleared_fit,fit_hwnd
        if ucfg.data["full_screen"] == True:
            return
        windowMgr.disable_autoClose()
        ww,hh = get_windowSize()
        width, height, end_x, end_y = tool.get_window_inf()
        windowMgr.window.hide()
        self.resize_window = webview.create_window(
            "easyDesktop-fit",
            "easyFileDesk.html",
            x=end_x,
            y=end_y,
            js_api=self.resizeApi,
            confirm_close=False,
            shadow=True,
            on_top=True,
            resizable=True,
            draggable=False,
        )
        self.has_cleared_fit = False
        self.resize_window.resize(ww, hh)
        self.resize_window.evaluate_js("disable_settings()")
        fit_hwnd = win32gui.FindWindow(None, "easyDesktop-fit")
        win32gui.MoveWindow(fit_hwnd, end_x, end_y, width, height, True)
        tool.remove_title_bar(fit_hwnd)
        self.fit_hwnd = fit_hwnd
        print("ucfg.data:", ww, hh)
        print("window: ", width, height)
        print("webview:", windowMgr.window.width, windowMgr.window.height)
        time.sleep(3)
        while True:
            try:
                self.resize_window.get_cookies()
                active_hwnd = tool.get_active_window()
                if not active_hwnd:
                    break
                window_title = win32gui.GetWindowText(active_hwnd)
                if window_title != "easyDesktop-fit":
                    break
            except:
                break
            time.sleep(cfg.MOUSE_CHECK_INTERVAL)
        if self.has_cleared_fit == False:
            self.fit_window_end()
    def fit_window_end(self):
        # global ignore_action, ucfg.data, resize_window, has_cleared_fit
        self.resizeApi.fit_resize()
        self.has_cleared_fit = True
        try:
            width, height, end_x, end_y = tool.get_window_inf(self.resize_window.title)
        except:
            windowMgr.window.show()
            return
        flags = SWP_NOMOVE | SWP_NOZORDER | 0x0008 # 组合标志位
        endx,endy = tool.get_targetPos(width, height)
        win32gui.MoveWindow(windowMgr.hwnd, endx, endy, width, height, True)
        update_windowSize(width, height)
        # ucfg.update_config("width", width)
        # ucfg.update_config("height", height)
        self.resize_window.destroy()
        windowMgr.window.show()
        if ucfg.data['blur_bg']==True:
            windowMgr.fit_blur_effect()
        time.sleep(1)
        windowMgr.enable_autoClose()
resize_win = resize_window()

class windowMgr_main():
    def __init__(self):
        self.window = None
        self.ignore_action = False
        self.window_state = False
        self.key_quick_start = False
        self.fullscreen_close = False
        self.moving = False
        self.start_action = False
        self.hwnd = None
        self._state_lock = Lock()
        
    def set_window(self, window):
        self.window = window
    def update_hwnd(self):
        self.hwnd = win32gui.FindWindow(None, cfg.DEFAULT_WINDOW_TITLE)
    def disable_autoClose(self):
        self.ignore_action = True
    def enable_autoClose(self):
        self.ignore_action = False
    def call_js(self,js_code):
        try:
            # 【复审修复】返回 evaluate_js 结果：res_load.delay_update_action 依赖它取
            # AppState.currentPath 判断是否仍在当前目录、决定是否刷新。原先无 return 恒为 None，
            # 会导致冷启动占位图标永远不刷新成真实图标（P1 后台刷新失效）。
            return self.window.evaluate_js(js_code)
        except:
            print(f"调用js失败: {js_code}")
            return None
        
    def animateWindow(
        self,start_x, start_y, end_x, end_y, width, height, steps=cfg.ANIMATION_STEPS, delay=cfg.ANIMATION_DELAY
    ):
        try:
            positions = []
            w = width
            h = height
            for i in range(steps + 1):
                progress = i / steps
                eased = progress * (2 - progress)  # easeOutQuad
                x = start_x + (end_x - start_x) * eased
                y = start_y + (end_y - start_y) * eased
                positions.append((int(x), int(y),int(w),int(h)))
            
            delay = 0.25 / steps  # 总时长250ms
            hwnd = self.hwnd if self.hwnd else win32gui.FindWindow(None, cfg.DEFAULT_WINDOW_TITLE)
            if not hwnd:
                return
                
            for x, y, w, h in positions:
                try:
                    win32gui.MoveWindow(hwnd, x, y, w, h, False)
                except:
                    break # 窗口可能已失效
                time.sleep(delay)
        except Exception as e:
            print(f"动画执行异常: {e}")
    def out_window(self):
        with self._state_lock:
            if self.moving:
                return False
            self.moving = True
        try:
            screen.active_screen.markActive()
            self.window.evaluate_js("document.getElementById('screen_infShow').innerText='当前屏幕："+screen.get_info_str()+"';")
            ww,hh = get_windowSize()
            screen_width,screen_height,ox,oy = screen.get_active_screen_size(True)
            self.key_quick_start = False
            self.window.evaluate_js("document.getElementById('themeSettingsPanel').style.display='none';enableScroll();")
            hwnd = win32gui.FindWindow(None, cfg.DEFAULT_WINDOW_TITLE)
            if not hwnd:
                print(f"未找到名为 '{cfg.DEFAULT_WINDOW_TITLE}' 的窗口")
                return False
            self.window_state = True
            
            if ucfg.data["full_screen"] == True:
                width = screen_width
                height = screen_height
            else:
                width = min(ww, screen_width)
                height = min(hh, screen_height)
            
            try:
                windll.user32.keybd_event(0x12, 0, 0, 0)
                windll.user32.SetForegroundWindow(hwnd)
                windll.user32.keybd_event(0x12, 0, 0x0002, 0)
            except:
                pass
                
            if ucfg.data["outPos"]=="1":
                start_x = ox+(-width)
                start_y = oy+(screen_height - height // 2)
            elif ucfg.data["outPos"]=="2":
                start_x = ox+(-width)
                start_y = oy+( - (height // 2))
            elif ucfg.data["outPos"]=="3":
                start_x = ox+(int((screen_width-width)//2))
                start_y = oy+(screen_height + height)
            elif ucfg.data["outPos"]=="4":
                start_x = ox+((screen_width-width)//2)
                start_y = oy+(-height)
                
            if ucfg.data["full_screen"] == True:
                end_x = ox
                end_y = oy
            else:
                end_x,end_y = tool.get_targetPos(width,height)
                end_x = max(ox, min(end_x, ox + screen_width - width))
                end_y = max(oy, min(end_y, oy + screen_height - height))
            
            offset = 1 if len(webview.screens) > 1 else 0
            need_dpi_fix = screen.is_point_on_other_screen(start_x, start_y) and len(webview.screens)>1
            
            if need_dpi_fix:
                win32gui.MoveWindow(hwnd, start_x, start_y, width, height+offset, True)
                win32gui.UpdateWindow(hwnd)
            
            self.window.show()
            Thread(target=self.fit_blur_effect, daemon=True).start()
            self.animateWindow(start_x, start_y, end_x, end_y, width, height)
            
            if need_dpi_fix:
                win32gui.MoveWindow(hwnd, end_x, end_y, width, height+1, True)
                self.window.hide()
                self.window.show()
                
            self.window.evaluate_js("window_state=true;")
            self.window.evaluate_js("NavigationManager.refreshCurrentPath(true,false,false,false,true);fit_btnBar();")
            tool.mouseState.reset()
        finally:
            self.moving = False

        # 隐藏检测循环
        while True:
            # 允许通过手动标志强制关闭
            if self.fullscreen_close:
                break
                
            # 自动关闭条件检测
            if not self.ignore_action:
                if ucfg.data["out_cf_type"] == "2" and (
                    tool.is_ed_focused() or (tool.mouseState.get_state() and not tool.is_ed_focused())
                ):
                    break
                if ucfg.data["out_cf_type"] == "1" and (
                    tool.is_mouse_in_easyDesktop() or (tool.mouseState.get_state() and not tool.is_ed_focused())
                ):
                    break
                if ucfg.data["fdr"] and tool.is_focused_window_fullscreen():
                    break
            
            time.sleep(cfg.MOUSE_CHECK_INTERVAL)

        # 等待离开触发点循环
        while True:
            # 允许通过手动标志强制关闭
            if self.fullscreen_close:
                self.fullscreen_close = False
                return True
                
            if ucfg.data["out_cf_type"] == "1" or (ucfg.data["out_cf_type"]=="3" and ucfg.data["cf_type"]=="1"):
                tj = not tool.is_mouse_in_easyDesktop()
            else:
                tj = not tool.is_ed_focused()
                
            # 如果不处于忽略动作状态，且满足离开条件，或者窗口已被外部改变状态
            if not self.ignore_action:
                if (tj and not ucfg.data["full_screen"]):
                    return True
            
            if not self.window_state:
                break
            time.sleep(cfg.MOUSE_CHECK_INTERVAL)
            
        return False


    def moveIn_window(self,animate=True):
        with self._state_lock:
            if self.moving:
                return
            self.moving = True
        try:
            self.window_state = False
            hwnd = win32gui.FindWindow(None, cfg.DEFAULT_WINDOW_TITLE)
            if not hwnd:
                print(f"未找到名为 '{cfg.DEFAULT_WINDOW_TITLE}' 的窗口")
                return
            
            screen_width,screen_height,ox,oy = screen.get_active_screen_size(True)
            rect = tool.get_window_rect(hwnd)
            width, height = rect["width"], rect["height"]
            current_x, current_y = rect["left"], rect["top"]
            
            if ucfg.data["outPos"]=="1":
                start_x, start_y = ox-width, oy+(screen_height - height // 2)
            elif ucfg.data["outPos"]=="2":
                start_x, start_y = ox-width, oy-(height // 2)
            elif ucfg.data["outPos"]=="3":
                start_x, start_y = ox+int((screen_width-width)//2), oy+screen_height+height
            elif ucfg.data["outPos"]=="4":
                start_x, start_y = ox+(screen_width-width)//2, oy-height
            
            self.window.evaluate_js("window_state=false;preview_runing = false;MenuManager.hideAllMenus();")
            if animate:
                self.animateWindow(current_x, current_y, start_x, start_y, width, height)
            else:
                win32gui.MoveWindow(hwnd, start_x, start_y, width, height, False)
            
            self.window.hide()
            self.window.evaluate_js("GroupManager.closeGroup();")
        finally:
            self.moving = False

    def _lifecycle_loop(self):
        """主生命周期循环，消除递归调用栈累积"""
        while True:
            triggered = self.wait_open()
            if triggered:
                should_hide = self.out_window()
                if should_hide:
                    self.moveIn_window()
            else:
                time.sleep(cfg.SLEEP_INTERVAL)
    def wait_open(self):
        """等待呼出触发条件。返回 True 表示触发，返回 False 表示窗口状态已改变"""
        start_wait_time = int(time.time())
        self.had_refresh = False
        
        while True:
            # 定期刷新逻辑
            if int(time.time()) - start_wait_time > cfg.WAIT_TIMEOUT:
                if not self.had_refresh:
                    self.call_refresh()
                    self.had_refresh = True
            
            # 全屏检测跳过
            if ucfg.data.get("fdr") == True:
                if tool.is_focused_window_fullscreen():
                    time.sleep(cfg.SLEEP_INTERVAL)
                    continue
            
            # 手动触发检测 (优先级最高)
            # 即使 window_state 为 True，如果收到了手动触发指令，也应该返回 True 
            # 这样 lifecycle_loop 会调用 out_window，从而有机会修复可能的状态不一致或重新显示窗口
            if self.key_quick_start or self.start_action:
                self.start_action = False
                # 注意：key_quick_start 在 out_window 中重置
                return True
            
            # 自动触发检测 (角落触发)
            if not self.ignore_action:
                if tool.is_desktop_and_mouse_in_corner(wait=cfg.cornerSize_m[ucfg.data["corner_size"]][1]) and ucfg.data["cf_type"] == "1":
                    return True
            
            # 状态同步检查：如果 window_state 为 True 但实际上在 lifecycle_loop 中没有处于 out_window 的循环里，
            # 这种情况说明状态可能错乱了。我们返回 False 让 lifecycle_loop 继续循环。
            # 但为了防止死循环，如果 window_state 为 True，我们稍微多睡一会。
            if self.window_state:
                time.sleep(cfg.SLEEP_INTERVAL * 2)
                return False
                
            time.sleep(cfg.SLEEP_INTERVAL)
    def fit_blur_effect(self):
        width, height, end_x, end_y = tool.get_window_inf()
        if ucfg.data["themeChangeType"]=="2":
            color_r = tool.is_screenshot_light((end_x,end_y,end_x+width,end_y+height),threshold=0.4)
            if color_r == True:
                if ucfg.data["theme"]!="custom":
                    self.window.evaluate_js("load_theme('light',true)")
                if ucfg.data['blur_bg']==True:
                    WindowEffect.setLightBlurEffect(self.hwnd,effect=ucfg.data["blur_effect"])
                    print("from fbe")
            else:
                if ucfg.data["theme"]!="custom":
                    self.window.evaluate_js("load_theme('dark',true)")
                if ucfg.data['blur_bg']==True:
                    WindowEffect.setDarkBlurEffect(self.hwnd,effect=ucfg.data["blur_effect"])
                    print("from fbe")
        if ucfg.data['blur_bg']==False:
            time.sleep(0.2)
            WindowEffect.setLightBlurEffect(self.hwnd,effect=ucfg.data["blur_effect"])
            WindowEffect.resetEffect(self.hwnd)

    def load_blur_effect(self,b_type='Acrylic'):
        self.update_hwnd()
        if ucfg.data['blur_bg']==False:
            # 同上：关闭状态下切换主题也要清掉 accent，避免残留着色
            WindowEffect.resetEffect(self.hwnd)
            return
        WindowEffect.resetEffect(self.hwnd)
        print("from lbe")
        if b_type=='Acrylic':
            WindowEffect.setLightBlurEffect(self.hwnd,effect=ucfg.data["blur_effect"])
        else:
            WindowEffect.setDarkBlurEffect(self.hwnd,effect=ucfg.data["blur_effect"])
    def set_blur(self,open_state,real_theme=None):
        # global hwnd,ucfg.data
        hwnd = windowMgr.hwnd
        if ucfg.data["blur_bg"]==False:
            # 关闭毛玻璃时必须撤销窗口上的 accent，否则上一帧的模糊/着色会残留，
            # 表现为开关已经关掉、背景却依旧发黑。
            WindowEffect.resetEffect(hwnd)
            return
        if real_theme == None:
            real_theme = ucfg.data["theme"]
        if open_state==True:
            if real_theme=="light":
                WindowEffect.setLightBlurEffect(hwnd,effect=ucfg.data["blur_effect"])
                print("from sb")
            else:
                WindowEffect.setDarkBlurEffect(hwnd,effect=ucfg.data["blur_effect"])
                print("from sb")
        else:
            WindowEffect.resetEffect(hwnd)

    def sys_theme(self):
        if darkdetect.isDark() == True:
            self.window.evaluate_js("load_theme('dark')")
        else:
            self.window.evaluate_js("load_theme('light')")
    def update_state(self,part,data):
        hwnd = self.hwnd
        ww,hh = get_windowSize()
        screen_width, screen_height = screen.get_screen_size()
        if part == "themeChangeType":
            if data == "1":
                self.sys_theme()
            elif data == "2":
                windowMgr.fit_blur_effect()
                
        if part == "auto_start":
            if data == True:
                # 若已开任务计划快速自启，只保留任务，不写 Run（避免双启动）
                if tool.is_taskScheduler_enabled():
                    pass
                else:
                    tool.autoStart_registry()
            else:
                tool.remove_autoStart_registry()
                # 关闭自启动时一并取消任务计划快速自启
                tool.remove_autoStart_taskScheduler()
        if part == "auto_start_priority":
            if data == True:
                rs = tool.autoStart_taskScheduler()
                if rs:
                    # 任务计划成功后移除注册表 Run，避免登录双拉起
                    tool.remove_autoStart_registry()
                    self.window.evaluate_js("setPriorityBtnActive(true)")
            else:
                rs = tool.remove_autoStart_taskScheduler()
                if rs:
                    # 仍开启自启动时写回 Run
                    if ucfg.data.get("auto_start"):
                        tool.autoStart_registry()
                    self.window.evaluate_js("setPriorityBtnActive(false)")
        if part == "get_taskScheduler_state":
            enabled = tool.is_taskScheduler_enabled()
            self.window.evaluate_js(f"setPriorityBtnActive({str(enabled).lower()})")
        if part == "full_screen":
            if data == False:
                self.ignore_action = True
                self.window.resize(ww, hh)
                width, height, end_x, end_y = tool.get_window_inf(self.window.title)
                win32gui.MoveWindow(hwnd, int(end_x), int(end_y), width, height, True)
                time.sleep(1)
                self.ignore_action = False
            else:
                self.window.hide()
                win32gui.MoveWindow(windowMgr.hwnd, 0, 0, screen_width, screen_height, True)
                self.window.show()
        if part == "show_sysApp":
            self.call_refresh()
        if part == "cf_hotkey":
            ucfg.update_config("cf_type","4")
        if part == "outPos":
            rect = tool.get_window_rect(hwnd)
            width = rect["width"]
            height = rect["height"]
            current_x = rect["left"]
            current_y = rect["top"]
            go_x,go_y = tool.get_targetPos(width,height)
            print("update_ani")
            self.animateWindow(current_x, current_y, go_x, go_y, width, height)
        if part == "blur_effect":
            if ucfg.data['blur_bg']== True and ucfg.data['bgType']!="1":
                now_t = self.window.evaluate_js("ThemeManager.now_theme")
                if now_t=="light":
                    WindowEffect.setLightBlurEffect(hwnd,effect=ucfg.data['blur_effect'])
                    print("from uc")
        if part == "blur_bg":
            if ucfg.data['blur_bg']==False:
                WindowEffect.resetEffect(hwnd)
        if part == 'blurType':
            if ucfg.data['blur_bg']:
                now_t = self.window.evaluate_js("ThemeManager.now_theme")
                if now_t=="light":
                    WindowEffect.setLightBlurEffect(hwnd,effect=ucfg.data['blur_effect'])
                else:
                    WindowEffect.setDarkBlurEffect(hwnd,effect=ucfg.data['blur_effect'])
        if part == "bgType":
            if data!='1':
                if ucfg.data['blur_bg']==False:
                    WindowEffect.resetEffect(hwnd,True)
            else:
                set_window_rounded_corners(hwnd)
        if part == "cf_type" or part == "cf_hotkey":
            hotkeyReg.hotkey_init()
    def call_refresh(self):
        self.window.evaluate_js("document.getElementById('b2d').click();fit_btnBar();scroll_top();")

windowMgr = windowMgr_main()
