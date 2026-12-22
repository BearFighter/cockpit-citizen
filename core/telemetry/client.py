from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass
from typing import Callable, Optional

import grpc

from core.state.model import (
    AxisFeedback,
    FlightState,
    ForceFeedbackState,
    GameState,
    PowerState,
    ShieldsState,
    TelemetryState,
    VehicleContext,
    VehicleState,
    WeaponSummary,
    WeaponsState,
)
from core.telemetry.diagnostics import DiagnosticRecorder

log = logging.getLogger(__name__)


@dataclass
class TelemetryConfig:
    host: str = "127.0.0.1"
    port: int = 2942
    passphrase: str = ""
    # Import path for generated gRPC stubs (vendored CIG SDK proto, generated).
    stub_module: str = "sc.game.telemetry.v1.api_pb2_grpc"
    request_module: str = "sc.game.telemetry.v1.api_pb2"
    # gRPC stub class / method names (CIG SDK naming)
    stub_class: str = "GameTelemetryServiceStub"
    stream_method: str = "TelemetryStream"
    request_class: str = "TelemetryStreamRequest"


def _axis(msg) -> AxisFeedback:
    if msg is None:
        return AxisFeedback()
    return AxisFeedback(
        resistance=float(getattr(msg, "resistance", 0.0) or 0.0),
        damping=float(getattr(msg, "damping", 0.0) or 0.0),
    )


def _f(obj, name: str) -> Optional[float]:
    if obj is None or not hasattr(obj, name):
        return None
    try:
        return float(getattr(obj, name))
    except Exception:
        return None


def _b(obj, name: str) -> Optional[bool]:
    if obj is None or not hasattr(obj, name):
        return None
    try:
        return bool(getattr(obj, name))
    except Exception:
        return None


def _s(obj, name: str) -> Optional[str]:
    if obj is None or not hasattr(obj, name):
        return None
    try:
        v = getattr(obj, name)
        return str(v) if v else None
    except Exception:
        return None


