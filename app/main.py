from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

# Make vendored/generated proto packages importable (sc.game.telemetry.v1.*)
_BUNDLE_ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
_RUNTIME_ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
_ROOT = _BUNDLE_ROOT  # bundled/read-only resources
_VENDOR = _BUNDLE_ROOT / "vendor" / "sc-telemetry-proto"
if str(_VENDOR) not in sys.path:
    sys.path.insert(0, str(_VENDOR))

from PySide6 import QtCore, QtGui, QtWidgets

from core.ffb.backends.base import LogBackend
from core.ffb.backends.directinput_backend import DirectInputFfbBackend
from core.ffb.engine import FFBEngine
from core.state.model import TelemetryState
from core.telemetry.client import TelemetryClient, TelemetryConfig
from core.telemetry.diagnostics import DiagnosticRecorder
from core.profiles.store import save_profile, load_profile
from core.profiles.config import AppConfig, load_config, save_config
from core.input.devices import list_joysticks_winmm
from core.input.vjoy import VJoyDevice
from app.widgets.mfd_widget import ShipStatusWidget
from app.theme import SC_QSS

try:
    from core.web.server import TelemetryWebServer
except Exception:
    TelemetryWebServer = None  # optional dependency (aiohttp)

log = logging.getLogger(__name__)


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("COCKPIT CITIZEN // Star Citizen Sim Bridge")
        self.resize(980, 760)

        self.config_path = _RUNTIME_ROOT / "config.json"
        self.cfg: AppConfig = load_config(self.config_path)
        self.profiles_dir = _RUNTIME_ROOT / "profiles"
        self.profiles_dir.mkdir(parents=True, exist_ok=True)
        # seed bundled default profiles (first run / frozen exe)
        bundled_profiles = _BUNDLE_ROOT / "profiles"
        if bundled_profiles.exists():
            for src in bundled_profiles.glob("*.json"):
                dst = self.profiles_dir / src.name
                if not dst.exists():
                    try:
                        dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
                    except Exception:
                        pass

        self.state = TelemetryState()
        self.engine = FFBEngine()
        self.backend = LogBackend()
        self.backend.open()
        self.client: TelemetryClient | None = None
        self.recorder: DiagnosticRecorder | None = None
        self._last_context: str | None = None
        self.web_server = None
        if TelemetryWebServer is not None:
            try:
                self.web_server = TelemetryWebServer(host="0.0.0.0", port=8765, webui_dir=_BUNDLE_ROOT / "webui", layouts_dir=_RUNTIME_ROOT / "webui_layouts")
                self.web_server.start()
            except Exception as e:
                log.warning("Web server not started: %s", e)
                self.web_server = None

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        self.setCentralWidget(scroll)
        root = QtWidgets.QWidget()
        scroll.setWidget(root)
        layout = QtWidgets.QVBoxLayout(root)

        # Connection box
        conn = QtWidgets.QGroupBox("Star Citizen Telemetry (local gRPC)")
        form = QtWidgets.QFormLayout(conn)
        self.host_edit = QtWidgets.QLineEdit(self.cfg.host)
        self.port_edit = QtWidgets.QSpinBox()
        self.port_edit.setRange(1024, 65535)
        self.port_edit.setValue(int(self.cfg.port))
        self.pass_edit = QtWidgets.QLineEdit()
        self.pass_edit.setPlaceholderText("Telemetry passphrase (from in-game options)")
        self.pass_edit.setEchoMode(QtWidgets.QLineEdit.Password)
        self.stub_edit = QtWidgets.QLineEdit(self.cfg.stub_module)
        self.req_edit = QtWidgets.QLineEdit(self.cfg.request_module)
        form.addRow("Host", self.host_edit)
        form.addRow("Port", self.port_edit)
        form.addRow("Passphrase", self.pass_edit)
        form.addRow("gRPC stub module", self.stub_edit)
        form.addRow("Request module", self.req_edit)

        btn_row = QtWidgets.QHBoxLayout()
        self.connect_btn = QtWidgets.QPushButton("Connect")
        self.disconnect_btn = QtWidgets.QPushButton("Disconnect")
        self.disconnect_btn.setEnabled(False)
        self.devices_btn = QtWidgets.QPushButton("Detect devices")
        self.web_btn = QtWidgets.QPushButton("Open Web Dashboard")
        btn_row.addWidget(self.connect_btn)
        btn_row.addWidget(self.disconnect_btn)
        btn_row.addWidget(self.devices_btn)
        btn_row.addWidget(self.web_btn)
        form.addRow(btn_row)
        layout.addWidget(conn)

        # Status / live state
        live = QtWidgets.QGroupBox("Live state")
        live_form = QtWidgets.QFormLayout(live)
        self.status_label = QtWidgets.QLabel("Disconnected")
        self.context_label = QtWidgets.QLabel("-")
        self.ffb_label = QtWidgets.QLabel("-")
        self.vehicle_label = QtWidgets.QLabel("-")
        self.error_label = QtWidgets.QLabel("")
        self.error_label.setWordWrap(True)
        live_form.addRow("Status", self.status_label)
        live_form.addRow("Context", self.context_label)
        live_form.addRow("Vehicle", self.vehicle_label)
        live_form.addRow("Force feedback", self.ffb_label)
        live_form.addRow("Error", self.error_label)
        layout.addWidget(live)

        # Vehicle / MFD (non-FFB telemetry)
        mfd = QtWidgets.QGroupBox("Vehicle / MFD (telemetry)")
        mfd_layout = QtWidgets.QVBoxLayout(mfd)
        self.ship_status_widget = ShipStatusWidget()
        mfd_layout.addWidget(self.ship_status_widget)
        mfd_form = QtWidgets.QFormLayout()
        self.mfd_ship_label = QtWidgets.QLabel("-")
        self.mfd_health_label = QtWidgets.QLabel("-")
        self.mfd_shields_label = QtWidgets.QLabel("-")
        self.mfd_flight_label = QtWidgets.QLabel("-")
        self.mfd_power_label = QtWidgets.QLabel("-")
        self.mfd_weapons_label = QtWidgets.QLabel("-")
        self.mfd_ann_label = QtWidgets.QLabel("-")
        for lbl in (self.mfd_ship_label, self.mfd_health_label, self.mfd_shields_label, self.mfd_flight_label, self.mfd_power_label, self.mfd_weapons_label, self.mfd_ann_label):
            lbl.setWordWrap(True)
        mfd_form.addRow("Ship", self.mfd_ship_label)
        mfd_form.addRow("Health", self.mfd_health_label)
        mfd_form.addRow("Shields", self.mfd_shields_label)
        mfd_form.addRow("Flight", self.mfd_flight_label)
        mfd_form.addRow("Power", self.mfd_power_label)
        mfd_form.addRow("Weapons/CM", self.mfd_weapons_label)
        mfd_form.addRow("Annunciators", self.mfd_ann_label)
        mfd_layout.addLayout(mfd_form)
        layout.addWidget(mfd)

        # FFB tuning
        tuning = QtWidgets.QGroupBox("FFB tuning (MVP: G940 / SideWinder FF2)")
        tune = QtWidgets.QFormLayout(tuning)
        self.backend_combo = QtWidgets.QComboBox()
        self.backend_combo.addItems(["Debug (log only)", "DirectInput FFB (scaffold)"])
        self.master_slider = self._slider(0, 100, 100)
        self.gunfire_slider = self._slider(0, 200, 100)
        self.resistance_slider = self._slider(0, 200, 100)
        self.damper_slider = self._slider(0, 200, 100)
        self.shaker_slider = self._slider(0, 200, 100)
        tune.addRow("Backend", self.backend_combo)
        tune.addRow("Master gain", self.master_slider)
        tune.addRow("Gunfire vibration", self.gunfire_slider)
        tune.addRow("Resistance (atmospheric feel)", self.resistance_slider)
        tune.addRow("Damping", self.damper_slider)
        tune.addRow("Stick shaker", self.shaker_slider)
        self.backend_status = QtWidgets.QLabel(self.backend.status())
        self.backend_status.setWordWrap(True)
        tune.addRow("Backend status", self.backend_status)
        prof_row = QtWidgets.QHBoxLayout()
        self.save_profile_btn = QtWidgets.QPushButton("Save profile")
        self.load_profile_btn = QtWidgets.QPushButton("Load profile")
        prof_row.addWidget(self.save_profile_btn)
        prof_row.addWidget(self.load_profile_btn)
        tune.addRow("Profile", prof_row)
        layout.addWidget(tuning)

        # Diagnostics / telemetry dump
        diag = QtWidgets.QGroupBox("Diagnostics (info dump / what's usable)")
        diag_layout = QtWidgets.QVBoxLayout(diag)
        diag_row = QtWidgets.QHBoxLayout()
        self.record_check = QtWidgets.QCheckBox("Record JSONL telemetry dump while connected")
        self.record_check.setChecked(bool(self.cfg.auto_record_diagnostics))
        self.auto_profile_check = QtWidgets.QCheckBox("Auto-switch profile by context")
        self.auto_profile_check.setChecked(bool(self.cfg.auto_switch_profiles))
        self.open_logs_btn = QtWidgets.QPushButton("Open logs folder")
        self.diag_summary_label = QtWidgets.QLabel("Frames: 0 | Sections: - | Fields: 0")
        self.diag_summary_label.setWordWrap(True)
        diag_row.addWidget(self.record_check)
        diag_row.addWidget(self.auto_profile_check)
        diag_row.addWidget(self.open_logs_btn)
        diag_layout.addLayout(diag_row)
        diag_layout.addWidget(self.diag_summary_label)
        self.diag_text = QtWidgets.QPlainTextEdit()
        self.diag_text.setReadOnly(True)
        self.diag_text.setMaximumBlockCount(2000)
        self.diag_text.setPlaceholderText("Live telemetry field paths / JSON summary will appear here when connected...")
        diag_layout.addWidget(self.diag_text)
        layout.addWidget(diag)

        layout.addStretch(1)

        self.connect_btn.clicked.connect(self.connect_telemetry)
        self.disconnect_btn.clicked.connect(self.disconnect_telemetry)
        self.backend_combo.currentIndexChanged.connect(self._change_backend)
        self.open_logs_btn.clicked.connect(self._open_logs)
        self.save_profile_btn.clicked.connect(self._save_profile)
        self.load_profile_btn.clicked.connect(self._load_profile)
        self.devices_btn.clicked.connect(self._show_devices)
        self.web_btn.clicked.connect(self._open_web_dashboard)
        for s in (self.master_slider, self.gunfire_slider, self.resistance_slider, self.damper_slider, self.shaker_slider):
            s.valueChanged.connect(self._sync_engine)

        self._sync_engine()

        # UI refresh timer (thread-safe via queued signal would be better; MVP uses timer + last state)
        self._latest_state: TelemetryState | None = None
        self._state_lock = QtCore.QMutex()
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self._refresh)
        self.timer.start(100)

    def _slider(self, lo: int, hi: int, val: int) -> QtWidgets.QSlider:
        s = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        s.setRange(lo, hi)
        s.setValue(val)
        return s

    def _sync_engine(self) -> None:
        self.engine.master_gain = self.master_slider.value() / 100.0
        self.engine.gunfire_gain = self.gunfire_slider.value() / 100.0
        self.engine.resistance_gain = self.resistance_slider.value() / 100.0
        self.engine.damper_gain = self.damper_slider.value() / 100.0
        self.engine.stick_shaker_gain = self.shaker_slider.value() / 100.0

    def _change_backend(self) -> None:
        try:
            self.backend.close()
        except Exception:
            pass
        if self.backend_combo.currentIndex() == 1:
            self.backend = DirectInputFfbBackend()
        else:
            self.backend = LogBackend()
        self.backend.open()
        self.backend_status.setText(self.backend.status())

    def _save_profile(self) -> None:
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Save profile", str(self.profiles_dir), "JSON (*.json)")
        if not path:
            return
        save_profile(path, self.engine, name=Path(path).stem)
        self.status_label.setText(f"Saved profile: {path}")

    def _load_profile(self) -> None:
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Load profile", str(self.profiles_dir), "JSON (*.json)")
        if not path:
            return
        load_profile(path, self.engine)
        # reflect in sliders
        self.master_slider.setValue(int(self.engine.master_gain * 100))
        self.gunfire_slider.setValue(int(self.engine.gunfire_gain * 100))
        self.resistance_slider.setValue(int(self.engine.resistance_gain * 100))
        self.damper_slider.setValue(int(self.engine.damper_gain * 100))
        self.shaker_slider.setValue(int(self.engine.stick_shaker_gain * 100))
        self.status_label.setText(f"Loaded profile: {path}")

    def _open_logs(self) -> None:
        logs = _RUNTIME_ROOT / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(str(logs)))

    def _show_devices(self) -> None:
        lines = []
        try:
            joys = list_joysticks_winmm()
            if joys:
                lines.append("Detected joysticks (winmm):")
                for j in joys:
                    lines.append(f"  [{j.index}] {j.name}  axes={j.axes} buttons={j.buttons}")
            else:
                lines.append("No joysticks detected via winmm.")
        except Exception as e:
            lines.append(f"Joystick enumeration error: {e}")

        try:
            vj = VJoyDevice(1)
            st = vj.load()
            lines.append("")
            lines.append(f"vJoy: available={st.available} enabled={st.enabled} version={st.version} error={st.error}")
        except Exception as e:
            lines.append(f"vJoy check error: {e}")

        QtWidgets.QMessageBox.information(self, "Devices", "\n".join(lines))

    def _open_web_dashboard(self) -> None:
        QtGui.QDesktopServices.openUrl(QtCore.QUrl("http://localhost:8765/"))

    def connect_telemetry(self) -> None:
        self._sync_config_from_ui()
        save_config(self.config_path, self.cfg)
        cfg = TelemetryConfig(
            host=self.cfg.host,
            port=int(self.cfg.port),
            passphrase=self.pass_edit.text(),
            stub_module=self.cfg.stub_module,
            request_module=self.cfg.request_module,
        )
        self.recorder = DiagnosticRecorder(out_dir=_RUNTIME_ROOT / "logs") if self.record_check.isChecked() else None
        self.client = TelemetryClient(cfg, on_state=self._on_state, recorder=self.recorder)
        self.client.start()
        self.connect_btn.setEnabled(False)
        self.disconnect_btn.setEnabled(True)
        self.status_label.setText("Connecting...")

    def disconnect_telemetry(self) -> None:
        if self.client:
            self.client.stop()
        if self.recorder:
            try:
                self.recorder.close()
            except Exception:
                pass
        self.connect_btn.setEnabled(True)
        self.disconnect_btn.setEnabled(False)
        self.status_label.setText("Disconnected")

    def _on_state(self, state: TelemetryState) -> None:
        # Called from telemetry thread; store for UI timer.
        self._state_lock.lock()
        self._latest_state = state
        self._state_lock.unlock()

    def _refresh(self) -> None:
        self._state_lock.lock()
        state = self._latest_state
        self._latest_state = None
        self._state_lock.unlock()
        if state is None:
            # Still refresh diagnostics summary occasionally
            self._refresh_diagnostics()
            return
        self.state = state
        self.status_label.setText(state.status)
        self.context_label.setText(state.context.value)
        v = state.vehicle
        vtxt = f"present={v.present}"
        if v.g_meter is not None:
            vtxt += f"  g={v.g_meter:.2f}"
        if v.speed_mps is not None:
            vtxt += f"  speed={v.speed_mps:.1f} m/s"
        self.vehicle_label.setText(vtxt)

        # MFD
        ship = v.vehicle_name or "-"
        if v.class_name:
            ship += f" ({v.class_name})"
        if v.vehicle_type:
            ship += f" [{v.vehicle_type}]"
        self.mfd_ship_label.setText(ship)
        health = "-" if v.health is None else f"{v.health*100:.0f}% ({v.health:.3f})"
        self.mfd_health_label.setText(health)
        if v.shields.present:
            faces = ", ".join(f"{f*100:.0f}%" for f in v.shields.faces) if v.shields.faces else "-"
            lvl = "-" if v.shields.level is None else f"{v.shields.level*100:.0f}%"
            self.mfd_shields_label.setText(f"level={lvl} faces=[{faces}]")
        else:
            self.mfd_shields_label.setText("-")
        fl = v.flight
        parts = []
        if v.speed_mps is not None: parts.append(f"spd={v.speed_mps:.1f}m/s")
        if fl.atmospheric_density is not None: parts.append(f"atmo={fl.atmospheric_density:.2f}")
        if fl.radar_altitude is not None: parts.append(f"rAlt={fl.radar_altitude:.0f}")
        if fl.heading_deg is not None: parts.append(f"hdg={fl.heading_deg:.0f}")
        if fl.vertical_speed_mps is not None: parts.append(f"vs={fl.vertical_speed_mps:.1f}")
        if fl.boost_ratio is not None: parts.append(f"boost={fl.boost_ratio*100:.0f}%")
        if fl.hydrogen_fuel is not None: parts.append(f"H={fl.hydrogen_fuel*100:.0f}%")
        if fl.quantum_fuel is not None: parts.append(f"Q={fl.quantum_fuel*100:.0f}%")
        if fl.gear_deployed is not None: parts.append(f"gear={'down' if fl.gear_deployed else 'up'}")
        if fl.is_landed is not None: parts.append(f"landed={fl.is_landed}")
        self.mfd_flight_label.setText("  ".join(parts) if parts else "-")
        p = v.power
        if p.present:
            def onoff(x): return "-" if x is None else ("ON" if x else "OFF")
            self.mfd_power_label.setText(
                f"pwr={onoff(p.powerplants)} eng={onoff(p.engines)} shldGen={onoff(p.shield_generators)} "
                f"shldEmit={onoff(p.shield_emitters)} cool={onoff(p.coolers)} sens={onoff(p.sensors)} "
                f"life={onoff(p.life_support)} wpn={onoff(p.weapons)}"
            )
        else:
            self.mfd_power_label.setText("-")
        w = state.weapons
        if w.present:
            ready = sum(1 for x in w.weapons if x.ready_to_fire)
            powered = sum(1 for x in w.weapons if x.is_powered)
            names = ", ".join(x.name.split("_",1)[0] for x in w.weapons[:4]) if w.weapons else "-"
            self.mfd_weapons_label.setText(
                f"weapons={len(w.weapons)} powered={powered} ready={ready} decoys={w.decoy_count} noise={w.noise_count} "
                f"gimbals_locked={w.gimbals_locked} [{names}]"
            )
        else:
            self.mfd_weapons_label.setText("-")
        ann = v.annunciators or {}
        if ann:
            active = [k.upper() for k,val in ann.items() if val]
            self.mfd_ann_label.setText(" ".join(active) if active else "CLEAR")
        else:
            self.mfd_ann_label.setText("-")
        self.ship_status_widget.set_state(state)
        ff = state.force_feedback
        self.ffb_label.setText(
            f"present={ff.present} gunfire={ff.gunfire:.2f} shaker={ff.stick_shaker:.2f} "
            f"angX(r={ff.angular_x.resistance:.2f},d={ff.angular_x.damping:.2f}) "
            f"angY(r={ff.angular_y.resistance:.2f},d={ff.angular_y.damping:.2f})"
        )
        self.error_label.setText(state.error or "")

        # Apply FFB
        cmd = self.engine.update(state)
        try:
            self.backend.apply(cmd)
            self.backend_status.setText(self.backend.status())
        except Exception as e:
            self.backend_status.setText(f"Backend error: {e}")

        self._maybe_auto_switch_profile(state)
        if self.web_server is not None:
            try:
                self.web_server.publish_state(state)
            except Exception:
                pass
        self._refresh_diagnostics()

    def _maybe_auto_switch_profile(self, state: TelemetryState) -> None:
        if not self.auto_profile_check.isChecked():
            return
        ctx = state.context.value
        if not ctx or ctx == self._last_context:
            return
        self._last_context = ctx
        profiles_dir = self.profiles_dir
        # Convention: context_<context>.json
        candidate = profiles_dir / f"context_{ctx}.json"
        if candidate.exists():
            try:
                load_profile(candidate, self.engine)
                self.master_slider.setValue(int(self.engine.master_gain * 100))
                self.gunfire_slider.setValue(int(self.engine.gunfire_gain * 100))
                self.resistance_slider.setValue(int(self.engine.resistance_gain * 100))
                self.damper_slider.setValue(int(self.engine.damper_gain * 100))
                self.shaker_slider.setValue(int(self.engine.stick_shaker_gain * 100))
                self.status_label.setText(f"{state.status} (profile: {candidate.name})")
            except Exception as e:
                self.error_label.setText(f"Profile switch failed: {e}")

    def _refresh_diagnostics(self) -> None:
        rec = self.recorder
        if rec is None:
            return
        snap = rec.snapshot()
        sections = ", ".join(snap.get("sections_seen", [])) or "-"
        interesting = [f for f in snap.get("fields_seen", []) if any(k in f.lower() for k in (
            "health", "damage", "shield", "hull", "armor", "part", "component", "temperature", "fuel", "power", "ammo", "missile"
        ))]
        interest_txt = f" | Interesting: {len(interesting)} fields" if interesting else ""
        self.diag_summary_label.setText(
            f"Frames: {snap.get('frames_seen', 0)} | Sections: {sections} | "
            f"Unique fields seen: {snap.get('fields_seen_count', 0)}{interest_txt} | Log: {snap.get('jsonl_path', '')}"
        )
        # Show latest frame summary (field paths + trimmed JSON)
        if rec.last_dict is not None and (rec.frames_seen % 10 == 0 or not hasattr(self, "_last_diag_frames")):
            self._last_diag_frames = rec.frames_seen
            paths = []
            if rec.last_summary:
                paths = rec.last_summary.field_paths
            header = "PRESENT FIELD PATHS (this frame):\n" + "\n".join(paths[:400])
            if len(paths) > 400:
                header += f"\n... ({len(paths) - 400} more)"
            # Also show full seen-fields list occasionally (useful for discovery)
            if rec.frames_seen % 100 == 0 or not hasattr(self, "_seen_dumped"):
                self._seen_dumped = True
                seen = snap.get("fields_seen", [])
                interesting = [f for f in seen if any(k in f.lower() for k in (
                    "health", "damage", "shield", "hull", "armor", "part", "component", "temperature", "fuel", "power", "ammo", "missile", "engine", "thruster"
                ))]
                if interesting:
                    header += "\n\nINTERESTING FIELDS (health/damage/shields/parts/etc):\n" + "\n".join(interesting)
                header += "\n\nALL FIELDS SEEN SO FAR:\n" + "\n".join(seen[:800])
                if len(seen) > 800:
                    header += f"\n... ({len(seen)-800} more)"
            body = json.dumps(rec.last_dict, ensure_ascii=False, indent=2)
            if len(body) > 10000:
                body = body[:10000] + "\n... (trimmed; full frame in JSONL log)"
            self.diag_text.setPlainText(header + "\n\nLATEST FRAME (JSON):\n" + body)

    def _sync_config_from_ui(self) -> None:
        self.cfg.host = self.host_edit.text().strip() or "127.0.0.1"
        self.cfg.port = int(self.port_edit.value())
        self.cfg.stub_module = self.stub_edit.text().strip() or self.cfg.stub_module
        self.cfg.request_module = self.req_edit.text().strip() or self.cfg.request_module
        self.cfg.auto_record_diagnostics = self.record_check.isChecked()
        self.cfg.auto_switch_profiles = self.auto_profile_check.isChecked()

    def closeEvent(self, event) -> None:  # noqa: N802
        try:
            self._sync_config_from_ui()
            save_config(self.config_path, self.cfg)
        except Exception:
            pass
        try:
            if self.client:
                self.client.stop()
            if self.recorder:
                self.recorder.close()
            if self.web_server:
                self.web_server.stop()
            self.backend.close()
        finally:
            super().closeEvent(event)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    app = QtWidgets.QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(SC_QSS)
    w = MainWindow()
    w.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
