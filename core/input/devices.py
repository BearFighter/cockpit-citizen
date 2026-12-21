from __future__ import annotations

import ctypes
from dataclasses import dataclass
from typing import List


@dataclass
class JoystickDevice:
    index: int
    name: str
    axes: int
    buttons: int
    driver: str = ""


def list_joysticks_winmm() -> List[JoystickDevice]:
    """List joysticks via winmm (basic, always available on Windows)."""
    out: List[JoystickDevice] = []
    try:
        winmm = ctypes.windll.winmm
    except Exception:
        return out

    class JOYCAPS(ctypes.Structure):
        _fields_ = [
            ("wMid", ctypes.c_ushort),
            ("wPid", ctypes.c_ushort),
            ("szPname", ctypes.c_wchar * 32),
            ("wXmin", ctypes.c_uint),
            ("wXmax", ctypes.c_uint),
            ("wYmin", ctypes.c_uint),
            ("wYmax", ctypes.c_uint),
            ("wZmin", ctypes.c_uint),
            ("wZmax", ctypes.c_uint),
            ("wNumButtons", ctypes.c_uint),
            ("wPeriodMin", ctypes.c_uint),
            ("wPeriodMax", ctypes.c_uint),
            ("wRmin", ctypes.c_uint),
            ("wRmax", ctypes.c_uint),
            ("wUmin", ctypes.c_uint),
            ("wUmax", ctypes.c_uint),
            ("wVmin", ctypes.c_uint),
            ("wVmax", ctypes.c_uint),
            ("wCaps", ctypes.c_uint),
            ("wMaxAxes", ctypes.c_uint),
            ("wNumAxes", ctypes.c_uint),
            ("wMaxButtons", ctypes.c_uint),
            ("szRegKey", ctypes.c_wchar * 32),
            ("szOEMVxD", ctypes.c_wchar * 260),
        ]

    try:
        num = int(winmm.joyGetNumDevs())
    except Exception:
        return out

    for i in range(num):
        caps = JOYCAPS()
        try:
            res = winmm.joyGetDevCapsW(i, ctypes.byref(caps), ctypes.sizeof(caps))
        except Exception:
            continue
        if res != 0:  # JOYERR_NOERROR
            continue
        name = caps.szPname.strip()
        if not name:
            continue
        out.append(JoystickDevice(index=i, name=name, axes=int(caps.wNumAxes), buttons=int(caps.wNumButtons)))
    return out
