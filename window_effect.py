from ctypes import POINTER, c_bool, sizeof, windll,pointer,c_int,c_uint,byref
from ctypes.wintypes import DWORD, ULONG
from ctypes import POINTER, Structure
from enum import Enum
import json
import sys
import config as cfg
from src.ucfg import ucfg
def get_config():
    with open(cfg.CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

class WINDOWCOMPOSITIONATTRIB(Enum):
    WCA_UNDEFINED = 0,
    WCA_NCRENDERING_ENABLED = 1,
    WCA_NCRENDERING_POLICY = 2,
    WCA_TRANSITIONS_FORCEDISABLED = 3,
    WCA_ALLOW_NCPAINT = 4,
    WCA_CAPTION_BUTTON_BOUNDS = 5,
    WCA_NONCLIENT_RTL_LAYOUT = 6,
    WCA_FORCE_ICONIC_REPRESENTATION = 7,
    WCA_EXTENDED_FRAME_BOUNDS = 8,
    WCA_HAS_ICONIC_BITMAP = 9,
    WCA_THEME_ATTRIBUTES = 10,
    WCA_NCRENDERING_EXILED = 11,
    WCA_NCADORNMENTINFO = 12,
    WCA_EXCLUDED_FROM_LIVEPREVIEW = 13,
    WCA_VIDEO_OVERLAY_ACTIVE = 14,
    WCA_FORCE_ACTIVEWINDOW_APPEARANCE = 15,
    WCA_DISALLOW_PEEK = 16,
    WCA_CLOAK = 17,
    WCA_CLOAKED = 18,
    WCA_ACCENT_POLICY = 19,
    WCA_FREEZE_REPRESENTATION = 20,
    WCA_EVER_UNCLOAKED = 21,
    WCA_VISUAL_OWNER = 22,
    WCA_LAST = 23


class ACCENT_STATE(Enum):
    """ 客户区状态枚举类 """
    ACCENT_DISABLED = 0,
    ACCENT_ENABLE_GRADIENT = 1,
    ACCENT_ENABLE_TRANSPARENTGRADIENT = 2,
    ACCENT_ENABLE_BLURBEHIND = 3,          # Aero效果
    ACCENT_ENABLE_ACRYLICBLURBEHIND = 4,   # 亚克力效果
    ACCENT_INVALID_STATE = 5


def _windows_build():
    """当前 Windows 内部版本号，取不到时返回 0。"""
    try:
        return sys.getwindowsversion().build
    except Exception:
        return 0


def _blur_accent_state():
    """
    Windows 11 上 ACCENT_ENABLE_BLURBEHIND（Aero）会忽略 GradientColor：
    浅色/深色主题的着色和 blur_effect（毛玻璃强度）全部失效，只剩下固定的
    深色模糊，深色主题叠加“半透明增强”后接近纯黑。
    ACRYLICBLURBEHIND（Acrylic）才会按 GradientColor 着色。
    """
    # if _windows_build() >= 22000:
    if ucfg.data['blurType'] == "1":
        return ACCENT_STATE.ACCENT_ENABLE_ACRYLICBLURBEHIND.value[0]
    return ACCENT_STATE.ACCENT_ENABLE_BLURBEHIND.value[0]


class ACCENT_POLICY(Structure):
    """ 设置客户区的具体属性 """
    _fields_ = [
        ('AccentState',   DWORD),
        ('AccentFlags',   DWORD),
        ('GradientColor', DWORD),
        ('AnimationId',   DWORD),
    ]


class WINDOWCOMPOSITIONATTRIBDATA(Structure):
    _fields_ = [
        ('Attribute',  DWORD),
        ('Data',       POINTER(ACCENT_POLICY)), # POINTER()接收任何ctypes类型，并返回一个指针类型
        ('SizeOfData', ULONG),
    ]

class WindowEffect_main():
    """ 调用windows api实现窗口效果 """

    def __init__(self):
        # 调用api
        self.SetWindowCompositionAttribute = windll.user32.SetWindowCompositionAttribute
        self.SetWindowCompositionAttribute.restype = c_bool
        self.SetWindowCompositionAttribute.argtypes = [
            c_int, POINTER(WINDOWCOMPOSITIONATTRIBDATA)]
        # 初始化结构体
        self.accentPolicy = ACCENT_POLICY()
        self.winCompAttrData = WINDOWCOMPOSITIONATTRIBDATA()
        self.winCompAttrData.Attribute = WINDOWCOMPOSITIONATTRIB.WCA_ACCENT_POLICY.value[0]
        self.winCompAttrData.SizeOfData = sizeof(self.accentPolicy)
        self.winCompAttrData.Data = pointer(self.accentPolicy)
    def setLightBlurEffect(self, hWnd: int, 
                       effect: int = 48,
                       isEnableShadow: bool = True, 
                       animationId: int = 0):
        """
        设置偏白色毛玻璃效果
        effect: 透明度通道的十进制值 (0-255)，默认48 (约18.8%不透明度)
        """
        # 确保effect在有效范围内
        effect = 155+effect
        effect = max(0, min(255, effect))
        
        # 白色半透明：A=effect, R=FF, G=FF, B=FF → ARGB格式
        gradientColor = DWORD((effect << 24) | 0xFFFFFF)
        
        # 如果需要ABGR格式，使用这个：
        # gradientColor = DWORD((effect << 24) | 0xFFFFFF)  # 这里ABGR和ARGB对白色是一样的
        
        # 窗口阴影
        accentFlags = DWORD(0x20 | 0x40 | 0x80 | 0x100) if isEnableShadow else DWORD(0)
        # 动画ID
        animationId = DWORD(animationId)
        
        # 配置毛玻璃效果
        self.accentPolicy.AccentState = _blur_accent_state()
        self.accentPolicy.GradientColor = gradientColor
        self.accentPolicy.AnimationId = animationId
        # 浅色路径原本就不使用 AccentFlags，这里保持为 0（Acrylic 也不接受该位掩码）
        self.accentPolicy.AccentFlags = DWORD(0)
        
        # 开启效果
        self.SetWindowCompositionAttribute(hWnd, pointer(self.winCompAttrData))
        set_window_rounded_corners(hWnd)
        print(f"setLightBlurEffect success (effect={effect})")

    def setDarkBlurEffect(self, hWnd: int, 
                      effect: int = 48,
                      isEnableShadow: bool = True, 
                      animationId: int = 0):
        """
        设置偏黑色毛玻璃效果
        effect: 透明度通道的十进制值 (0-255)，默认48 (约18.8%不透明度)
        """
        # 确保effect在有效范围内
        effect = max(0, min(255, effect))
        
        # 黑色半透明：A=effect, R=00, G=00, B=00 → ARGB格式
        gradientColor = DWORD(effect << 24)
        
        # 如果需要ABGR格式，使用这个：
        # gradientColor = DWORD(effect << 24)  # 这里ABGR和ARGB对黑色也是一样的
        
        # 窗口阴影
        accentFlags = DWORD(0x20 | 0x40 | 0x80 | 0x100) if isEnableShadow else DWORD(0)
        # 动画ID
        animationId = DWORD(animationId)
        
        # 配置毛玻璃效果
        self.accentPolicy.AccentState = _blur_accent_state()
        self.accentPolicy.GradientColor = gradientColor
        # Acrylic 不接受 Aero 的 AccentFlags 位掩码，置 0 避免边框异常
        if self.accentPolicy.AccentState == ACCENT_STATE.ACCENT_ENABLE_ACRYLICBLURBEHIND.value[0]:
            self.accentPolicy.AccentFlags = DWORD(0)
        else:
            self.accentPolicy.AccentFlags = accentFlags
        self.accentPolicy.AnimationId = animationId
        
        # 开启效果
        self.SetWindowCompositionAttribute(hWnd, pointer(self.winCompAttrData))
        set_window_rounded_corners(hWnd)
        print(f"setDarkBlurEffect success (effect={effect})")
    
    def invalidate(self, hWnd: int):
        """ 强制窗口重绘一次，促使 DWM 丢弃已合成的模糊/着色层 """
        RDW_INVALIDATE = 0x0001
        RDW_ALLCHILDREN = 0x0080
        RDW_UPDATENOW = 0x0100
        SWP_NOSIZE = 0x0001
        SWP_NOMOVE = 0x0002
        SWP_NOZORDER = 0x0004
        SWP_NOACTIVATE = 0x0010
        SWP_FRAMECHANGED = 0x0020
        windll.user32.RedrawWindow(hWnd, None, None,
                                   RDW_INVALIDATE | RDW_ALLCHILDREN | RDW_UPDATENOW)
        windll.user32.SetWindowPos(hWnd, None, 0, 0, 0, 0,
                                   SWP_NOSIZE | SWP_NOMOVE | SWP_NOZORDER
                                   | SWP_NOACTIVATE | SWP_FRAMECHANGED)

    def resetEffect(self, hWnd: int,corners_only=False):
        """ 恢复窗口默认效果
        
        Parameter
        ----------
        hWnd: int
            窗口句柄
        """
        if corners_only==True:
            set_window_rounded_corners(hWnd, DWM_WINDOW_CORNER_PREFERENCE.DWMWCP_DONOTROUND)
            return
        if get_config()["bgType"]!="1":
            set_window_rounded_corners(hWnd, DWM_WINDOW_CORNER_PREFERENCE.DWMWCP_DONOTROUND)
        self.accentPolicy.AccentState = ACCENT_STATE.ACCENT_DISABLED.value[0]
        self.accentPolicy.GradientColor = DWORD(0)
        self.accentPolicy.AccentFlags = DWORD(0)
        self.accentPolicy.AnimationId = DWORD(0)
        # 应用默认效果
        self.SetWindowCompositionAttribute(hWnd, pointer(self.winCompAttrData))
        # 仅把 AccentState 置为 ACCENT_DISABLED 并不会让 DWM 立即丢弃已经合成的模糊层，
        # 关闭毛玻璃后窗口会残留一层压暗的画面（表现为"关了还是黑的"）。
        # 这里强制重绘 + 通知边框变更，促使 DWM 重新合成一次。
        try:
            self.invalidate(hWnd)
        except Exception as e:
            print(f"invalidate after resetEffect failed: {e}")
        print("resetEffect success")
    
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWM_WINDOW_CORNER_PREFERENCE = c_uint

# 枚举窗口圆角选项
class DWM_WINDOW_CORNER_PREFERENCE(c_int):
    DWMWCP_DEFAULT = 0
    DWMWCP_DONOTROUND = 1
    DWMWCP_ROUND = 2
    DWMWCP_ROUNDSMALL = 3

def set_window_rounded_corners(hwnd, corner_preference=DWM_WINDOW_CORNER_PREFERENCE.DWMWCP_ROUND):
    """
    设置窗口圆角
    hwnd: 窗口句柄
    corner_preference: 圆角偏好设置
    """
    try:
        # 加载dwmapi.dll
        dwmapi = windll.dwmapi
        
        # 设置窗口属性
        preference = DWM_WINDOW_CORNER_PREFERENCE(corner_preference)
        result = dwmapi.DwmSetWindowAttribute(
            hwnd,
            DWMWA_WINDOW_CORNER_PREFERENCE,
            byref(preference),
            sizeof(preference)
        )
        return result == 0  # 成功返回True
    except Exception as e:
        print(f"设置圆角失败: {e}")
        return False
    print("set_window_rounded_corners success")

WindowEffect = WindowEffect_main()
