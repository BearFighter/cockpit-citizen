from __future__ import annotations

from PySide6 import QtCore, QtGui, QtWidgets

from core.state.model import TelemetryState


class ShipStatusWidget(QtWidgets.QWidget):
    """Simple ship status visual (MFD-style): hull, shields, power/fuel summary.

    This is a data display, not a game mechanic. It renders telemetry we receive.
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.state = TelemetryState()
        self.setMinimumHeight(160)

    def set_state(self, state: TelemetryState) -> None:
        self.state = state
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        rect = self.rect().adjusted(8, 8, -8, -8)
        p.fillRect(self.rect(), QtGui.QColor(20, 24, 28))
        p.setPen(QtGui.QColor(90, 100, 110))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))

        v = self.state.vehicle
        x = rect.left()
        y = rect.top()
        w = rect.width()

        # Title
        p.setPen(QtGui.QColor(220, 230, 240))
        font = p.font()
        font.setPointSize(10)
        font.setBold(True)
        p.setFont(font)
        name = v.vehicle_name or "No vehicle"
        p.drawText(x, y + 14, name)

        font.setBold(False)
        font.setPointSize(9)
        p.setFont(font)
        p.setPen(QtGui.QColor(160, 170, 180))
        ctx = self.state.context.value
        p.drawText(x, y + 30, f"Context: {ctx}   Type: {v.vehicle_type or '-'}")

        # Health bar
        y0 = y + 45
        self._bar(p, x, y0, w, 18, "HULL", v.health, QtGui.QColor(80, 200, 120), QtGui.QColor(200, 80, 80))

        # Shield bar(s)
        y1 = y0 + 28
        if v.shields.present:
            self._bar(p, x, y1, w, 18, "SHIELD", v.shields.level, QtGui.QColor(80, 160, 255), QtGui.QColor(60, 60, 80))
            # Faces
            y2 = y1 + 26
            faces = v.shields.faces or []
            if faces:
                labels = ["F", "B", "L", "R"] if len(faces) == 4 else [str(i+1) for i in range(len(faces))]
                gap = 6
                bw = int((w - gap * (len(faces) - 1)) / max(1, len(faces)))
                for i, fv in enumerate(faces):
                    lab = labels[i] if i < len(labels) else str(i+1)
                    self._bar(p, x + i * (bw + gap), y2, bw, 16, lab, fv, QtGui.QColor(90, 180, 255), QtGui.QColor(50, 60, 75), small=True)
                y2 += 24
            else:
                y2 += 4
        else:
            p.setPen(QtGui.QColor(140, 140, 140))
            p.drawText(x, y1 + 14, "Shields: -")
            y2 = y1 + 26

        # Fuel / boost / atmo
        fl = v.flight
        info = []
        if fl.hydrogen_fuel is not None: info.append(f"H2 {fl.hydrogen_fuel*100:.0f}%")
        if fl.quantum_fuel is not None: info.append(f"QT {fl.quantum_fuel*100:.0f}%")
        if fl.boost_ratio is not None: info.append(f"Boost {fl.boost_ratio*100:.0f}%")
        if fl.atmospheric_density is not None: info.append(f"Atmo {fl.atmospheric_density:.2f}")
        if v.speed_mps is not None: info.append(f"{v.speed_mps:.0f} m/s")
        if v.g_meter is not None: info.append(f"G {v.g_meter:.2f}")
        p.setPen(QtGui.QColor(190, 200, 210))
        p.drawText(x, y2 + 16, "   ".join(info) if info else "No flight data")

    def _bar(self, p: QtGui.QPainter, x: int, y: int, w: int, h: int, label: str, value, fg: QtGui.QColor, bg: QtGui.QColor, small: bool = False) -> None:
        p.setPen(QtCore.Qt.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(x, y, w, h, 3, 3)
        if value is not None:
            vv = max(0.0, min(1.0, float(value)))
            p.setBrush(fg)
            p.drawRoundedRect(x, y, int(w * vv), h, 3, 3)
            txt = f"{label} {vv*100:.0f}%"
        else:
            txt = f"{label} -"
        p.setPen(QtGui.QColor(15, 15, 15) if value is not None and value > 0.45 else QtGui.QColor(230, 230, 230))
        font = p.font()
        font.setPointSize(7 if small else 8)
        font.setBold(True)
        p.setFont(font)
        p.drawText(x + 6, y + h - 4, txt)
