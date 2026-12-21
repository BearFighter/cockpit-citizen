from __future__ import annotations

import logging

from core.ffb.backends.base import LogBackend
from core.ffb.engine import FFBCommand

log = logging.getLogger(__name__)


class DirectInputFfbBackend(LogBackend):
    """Windows DirectInput FFB backend (scaffold).

    Target devices for MVP: Microsoft SideWinder FF2, Logitech G940.
    These expose DirectInput force-feedback effects (constant/periodic/condition).

    This scaffold keeps the interface and effect intent ready. The actual
    DirectInput8 effect creation (SetParameters/Start for condition+periodic
    effects) must be validated against the real hardware on this machine.

    TODO (next): implement via ctypes/comtypes DirectInput8:
      - enumerate FFB-capable devices
      - create condition effects (spring/damper) for resistance/atmospheric feel
      - create periodic effect for gunfire vibration
      - update effect parameters at telemetry rate
    """

    name = "DirectInput FFB (scaffold)"

    def __init__(self, device_name_hint: str = "") -> None:
        super().__init__()
        self.device_name_hint = device_name_hint
        self.device_name = None

    def open(self) -> None:
        # Device enumeration/selection to be implemented with DirectInput8.
        # For now we act as a safe debug sink so the app runs without crashing.
        self._open = True
        self.device_name = self.device_name_hint or "(not bound - scaffold)"
        log.warning("DirectInputFfbBackend is a scaffold; no real FFB effects sent yet.")

    def status(self) -> str:
        base = super().status()
        return f"{self.name} [{self.device_name}] | {base}"
