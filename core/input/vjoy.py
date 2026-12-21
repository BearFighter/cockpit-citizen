"""vJoy output backend (scaffold).

Purpose: combine physical inputs into one virtual vJoy device (SC-focused),
similar in role to Joystick Gremlin but purpose-built for this project.

Grounded references:
- vJoy SDK / vJoyInterface (shauleiz/vJoy): AcquireVJD, RelinquishVJD,
  SetAxis/SetBtn/SetDiscPov/ResetVJD, FFB callback API, etc.
- vJoy devices are DirectInput virtual devices; games see them as joysticks.

Note: vJoy "FFB" capability means the virtual device can *receive* FFB packets
from a game (FFB callback API). That is distinct from a physical FFB stick and
distinct from SC telemetry's force_feedback frame.
"""
from __future__ import annotations

import ctypes
import logging
from dataclasses import dataclass

log = logging.getLogger(__name__)


@dataclass
class VJoyStatus:
    available: bool = False
    enabled: bool = False
    version: int | None = None
    product: str | None = None
    manufacturer: str | None = None
    serial: str | None = None
    error: str | None = None


class VJoyDevice:
    """Minimal vJoy feeder wrapper.

    Requires vJoy installed and vJoyInterface.dll available on PATH.
    This is a scaffold for the input-combiner output path.
    """

    def __init__(self, device_id: int = 1, dll_name: str = "vJoyInterface.dll") -> None:
        self.device_id = device_id
        self.dll_name = dll_name
        self._dll = None
        self._acquired = False

    def load(self) -> VJoyStatus:
        try:
            self._dll = ctypes.WinDLL(self.dll_name)
        except Exception as e:
            return VJoyStatus(available=False, error=f"vJoyInterface.dll not loadable: {e}")

        dll = self._dll
        # Declare a few core functions (BOOL/UINT/VOID patterns)
        try:
            dll.vJoyEnabled.restype = ctypes.c_bool
            dll.GetvJoyVersion.restype = ctypes.c_short
            dll.AcquireVJD.argtypes = [ctypes.c_uint]
            dll.AcquireVJD.restype = ctypes.c_bool
            dll.RelinquishVJD.argtypes = [ctypes.c_uint]
            dll.ResetVJD.argtypes = [ctypes.c_uint]
            dll.ResetVJD.restype = ctypes.c_bool
        except Exception:
            # Older/newer DLLs may differ; keep going.
            pass

        enabled = bool(dll.vJoyEnabled()) if hasattr(dll, "vJoyEnabled") else False
        ver = None
        try:
            ver = int(dll.GetvJoyVersion())
        except Exception:
            pass
        return VJoyStatus(available=True, enabled=enabled, version=ver)

    def acquire(self) -> bool:
        if not self._dll:
            st = self.load()
            if not st.available or not st.enabled:
                log.warning("vJoy not available/enabled: %s", st)
                return False
        assert self._dll is not None
        ok = bool(self._dll.AcquireVJD(ctypes.c_uint(self.device_id)))
        self._acquired = ok
        if ok:
            try:
                self._dll.ResetVJD(ctypes.c_uint(self.device_id))
            except Exception:
                pass
        return ok

    def relinquish(self) -> None:
        if self._dll and self._acquired:
            try:
                self._dll.RelinquishVJD(ctypes.c_uint(self.device_id))
            except Exception:
                pass
        self._acquired = False

    def set_axis(self, axis_hid: int, value: int) -> bool:
        """Set axis value. axis_hid uses vJoy HID_USAGE_X etc. Value range depends on vJoy config."""
        if not self._dll or not self._acquired:
            return False
        try:
            fn = self._dll.SetAxis
            fn.argtypes = [ctypes.c_long, ctypes.c_uint, ctypes.c_uint]
            fn.restype = ctypes.c_bool
            return bool(fn(ctypes.c_long(value), ctypes.c_uint(self.device_id), ctypes.c_uint(axis_hid)))
        except Exception:
            return False

    def set_button(self, button: int, pressed: bool) -> bool:
        if not self._dll or not self._acquired:
            return False
        try:
            fn = self._dll.SetBtn
            fn.argtypes = [ctypes.c_bool, ctypes.c_uint, ctypes.c_ubyte]
            fn.restype = ctypes.c_bool
            return bool(fn(ctypes.c_bool(pressed), ctypes.c_uint(self.device_id), ctypes.c_ubyte(button)))
        except Exception:
            return False
