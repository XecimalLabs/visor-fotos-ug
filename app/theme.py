"""
Tema visual Windows 11 Fluent Design para Fotos.
Incluye hojas de estilo QSS, paleta de colores y hook de barra de título oscura DWM.
"""

import sys
import ctypes
from ctypes import c_int, byref, sizeof

DARK_STYLESHEET = """
/* Ventana principal y contenedores base */
QMainWindow, QDialog, QWidget#centralWidget {
    background-color: #202020;
    color: #ffffff;
    font-family: "Segoe UI Variable Text", "Segoe UI", system-ui, -apple-system, sans-serif;
    font-size: 13px;
}

QWidget {
    outline: none;
}

/* Barras de herramientas estilo Windows 11 Fluent */
QToolBar, QWidget#topBar, QWidget#bottomBar, QWidget#editorHeader {
    background-color: #2b2b2b;
    border: 1px solid rgba(255, 255, 255, 0.07);
    border-radius: 8px;
    padding: 4px;
}

/* Botones estilo Windows 11 Fluent */
QPushButton, QToolButton {
    background-color: transparent;
    color: #ffffff;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 6px 12px;
    font-weight: 500;
}

QPushButton:hover, QToolButton:hover {
    background-color: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.08);
}

QPushButton:pressed, QToolButton:pressed {
    background-color: rgba(255, 255, 255, 0.04);
}

QPushButton:disabled, QToolButton:disabled {
    color: #666666;
    background-color: transparent;
}

/* Botón primario (Acento Windows 11) */
QPushButton#primaryButton {
    background-color: #0078d4;
    color: #ffffff;
    border: 1px solid #1084d9;
    font-weight: 600;
}

QPushButton#primaryButton:hover {
    background-color: #1084d9;
}

QPushButton#primaryButton:pressed {
    background-color: #006cbe;
}

/* Botones de alternancia / seleccionados */
QPushButton:checked, QToolButton:checked {
    background-color: rgba(96, 205, 255, 0.15);
    border: 1px solid rgba(96, 205, 255, 0.4);
    color: #60cdff;
}

/* Sliders modernos estilo Windows 11 */
QSlider::groove:horizontal {
    height: 4px;
    background: #444444;
    border-radius: 2px;
}

QSlider::sub-page:horizontal {
    background: #60cdff;
    border-radius: 2px;
}

QSlider::handle:horizontal {
    background: #60cdff;
    border: 2px solid #202020;
    width: 16px;
    height: 16px;
    margin: -6px 0;
    border-radius: 8px;
}

QSlider::handle:horizontal:hover {
    background: #ffffff;
    border: 2px solid #60cdff;
    transform: scale(1.1);
}

QSlider::handle:horizontal:disabled {
    background: #555555;
    border: 2px solid #202020;
}

/* Entradas de texto */
QLineEdit {
    background-color: #2b2b2b;
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-bottom: 2px solid rgba(255, 255, 255, 0.3);
    border-radius: 5px;
    padding: 6px 10px;
    selection-background-color: #0078d4;
}

QLineEdit:focus {
    border-bottom: 2px solid #60cdff;
    background-color: #323232;
}

/* ComboBox */
QComboBox {
    background-color: #2b2b2b;
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 6px;
    padding: 5px 12px;
    min-height: 22px;
}

QComboBox:hover {
    background-color: #333333;
}

QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 25px;
    border-left: none;
}

QComboBox QAbstractItemView {
    background-color: #2d2d2d;
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.15);
    border-radius: 6px;
    selection-background-color: #0078d4;
    padding: 4px;
}

/* Pestañas (Tabs) estilo Windows 11 */
QTabWidget::pane {
    border: none;
    background-color: transparent;
}

QTabBar::tab {
    background-color: transparent;
    color: #9d9d9d;
    padding: 8px 16px;
    margin-right: 4px;
    font-weight: 500;
    border-bottom: 2px solid transparent;
}

QTabBar::tab:hover {
    color: #ffffff;
    background-color: rgba(255, 255, 255, 0.04);
    border-radius: 4px 4px 0 0;
}

QTabBar::tab:selected {
    color: #ffffff;
    border-bottom: 2px solid #60cdff;
    font-weight: 600;
}

/* Barras de desplazamiento estilizadas */
QScrollBar:vertical {
    border: none;
    background: transparent;
    width: 8px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background: rgba(255, 255, 255, 0.2);
    min-height: 25px;
    border-radius: 4px;
}

QScrollBar::handle:vertical:hover {
    background: rgba(255, 255, 255, 0.4);
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    border: none;
    background: transparent;
    height: 8px;
    margin: 0;
}

QScrollBar::handle:horizontal {
    background: rgba(255, 255, 255, 0.2);
    min-width: 25px;
    border-radius: 4px;
}

QScrollBar::handle:horizontal:hover {
    background: rgba(255, 255, 255, 0.4);
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}

/* Tooltips */
QToolTip {
    background-color: #2b2b2b;
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.15);
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 12px;
}

/* Paneles laterales / Cards */
QFrame#sidePanel, QFrame#cardFrame {
    background-color: #262626;
    border-left: 1px solid rgba(255, 255, 255, 0.08);
}

/* Etiquetas informativas */
QLabel {
    color: #ffffff;
    background: transparent;
}

QLabel#secondaryLabel {
    color: #9d9d9d;
    font-size: 12px;
    background: transparent;
}

QLabel#titleLabel {
    color: #ffffff;
    font-size: 15px;
    font-weight: 600;
    background: transparent;
}

/* Menús contextuales */
QMenu {
    background-color: #2c2c2c;
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 8px;
    padding: 4px;
}

QMenu::item {
    padding: 6px 24px 6px 12px;
    border-radius: 4px;
}

QMenu::item:selected {
    background-color: rgba(255, 255, 255, 0.08);
}

QMenu::separator {
    height: 1px;
    background: rgba(255, 255, 255, 0.1);
    margin: 4px 8px;
}
"""

