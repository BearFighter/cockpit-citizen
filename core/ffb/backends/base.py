from __future__ import annotations

from typing import Protocol, List

from core.ffb.engine import FFBCommand


class FFBBackend(Protocol):
    name: str

    def open(self) -> None: ...
    def close(self) -> None: ...
    def apply(self, cmd: FFBCommand) -> None: ...
    def status(self) -> str: ...


class NullBackend:
    name = "None"

    def open(self) -> None:
        return

    def close(self) -> None:
        return

    def apply(self, cmd: FFBCommand) -> None:
        return

    def status(self) -> str:
        return "No FFB device selected"


class LogBackend:
    """Debug backend: records last command; useful for development without hardware."""

    name = "Debug (log only)"

    def __init__(self) -> None:
        self.last: FFBCommand | None = None
        self._open = False

    def open(self) -> None:
        self._open = True

    def close(self) -> None:
        self._open = False

    def apply(self, cmd: FFBCommand) -> None:
        self.last = cmd

    def status(self) -> str:
        if not self._open:
            return "Debug backend closed"
        if not self.last:
            return "Debug backend: no data"
        c = self.last
        return (
            f"spring x={c.spring_x:.2f} y={c.spring_y:.2f} "
            f"damper x={c.damper_x:.2f} y={c.damper_y:.2f} "
            f"gunfire={c.gunfire:.2f} shaker={c.stick_shaker:.2f}"
        )
