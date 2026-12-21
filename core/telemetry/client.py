from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass
from typing import Callable, Optional

import grpc

from core.state.model import (
    AxisFeedback,
    ForceFeedbackState,
    TelemetryState,
    VehicleContext,
    VehicleState,
    WeaponsState,
    GameState,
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
        state.game.mode = str(getattr(game, "mode", "")) or state.game.mode
        # Heuristic: some schemas expose menu/game state flags; keep optional.
        for name in ("in_game", "is_in_game"):
            if hasattr(game, name):
                state.game.in_game = bool(getattr(game, name))
        for name in ("in_menu", "is_in_menu"):
            if hasattr(game, name):
                state.game.in_menu = bool(getattr(game, name))

    vehicle = getattr(frame, "vehicle", None)
    state.vehicle = VehicleState(present=vehicle is not None)
    if vehicle is not None:
        # Common path: vehicle.state.flight.instruments.g_meter (schema-dependent; defensive)
        vstate = getattr(vehicle, "state", None)
        flight = getattr(vstate, "flight", None) if vstate is not None else None
        instruments = getattr(flight, "instruments", None) if flight is not None else None
        g_meter = getattr(instruments, "g_meter", None) if instruments is not None else None
        if g_meter is not None:
            try:
                state.vehicle.g_meter = float(g_meter)
            except Exception:
                pass
        # g limit names vary; try a few known-ish candidates without guessing semantics.
        for attr in ("g_limit", "g_max", "max_g"):
            if instruments is not None and hasattr(instruments, attr):
                try:
                    state.vehicle.g_limit = float(getattr(instruments, attr))
                except Exception:
                    pass

    weapons = getattr(frame, "weapons", None)
    state.weapons = WeaponsState(present=weapons is not None)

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