LIGHT_STYLESHEET = """
/* Ventana principal y contenedores base - Tema Claro */
QMainWindow, QDialog, QWidget#centralWidget {
    background-color: #f3f3f3;
    color: #1a1a1a;
    font-family: "Segoe UI Variable Text", "Segoe UI", system-ui, -apple-system, sans-serif;
    font-size: 13px;
}

QWidget {
    outline: none;
}

/* Barras de herramientas estilo Windows 11 Fluent */
QToolBar, QWidget#topBar, QWidget#bottomBar, QWidget#editorHeader {
    background-color: #ffffff;
    border: 1px solid rgba(0, 0, 0, 0.08);
    border-radius: 8px;
    padding: 4px;
}

/* Botones estilo Windows 11 Fluent */
QPushButton, QToolButton {
    background-color: transparent;
    color: #1a1a1a;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 6px 12px;
    font-weight: 500;
}

QPushButton:hover, QToolButton:hover {
    background-color: rgba(0, 0, 0, 0.05);
    border: 1px solid rgba(0, 0, 0, 0.08);
}

QPushButton:pressed, QToolButton:pressed {
    background-color: rgba(0, 0, 0, 0.08);
}

QPushButton:disabled, QToolButton:disabled {
    color: #a0a0a0;
    background-color: transparent;
}

/* Botón primario (Acento Windows 11) */
QPushButton#primaryButton {
    background-color: #0078d4;
    color: #ffffff;
    border: 1px solid #006cbe;
    font-weight: 600;
}

QPushButton#primaryButton:hover {
    background-color: #1084d9;
}

QPushButton#primaryButton:pressed {
    background-color: #0060a8;
}

/* Botones de alternancia / seleccionados */
QPushButton:checked, QToolButton:checked {
    background-color: rgba(0, 120, 212, 0.12);
    border: 1px solid rgba(0, 120, 212, 0.4);
    color: #0078d4;
}

/* Sliders modernos estilo Windows 11 */
QSlider::groove:horizontal {
    height: 4px;
    background: #d8d8d8;
    border-radius: 2px;
}

QSlider::sub-page:horizontal {
    background: #0078d4;
    border-radius: 2px;
}

QSlider::handle:horizontal {
    background: #0078d4;
    border: 2px solid #ffffff;
    width: 16px;
    height: 16px;
    margin: -6px 0;
    border-radius: 8px;
}

QSlider::handle:horizontal:hover {
    background: #005a9e;
    transform: scale(1.1);
}

QSlider::handle:horizontal:disabled {
    background: #cccccc;
    border: 2px solid #ffffff;
}

/* Entradas de texto */
QLineEdit {
    background-color: #ffffff;
    color: #1a1a1a;
    border: 1px solid rgba(0, 0, 0, 0.15);
    border-bottom: 2px solid rgba(0, 0, 0, 0.3);
    border-radius: 5px;
    padding: 6px 10px;
    selection-background-color: #0078d4;
}

QLineEdit:focus {
    border-bottom: 2px solid #0078d4;
    background-color: #ffffff;
}

/* ComboBox */
QComboBox {
    background-color: #ffffff;
    color: #1a1a1a;
    border: 1px solid rgba(0, 0, 0, 0.15);
    border-radius: 6px;
    padding: 5px 12px;
    min-height: 22px;
}

QComboBox:hover {
    background-color: #f7f7f7;
}

QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 25px;
    border-left: none;
}

QComboBox QAbstractItemView {
    background-color: #ffffff;
    color: #1a1a1a;
    border: 1px solid rgba(0, 0, 0, 0.12);
    border-radius: 6px;
    selection-background-color: rgba(0, 120, 212, 0.12);
    selection-color: #0078d4;
    padding: 4px;
}

/* Pestañas Fluent */
QTabWidget::pane {
    border: none;
    background: transparent;
}

QTabBar::tab {
    background-color: transparent;
    color: #5c5c5c;
    padding: 8px 16px;
    border-bottom: 2px solid transparent;
    font-weight: 500;
}

QTabBar::tab:hover {
    color: #1a1a1a;
}

QTabBar::tab:selected {
    color: #0078d4;
    border-bottom: 2px solid #0078d4;
    font-weight: 600;
}

/* Barras de desplazamiento */
QScrollBar:vertical {
    border: none;
    background: transparent;
    width: 8px;
    margin: 0px;
}

QScrollBar::handle:vertical {
    background: rgba(0, 0, 0, 0.2);
    min-height: 24px;
    border-radius: 4px;
}

QScrollBar::handle:vertical:hover {
    background: rgba(0, 0, 0, 0.35);
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    border: none;
    background: transparent;
    height: 8px;
    margin: 0px;
}

QScrollBar::handle:horizontal {
    background: rgba(0, 0, 0, 0.2);
    min-width: 24px;
    border-radius: 4px;
}

QScrollBar::handle:horizontal:hover {
    background: rgba(0, 0, 0, 0.35);
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}

/* Tooltips */
QToolTip {
    background-color: #ffffff;
    color: #1a1a1a;
    border: 1px solid rgba(0, 0, 0, 0.12);
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 12px;
}

/* Paneles laterales / Cards */
QFrame#sidePanel, QFrame#cardFrame {
    background-color: #f9f9f9;
    border-left: 1px solid rgba(0, 0, 0, 0.08);
}

/* Etiquetas informativas */
QLabel {
    color: #1a1a1a;
    background: transparent;
}

QLabel#secondaryLabel {
    color: #616161;
    font-size: 12px;
    background: transparent;
}

QLabel#titleLabel {
    color: #1a1a1a;
    font-size: 15px;
    font-weight: 600;
    background: transparent;
}

/* Menús contextuales */
QMenu {
    background-color: #ffffff;
    color: #1a1a1a;
    border: 1px solid rgba(0, 0, 0, 0.12);
    border-radius: 8px;
    padding: 4px;
}

QMenu::item {
    padding: 6px 24px 6px 12px;
    border-radius: 4px;
}

QMenu::item:selected {
    background-color: rgba(0, 0, 0, 0.05);
}

QMenu::separator {
    height: 1px;
    background: rgba(0, 0, 0, 0.08);
    margin: 4px 8px;
}
"""

def apply_windows_dark_titlebar(hwnd: int, dark: bool = True) -> None:
    """Activa o desactiva la barra de título oscura nativa de Windows 10/11 mediante DWM API."""
    if sys.platform != "win32":
        return
    try:
        val = c_int(1 if dark else 0)
        res = ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, byref(val), sizeof(val))
        if res != 0:
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 19, byref(val), sizeof(val))
    except Exception:
        pass
