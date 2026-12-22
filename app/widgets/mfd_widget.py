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
        self.setMinimumHeight(170)

    def set_state(self, state: TelemetryState) -> None:
        self.state = state
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        rect = self.rect().adjusted(8, 8, -8, -8)
        p.fillRect(self.rect(), QtGui.QColor(7, 14, 20))
        p.setPen(QtGui.QColor(40, 90, 110))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        # corner accents
        accent = QtGui.QColor(84, 215, 255)
        p.setPen(accent)
        for (x0,y0,dx,dy) in [(0,0,18,0),(0,0,0,18),(self.width()-1,0,-18,0),(self.width()-1,0,0,18),(0,self.height()-1,18,0),(0,self.height()-1,0,-18),(self.width()-1,self.height()-1,-18,0),(self.width()-1,self.height()-1,0,-18)]:
            p.drawLine(x0,y0,x0+dx,y0+dy)

        v = self.state.vehicle
        x = rect.left()
        y = rect.top()
        w = rect.width()

        p.setPen(QtGui.QColor(120, 235, 255))
        font = p.font()
        font.setPointSize(10)
        font.setBold(True)
        p.setFont(font)
        name = (v.vehicle_name or "NO VEHICLE").upper()
        p.drawText(x, y + 14, name)

        font.setBold(False)
        font.setPointSize(8)
        p.setFont(font)
        p.setPen(QtGui.QColor(120, 160, 175))
        ctx = self.state.context.value.upper()
        p.drawText(x, y + 30, f"STATUS // {ctx}   TYPE // {(v.vehicle_type or '-')}")

        y0 = y + 45
        self._bar(p, x, y0, w, 18, "HULL", v.health, QtGui.QColor(70, 220, 150), QtGui.QColor(120, 50, 55))

        y1 = y0 + 28
        if v.shields.present:
            self._bar(p, x, y1, w, 18, "SHIELD", v.shields.level, QtGui.QColor(84, 215, 255), QtGui.QColor(25, 45, 60))
            y2 = y1 + 26
            faces = v.shields.faces or []
            if faces:
                labels = ["FWD", "AFT", "L", "R"] if len(faces) == 4 else [str(i+1) for i in range(len(faces))]
                gap = 6
                bw = int((w - gap * (len(faces) - 1)) / max(1, len(faces)))
                for i, fv in enumerate(faces):
                    lab = labels[i] if i < len(labels) else str(i+1)
                    self._bar(p, x + i * (bw + gap), y2, bw, 16, lab, fv, QtGui.QColor(80, 190, 255), QtGui.QColor(20, 40, 55), small=True)
                y2 += 24
            else:
                y2 += 4
        else:
            p.setPen(QtGui.QColor(110, 130, 140))
            p.drawText(x, y1 + 14, "SHIELDS // NO DATA")
            y2 = y1 + 26

        fl = v.flight
        info = []
        if fl.hydrogen_fuel is not None: info.append(f"H2 {fl.hydrogen_fuel*100:.0f}%")
        if fl.quantum_fuel is not None: info.append(f"QT {fl.quantum_fuel*100:.0f}%")
        if fl.boost_ratio is not None: info.append(f"BST {fl.boost_ratio*100:.0f}%")
        if fl.atmospheric_density is not None: info.append(f"ATMO {fl.atmospheric_density:.2f}")
        if v.speed_mps is not None: info.append(f"{v.speed_mps:.0f} M/S")
        if v.g_meter is not None: info.append(f"{v.g_meter:.2f}G")
        p.setPen(QtGui.QColor(150, 210, 225))
        p.drawText(x, y2 + 16, "   ".join(info) if info else "NO FLIGHT DATA")

    def _bar(self, p: QtGui.QPainter, x: int, y: int, w: int, h: int, label: str, value, fg: QtGui.QColor, bg: QtGui.QColor, small: bool = False) -> None:
        p.setPen(QtCore.Qt.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(x, y, w, h, 2, 2)
        if value is not None:
            vv = max(0.0, min(1.0, float(value)))
            p.setBrush(fg)
            p.drawRoundedRect(x, y, int(w * vv), h, 2, 2)
            txt = f"{label} {vv*100:.0f}%"
        else:
            txt = f"{label} --"
        p.setPen(QtGui.QColor(10, 18, 22) if value is not None and value > 0.45 else QtGui.QColor(210, 235, 245))
        font = p.font()
        font.setPointSize(7 if small else 8)
        font.setBold(True)
        p.setFont(font)
        p.drawText(x + 6, y + h - 4, txt)
