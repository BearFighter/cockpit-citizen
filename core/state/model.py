from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class VehicleContext(str, Enum):
    UNKNOWN = "unknown"
    ON_FOOT = "on_foot"
    SHIP_FLIGHT = "ship_flight"
    GROUND_VEHICLE = "ground_vehicle"
    TURRET = "turret"
    MENU = "menu"


@dataclass
class AxisFeedback:
    resistance: float = 0.0
    damping: float = 0.0


@dataclass
class ForceFeedbackState:
    # SC frame: force_feedback.angular/linear.{x,y,z} + gunfire + stick_shaker
    angular_x: AxisFeedback = field(default_factory=AxisFeedback)
    angular_y: AxisFeedback = field(default_factory=AxisFeedback)
    angular_z: AxisFeedback = field(default_factory=AxisFeedback)
    linear_x: AxisFeedback = field(default_factory=AxisFeedback)
    linear_y: AxisFeedback = field(default_factory=AxisFeedback)
    linear_z: AxisFeedback = field(default_factory=AxisFeedback)
    gunfire: float = 0.0
    stick_shaker: float = 0.0
    present: bool = False


@dataclass
class VehicleState:
    present: bool = False
    g_meter: Optional[float] = None
    g_limit: Optional[float] = None
    speed_mps: Optional[float] = None
    # Raw name/id when available from schema; left generic to avoid guessing fields.
    vehicle_name: Optional[str] = None
    is_ground_vehicle: Optional[bool] = None  # None = unknown; don't guess


@dataclass
class WeaponsState:
    present: bool = False
    gunfire_active: bool = False  # derived: gunfire signal or weapon event
    last_shot_age_ms: Optional[int] = None


@dataclass
class GameState:
    present: bool = False
    in_game: Optional[bool] = None
    in_menu: Optional[bool] = None
    mode: Optional[str] = None


@dataclass
class TelemetryState:
    connected: bool = False
    receiving: bool = False
    last_sequence: Optional[int] = None
    last_update_epoch_ms: Optional[int] = None
    context: VehicleContext = VehicleContext.UNKNOWN
    game: GameState = field(default_factory=GameState)
    vehicle: VehicleState = field(default_factory=VehicleState)
    weapons: WeaponsState = field(default_factory=WeaponsState)
    force_feedback: ForceFeedbackState = field(default_factory=ForceFeedbackState)
    status: str = "Disconnected"
    error: Optional[str] = None
