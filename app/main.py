from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

# Make vendored/generated proto packages importable (sc.game.telemetry.v1.*)
_ROOT = Path(__file__).resolve().parents[1]
_VENDOR = _ROOT / "vendor" / "sc-telemetry-proto"
if str(_VENDOR) not in sys.path:
    sys.path.insert(0, str(_VENDOR))

from PySide6 import QtCore, QtGui, QtWidgets

from core.ffb.backends.base import LogBackend
from core.ffb.backends.directinput_backend import DirectInputFfbBackend
from core.ffb.engine import FFBEngine
from core.state.model import TelemetryState
from core.telemetry.client import TelemetryClient, TelemetryConfig
from core.telemetry.diagnostics import DiagnosticRecorder

log = logging.getLogger(__name__)


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Cockpit Citizen (MVP scaffold)")
        self.resize(900, 640)

        self.state = TelemetryState()
        self.engine = FFBEngine()
        self.backend = LogBackend()
        self.backend.open()
        self.client: TelemetryClient | None = None
        self.recorder: DiagnosticRecorder | None = None

        root = QtWidgets.QWidget()
        self.setCentralWidget(root)
        layout = QtWidgets.QVBoxLayout(root)

        # Connection box
        conn = QtWidgets.QGroupBox("Star Citizen Telemetry (local gRPC)")
        form = QtWidgets.QFormLayout(conn)
        self.host_edit = QtWidgets.QLineEdit("127.0.0.1")
        self.port_edit = QtWidgets.QSpinBox()
        self.port_edit.setRange(1024, 65535)
        self.port_edit.setValue(2942)
        self.pass_edit = QtWidgets.QLineEdit()
        self.pass_edit.setPlaceholderText("Telemetry passphrase (from in-game options)")
        self.pass_edit.setEchoMode(QtWidgets.QLineEdit.Password)
        self.stub_edit = QtWidgets.QLineEdit("sc.game.telemetry.v1.api_pb2_grpc")
        self.req_edit = QtWidgets.QLineEdit("sc.game.telemetry.v1.api_pb2")
        form.addRow("Host", self.host_edit)
        form.addRow("Port", self.port_edit)
        form.addRow("Passphrase", self.pass_edit)
        form.addRow("gRPC stub module", self.stub_edit)
        form.addRow("Request module", self.req_edit)

        btn_row = QtWidgets.QHBoxLayout()
        self.connect_btn = QtWidgets.QPushButton("Connect")
        self.disconnect_btn = QtWidgets.QPushButton("Disconnect")
        self.disconnect_btn.setEnabled(False)
        btn_row.addWidget(self.connect_btn)
        btn_row.addWidget(self.disconnect_btn)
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
        layout.addWidget(tuning)

        # Diagnostics / telemetry dump
        diag = QtWidgets.QGroupBox("Diagnostics (info dump / what's usable)")
        diag_layout = QtWidgets.QVBoxLayout(diag)
        diag_row = QtWidgets.QHBoxLayout()
        self.record_check = QtWidgets.QCheckBox("Record JSONL telemetry dump while connected")
        self.record_check.setChecked(True)
        self.open_logs_btn = QtWidgets.QPushButton("Open logs folder")
        self.diag_summary_label = QtWidgets.QLabel("Frames: 0 | Sections: - | Fields: 0")
        self.diag_summary_label.setWordWrap(True)
        diag_row.addWidget(self.record_check)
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

    def _open_logs(self) -> None:
        logs = _ROOT / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(str(logs)))

    def connect_telemetry(self) -> None:
        cfg = TelemetryConfig(
            host=self.host_edit.text().strip() or "127.0.0.1",
            port=int(self.port_edit.value()),
            passphrase=self.pass_edit.text(),
            stub_module=self.stub_edit.text().strip() or "sc.game.telemetry.v1.api_pb2_grpc",
            request_module=self.req_edit.text().strip() or "sc.game.telemetry.v1.api_pb2",
        )
        self.recorder = DiagnosticRecorder(out_dir=_ROOT / "logs") if self.record_check.isChecked() else None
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

        self._refresh_diagnostics()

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

    def closeEvent(self, event) -> None:  # noqa: N802
        try:
            if self.client:
                self.client.stop()
            self.backend.close()
        finally:
            super().closeEvent(event)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    app = QtWidgets.QApplication(sys.argv)
    w = MainWindow()
    w.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