def _map_frame(frame, state: TelemetryState) -> TelemetryState:
    now_ms = int(time.time() * 1000)
    state.connected = True
    state.receiving = True
    state.last_update_epoch_ms = now_ms
    state.error = None

    header = getattr(frame, "header", None)
    if header is not None:
        state.last_sequence = int(getattr(header, "sequence", 0) or 0)

    game = getattr(frame, "game", None)
    state.game = GameState(present=game is not None)
    if game is not None:
        # Field names vary by schema/build; read defensively.
        state.game.mode = _s(game, "game_mode") or _s(game, "mode") or state.game.mode
        state.game.state = _s(game, "state") or state.game.state
        for name in ("in_game", "is_in_game"):
            if hasattr(game, name):
                state.game.in_game = bool(getattr(game, name))
        for name in ("in_menu", "is_in_menu"):
            if hasattr(game, name):
                state.game.in_menu = bool(getattr(game, name))

    vehicle = getattr(frame, "vehicle", None)
    state.vehicle = VehicleState(present=vehicle is not None)
    if vehicle is not None:
        vstate = getattr(vehicle, "state", None)
        flight = getattr(vstate, "flight", None) if vstate is not None else None
        instruments = getattr(flight, "instruments", None) if flight is not None else None
        fstate = getattr(flight, "state", None) if flight is not None else None

        # Identity
        state.vehicle.vehicle_name = _s(vstate, "name")
        state.vehicle.class_name = _s(vstate, "class_name")
        vtype = getattr(vstate, "type", None) if vstate is not None else None
        state.vehicle.vehicle_type = str(vtype) if vtype is not None and str(vtype) != "" else None
        if state.vehicle.vehicle_type:
            vt = state.vehicle.vehicle_type.upper()
            if "GROUND" in vt or "WHEELED" in vt or "GRAVLEV" in vt:
                state.vehicle.is_ground_vehicle = True
            elif "SPACESHIP" in vt or "SHIP" in vt:
                state.vehicle.is_ground_vehicle = False

        # Health / shields
        state.vehicle.health = _f(vstate, "health")
        shields = getattr(vstate, "shields", None) if vstate is not None else None
        if shields is not None:
            faces = getattr(shields, "faces", None)
            face_list = [float(x) for x in faces] if faces is not None else []
            state.vehicle.shields = ShieldsState(present=True, level=_f(shields, "level"), faces=face_list)

        # Power
        power = getattr(vstate, "power", None) if vstate is not None else None
        if power is not None:
            state.vehicle.power = PowerState(
                present=True,
                powerplants=_b(power, "powerplants"),
                engines=_b(power, "engines"),
                coolers=_b(power, "coolers"),
                life_support=_b(power, "life_support"),
                sensors=_b(power, "sensors"),
                shield_emitters=_b(power, "shield_emitters"),
                shield_generators=_b(power, "shield_generators"),
                weapons=_b(power, "weapons"),
            )

        # Annunciators (warning lamps) - schema names observed in dumps
        ann = getattr(vstate, "annunciators", None) if vstate is not None else None
        if ann is not None:
            ann_map = {}
            for name in ("hit","misl","prox","pwr","qdrv","radr","shld","thr","wpn","cool","eng","fuel","lock","door","gear"):
                if hasattr(ann, name):
                    val = getattr(ann, name)
                    # can be bool or enum/int; treat truthy non-zero as active
                    try:
                        ann_map[name] = bool(int(val)) if not isinstance(val, bool) else bool(val)
                    except Exception:
                        ann_map[name] = bool(val)
            state.vehicle.annunciators = ann_map

        # Flight instruments
        g_meter = getattr(instruments, "g_meter", None) if instruments is not None else None
        if g_meter is not None:
            # g_meter can be a message (current/max) or a scalar depending on schema
            if hasattr(g_meter, "current"):
                state.vehicle.g_meter = _f(g_meter, "current")
                state.vehicle.g_limit = _f(g_meter, "max") or state.vehicle.g_limit
            else:
                try:
                    state.vehicle.g_meter = float(g_meter)
                except Exception:
                    pass
        if instruments is not None:
            state.vehicle.speed_mps = _f(instruments, "speed")
            boost = getattr(instruments, "boost", None)
            state.vehicle.flight = FlightState(
                gear_deployed=_b(fstate, "gear"),
                vtol_deployed=_b(fstate, "vtol"),
                is_landed=_b(fstate, "is_landed"),
                boost_ratio=_f(boost, "reserves") if boost is not None else None,
                boost_engaged=_b(boost, "engaged") if boost is not None else None,
                hydrogen_fuel=_f(instruments, "hydrogen_fuel"),
                quantum_fuel=_f(instruments, "quantum_fuel"),
                atmospheric_density=_f(instruments, "atmospheric_density"),
                radar_altitude=_f(instruments, "radar_altitude"),
                vertical_speed_mps=_f(instruments, "vertical_speed_indicator"),
                heading_deg=_f(instruments, "heading"),
            )

    weapons = getattr(frame, "weapons", None)
    state.weapons = WeaponsState(present=weapons is not None)
    if weapons is not None:
        state.weapons.preset_index = int(getattr(weapons, "preset_index", 0)) if hasattr(weapons, "preset_index") else None
        settings = getattr(weapons, "settings", None)
        state.weapons.gimbals_locked = _b(settings, "gimbals_locked")
        wlist = []
        for w in getattr(weapons, "weapons", []) or []:
            wlist.append(WeaponSummary(
                name=_s(w, "name") or "",
                is_powered=_b(w, "is_powered"),
                ready_to_fire=_b(w, "ready_to_fire"),
                contained_in_preset=_b(w, "contained_in_preset"),
            ))
        state.weapons.weapons = wlist
        for cm in getattr(weapons, "countermeasures", []) or []:
            ctype = str(getattr(cm, "type", ""))
            amt = getattr(cm, "amount", None)
            if "DECOY" in ctype.upper():
                state.weapons.decoy_count = int(amt) if amt is not None else None
            elif "NOISE" in ctype.upper():
                state.weapons.noise_count = int(amt) if amt is not None else None

    ff = getattr(frame, "force_feedback", None)
    if ff is None:
        state.force_feedback = ForceFeedbackState(present=False)
    else:
        angular = getattr(ff, "angular", None)
        linear = getattr(ff, "linear", None)
        state.force_feedback = ForceFeedbackState(
            present=True,
            angular_x=_axis(getattr(angular, "x", None)),
            angular_y=_axis(getattr(angular, "y", None)),
            angular_z=_axis(getattr(angular, "z", None)),
            linear_x=_axis(getattr(linear, "x", None)),
            linear_y=_axis(getattr(linear, "y", None)),
            linear_z=_axis(getattr(linear, "z", None)),
            gunfire=float(getattr(ff, "gunfire", 0.0) or 0.0),
            stick_shaker=float(getattr(ff, "stick_shaker", 0.0) or 0.0),
        )
        state.weapons.gunfire_active = state.force_feedback.gunfire > 0.01

    # Context detection (conservative, no guessing): based on frame presence only.
    if state.game.in_menu is True:
        state.context = VehicleContext.MENU
    elif getattr(frame, "turret", None) is not None:
        state.context = VehicleContext.TURRET
    elif state.vehicle.present:
        # Distinguishing ground vs air requires verified schema signal; default to ship/vehicle.
        state.context = VehicleContext.GROUND_VEHICLE if state.vehicle.is_ground_vehicle else VehicleContext.SHIP_FLIGHT
    elif getattr(frame, "actor", None) is not None:
        state.context = VehicleContext.ON_FOOT
    else:
        state.context = VehicleContext.UNKNOWN

    state.status = f"Receiving ({state.context.value})"
    return state


