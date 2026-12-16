"""Use the same ICO for the executable and the live Windows window."""
from pathlib import Path
import sys
import tkinter as tk

_ICONS={}

def _windows_handles(window):
    import ctypes as c
    from ctypes import wintypes as w
    user=c.windll.user32
    user.GetAncestor.argtypes=[w.HWND,w.UINT]
    user.GetAncestor.restype=w.HWND
    child=window.winfo_id()
    top=user.GetAncestor(child,2) or child
    try:
        frame=int(window.wm_frame(),0)
    except (ValueError,TypeError,tk.TclError):
        frame=0
    return tuple(dict.fromkeys(x for x in (top,frame,child) if x))


def apply_windows_icon(window,icon):
    if sys.platform!="win32" or not icon.is_file():
        return False
    import ctypes as c
    from ctypes import wintypes as w
    user=c.windll.user32
    user.LoadImageW.argtypes=[w.HINSTANCE,w.LPCWSTR,w.UINT,c.c_int,c.c_int,w.UINT]
    user.LoadImageW.restype=w.HANDLE
    user.SendMessageW.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM]
    user.SendMessageW.restype=c.c_ssize_t
    try:
        for index,size in ((0,16),(1,32)):
            key=(str(icon),size)
            if key not in _ICONS:
                _ICONS[key]=user.LoadImageW(None,str(icon),1,size,size,0x10)
            handle=_ICONS[key]
            if not handle:return False
            for hwnd in _windows_handles(window):
                user.SendMessageW(hwnd,0x0080,index,handle)
        return True
    except (OSError,tk.TclError):
        return False


def verify_windows_icon(window):
    if sys.platform!="win32":
        return False
    import ctypes as c
    from ctypes import wintypes as w
    user=c.windll.user32
    user.SendMessageW.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM]
    user.SendMessageW.restype=c.c_ssize_t
    known=set(_ICONS.values())- {None,0}
    return any(user.SendMessageW(h,0x007F,index,0) in known
               for index in (0,1) for h in _windows_handles(window))
