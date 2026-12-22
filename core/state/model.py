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
class ShieldsState:
    present: bool = False
    level: Optional[float] = None
    faces: list[float] = field(default_factory=list)


@dataclass
class PowerState:
    present: bool = False
    powerplants: Optional[bool] = None
    engines: Optional[bool] = None
    coolers: Optional[bool] = None
    life_support: Optional[bool] = None
    sensors: Optional[bool] = None
    shield_emitters: Optional[bool] = None
    shield_generators: Optional[bool] = None
    weapons: Optional[bool] = None


@dataclass
class FlightState:
    gear_deployed: Optional[bool] = None
    vtol_deployed: Optional[bool] = None
    is_landed: Optional[bool] = None
    boost_ratio: Optional[float] = None
    boost_engaged: Optional[bool] = None
    hydrogen_fuel: Optional[float] = None
    quantum_fuel: Optional[float] = None
    atmospheric_density: Optional[float] = None
    radar_altitude: Optional[float] = None
    vertical_speed_mps: Optional[float] = None
    heading_deg: Optional[float] = None


@dataclass
class VehicleState:
    present: bool = False
    g_meter: Optional[float] = None
    g_limit: Optional[float] = None
    speed_mps: Optional[float] = None
    # Raw name/id when available from schema; left generic to avoid guessing fields.
    vehicle_name: Optional[str] = None
    class_name: Optional[str] = None
    vehicle_type: Optional[str] = None
    is_ground_vehicle: Optional[bool] = None  # None = unknown; don't guess
    health: Optional[float] = None
    shields: ShieldsState = field(default_factory=ShieldsState)
    power: PowerState = field(default_factory=PowerState)
    flight: FlightState = field(default_factory=FlightState)
    annunciators: dict[str, bool] = field(default_factory=dict)


@dataclass
class WeaponSummary:
    name: str = ""
    is_powered: Optional[bool] = None
    ready_to_fire: Optional[bool] = None
    contained_in_preset: Optional[bool] = None


@dataclass
class WeaponsState:
    present: bool = False
    gunfire_active: bool = False  # derived: gunfire signal or weapon event
    last_shot_age_ms: Optional[int] = None
    preset_index: Optional[int] = None
    gimbals_locked: Optional[bool] = None
    weapons: list[WeaponSummary] = field(default_factory=list)
    decoy_count: Optional[int] = None
    noise_count: Optional[int] = None


@dataclass
class GameState:
    present: bool = False
    in_game: Optional[bool] = None
    in_menu: Optional[bool] = None
    mode: Optional[str] = None
    state: Optional[str] = None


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