class TelemetryClient:
    """SC gRPC telemetry stream client.

    Requires generated protobuf/grpc modules matching the game's schema/SDK.
    See docs/SC_TELEMETRY.md and scripts/generate_proto.ps1.
    """

    def __init__(
        self,
        config: TelemetryConfig,
        on_state: Optional[Callable[[TelemetryState], None]] = None,
        recorder: Optional[DiagnosticRecorder] = None,
    ):
        self.config = config
        self.on_state = on_state
        self.recorder = recorder
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self._state = TelemetryState()

    @property
    def state(self) -> TelemetryState:
        return self._state

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="sc-telemetry", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self.recorder is not None:
            try:
                self.recorder.close()
            except Exception:
                pass

    def _emit(self) -> None:
        if self.on_state:
            self.on_state(self._state)

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self._connect_and_stream()
            except Exception as e:
                self._state.connected = False
                self._state.receiving = False
                self._state.status = "Disconnected (retrying)"
                self._state.error = str(e)
                log.exception("Telemetry stream error")
                self._emit()
                self._stop.wait(2.0)

    def _connect_and_stream(self) -> None:
        # Import generated modules lazily so the app can start without them.
        import importlib

        pb2_grpc = importlib.import_module(self.config.stub_module)
        pb2 = importlib.import_module(self.config.request_module)
        stub_cls = getattr(pb2_grpc, self.config.stub_class)
        req_cls = getattr(pb2, self.config.request_class)

        target = f"{self.config.host}:{self.config.port}"
        channel = grpc.insecure_channel(target)
        stub = stub_cls(channel)
        stream_fn = getattr(stub, self.config.stream_method)

        metadata = []
        if self.config.passphrase:
            # CIG SDK docs mention x-game-telemetry-passphrase; live server may also
            # require/accept Authorization Bearer. Send both for compatibility.
            metadata.append(("x-game-telemetry-passphrase", self.config.passphrase))
            metadata.append(("authorization", f"Bearer {self.config.passphrase}"))

        self._state.status = f"Connecting to {target}..."
        self._state.error = None
        self._emit()

        request = req_cls()
        for frame in stream_fn(request, metadata=metadata or None):
            if self._stop.is_set():
                break
            if self.recorder is not None:
                try:
                    self.recorder.record(frame)
                except Exception:
                    log.exception("Diagnostic record failed")
            self._state = _map_frame(frame, self._state)
            self._emit()

        channel.close()
        self._state.connected = False
        self._state.receiving = False
        self._state.status = "Disconnected"
        self._emit()
