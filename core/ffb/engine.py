from __future__ import annotations

from dataclasses import dataclass

from core.state.model import TelemetryState


@dataclass
class FFBCommand:
    """Normalized FFB intent produced by the engine.

    Backends translate these into device-specific effects.
    Values are 0.0..1.0 unless noted.
    """
    # Constant/condition-style forces (feel/resistance)
    spring_x: float = 0.0
    spring_y: float = 0.0
    damper_x: float = 0.0
    damper_y: float = 0.0

    # One-shot / periodic effects
    gunfire: float = 0.0        # cannon/mgun vibration intensity
    stick_shaker: float = 0.0   # SC stick shaker channel

    # Optional global gain (for devices/backends that support device gain)
    master_gain: float = 1.0

    # Diagnostics
    source_context: str = "unknown"


def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


class FFBEngine:
    """Maps SC telemetry to normalized FFB commands.

    Grounded in SC force_feedback frame: angular/linear resistance+damping,
    gunfire, stick_shaker. Mapping is profile-driven; defaults are conservative.
    """

    def __init__(self) -> None:
        # Tunables (will be moved to profiles)
        self.enabled = True
        self.master_gain = 1.0
        self.gunfire_gain = 1.0
        self.resistance_gain = 1.0
        self.damper_gain = 1.0
        self.stick_shaker_gain = 1.0
        # Simple curve: treat telemetry resistance/damping as 0..1-ish; clamp.
        self.deadzone = 0.02

    def update(self, state: TelemetryState) -> FFBCommand:
        if not self.enabled or not state.force_feedback.present:
            return FFBCommand(master_gain=self.master_gain, source_context=state.context.value)

        ff = state.force_feedback

        # "Atmospheric resistance etc" mapping:
        # Use angular X/Y resistance+damping as primary flight-stick feel.
        # (Axis semantics depend on device/profile; exposed as tunables later.)
        spring_x = _clamp(ff.angular_x.resistance * self.resistance_gain)
        spring_y = _clamp(ff.angular_y.resistance * self.resistance_gain)
        damper_x = _clamp(ff.angular_x.damping * self.damper_gain)
        damper_y = _clamp(ff.angular_y.damping * self.damper_gain)

        if spring_x < self.deadzone: spring_x = 0.0
        if spring_y < self.deadzone: spring_y = 0.0
        if damper_x < self.deadzone: damper_x = 0.0
        if damper_y < self.deadzone: damper_y = 0.0

        gunfire = _clamp(ff.gunfire * self.gunfire_gain)
        shaker = _clamp(ff.stick_shaker * self.stick_shaker_gain)

        return FFBCommand(
            spring_x=spring_x,
            spring_y=spring_y,
            damper_x=damper_x,
            damper_y=damper_y,
            gunfire=gunfire,
            stick_shaker=shaker,
            master_gain=_clamp(self.master_gain),
            source_context=state.context.value,
        )
