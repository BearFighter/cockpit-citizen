SC_QSS = r"""
QMainWindow, QWidget {
    background-color: #0a0f14;
    color: #cfe8f2;
    font-family: "Segoe UI";
    font-size: 10pt;
}
QGroupBox {
    border: 1px solid #1f4a5c;
    border-radius: 2px;
    margin-top: 10px;
    padding: 10px 8px 8px 8px;
    background-color: #0d151c;
    font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 6px;
    color: #6fe3ff;
    letter-spacing: 1px;
}
QLabel { color: #c9dbe4; background: transparent; }
QLineEdit, QSpinBox, QComboBox, QPlainTextEdit {
    background-color: #09131a;
    border: 1px solid #224454;
    border-radius: 2px;
    padding: 5px;
    color: #d8eef7;
    selection-background-color: #1a6a86;
}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus {
    border: 1px solid #54d7ff;
}
QPushButton {
    background-color: #10222c;
    border: 1px solid #2d6f86;
    border-radius: 2px;
    padding: 6px 12px;
    color: #8fe9ff;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #163444;
    border: 1px solid #54d7ff;
    color: #d7f8ff;
}
QPushButton:pressed { background-color: #0b2833; }
QPushButton:disabled { color: #5a6a72; border-color: #2a3a42; background-color: #0d161b; }
QSlider::groove:horizontal {
    border: 1px solid #1f3a46;
    height: 6px;
    background: #09161d;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background: #54d7ff;
    border: 1px solid #8fe9ff;
    width: 14px;
    margin: -5px 0;
    border-radius: 2px;
}
QSlider::sub-page:horizontal { background: #1a6a86; border-radius: 2px; }
QCheckBox { color: #bcd3dd; spacing: 8px; }
QCheckBox::indicator {
    width: 14px; height: 14px;
    border: 1px solid #3a6a7a; background: #081217;
}
QCheckBox::indicator:checked { background: #2bb8dd; border: 1px solid #7ee8ff; }
QScrollArea { border: none; background: #0a0f14; }
QScrollBar:vertical { background: #0b141a; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: #2a5f73; min-height: 20px; border-radius: 2px; }
QScrollBar::handle:vertical:hover { background: #54d7ff; }
QMessageBox { background-color: #0d151c; }
QToolTip { background: #10222c; color: #d8eef7; border: 1px solid #54d7ff; }
"""
