"""
Panel lateral de información y metadatos EXIF estilo Windows 11 Fotos.
Muestra detalles de cámara, exposición, dimensiones, fecha y ubicación en disco.
"""

from typing import Optional, Dict, Any
import os
import subprocess
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QFrame, QApplication
)
from PyQt6.QtGui import QIcon
from PyQt6.QtCore import Qt, pyqtSignal
from app.icons import get_icon
from app.image_ops import get_image_metadata, format_file_size

class InfoPanel(QFrame):
    closed = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("sidePanel")
        self.setFixedWidth(380)
        self.setStyleSheet("""
            QFrame#sidePanel {
                background-color: #242424;
                border-left: 1px solid rgba(255, 255, 255, 0.08);
            }
            QScrollArea, QScrollArea > QWidget, QScrollArea > QWidget > QWidget {
                background: transparent;
                background-color: transparent;
                border: none;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        # Encabezado con título y botón de cierre
        header_layout = QHBoxLayout()
        self._header_title = QLabel("Información de archivo")
        self._header_title.setObjectName("titleLabel")
        self._header_title.setStyleSheet("font-size: 16px; font-weight: 600; color: #ffffff; background: transparent;")
        
        self._close_btn = QPushButton()
        self._close_btn.setIcon(get_icon("close", 16))
        self._close_btn.setFixedSize(32, 32)
        self._close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._close_btn.setToolTip("Cerrar")
        self._close_btn.clicked.connect(self.closed.emit)

        header_layout.addWidget(self._header_title)
        header_layout.addStretch()
        header_layout.addWidget(self._close_btn)
        layout.addLayout(header_layout)

        # Área con scroll para los detalles
        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._scroll.setStyleSheet("background: transparent; background-color: transparent; border: none;")
        if self._scroll.viewport():
            self._scroll.viewport().setStyleSheet("background: transparent; background-color: transparent; border: none;")
            self._scroll.viewport().setAutoFillBackground(False)

        self._content_widget: Optional[QWidget] = None
        self._content_layout: Optional[QVBoxLayout] = None

        layout.addWidget(self._scroll)

        self._current_path: Optional[str] = None

    def load_file(self, file_path: str) -> None:
        """Carga y muestra de forma limpia y sin solapamientos los metadatos completos del archivo."""
        self._current_path = file_path

        # Eliminar el contenedor anterior por completo para evitar acumulación o solapamiento de widgets
        old_widget = self._scroll.takeWidget()
        if old_widget is not None:
            old_widget.deleteLater()

        if not file_path or not os.path.exists(file_path):
            empty_widget = QWidget()
            empty_widget.setStyleSheet("background: transparent;")
            empty_layout = QVBoxLayout(empty_widget)
            lbl = QLabel("No hay imagen seleccionada")
            lbl.setStyleSheet("color: #888888; font-size: 13px; background: transparent;")
            empty_layout.addWidget(lbl)
            self._scroll.setWidget(empty_widget)
            return

        try:
            meta = get_image_metadata(file_path)
        except Exception:
            meta = {
                "file_name": os.path.basename(file_path),
                "file_path": file_path,
                "file_size": 0,
                "file_type": "Desconocido",
                "dimensions": "No disponible",
                "megapixels": "No disponible",
                "date_taken": "No disponible",
                "date_modified": "No disponible",
                "camera_make": "No disponible",
                "camera_model": "No disponible",
                "lens": "No disponible",
                "exposure_time": "No disponible",
                "f_number": "No disponible",
                "iso": "No disponible",
                "focal_length": "No disponible",
            }

        # Crear nuevo contenedor limpio
        self._content_widget = QWidget()
        self._content_widget.setStyleSheet("background: transparent;")
        self._content_layout = QVBoxLayout(self._content_widget)
        self._content_layout.setContentsMargins(0, 4, 0, 8)
        self._content_layout.setSpacing(14)

        is_dark = getattr(self, "_is_dark", True)
        title_color = "#ffffff" if is_dark else "#1a1a1a"
        path_color = "#a0a0a0" if is_dark else "#4a4a4a"
        btn_bg = "rgba(255, 255, 255, 0.06)" if is_dark else "rgba(0, 0, 0, 0.05)"
        btn_border = "rgba(255, 255, 255, 0.1)" if is_dark else "rgba(0, 0, 0, 0.12)"
        btn_text = "#e0e0e0" if is_dark else "#1a1a1a"
        btn_hover = "rgba(255, 255, 255, 0.12)" if is_dark else "rgba(0, 0, 0, 0.08)"
        icon_color = "#ffffff" if is_dark else "#1a1a1a"

        # Nombre de archivo
        name_label = QLabel(str(meta.get("file_name", os.path.basename(file_path))))
        name_label.setStyleSheet(f"font-size: 15px; font-weight: 600; color: {title_color}; background: transparent;")
        name_label.setWordWrap(True)
        self._content_layout.addWidget(name_label)

        # Sección: Propiedades de imagen
        self._add_section_header("Propiedades de la imagen")
        dims = str(meta.get("dimensions", "No disponible"))
        mp = str(meta.get("megapixels", ""))
        if mp and mp != "No disponible":
            self._add_key_value("Dimensiones", f"{dims} ({mp})")
        else:
            self._add_key_value("Dimensiones", dims)
        self._add_key_value("Tamaño de archivo", format_file_size(meta.get("file_size", 0)))
        file_type = str(meta.get("file_type", ""))
        if file_type and file_type != "No disponible":
            self._add_key_value("Tipo de elemento", file_type)
        self._add_key_value("Fecha de captura", str(meta.get("date_taken", "No disponible")))
        self._add_key_value("Fecha de modificación", str(meta.get("date_modified", "No disponible")))

        # Sección: Cámara y Dispositivo
        camera_model = str(meta.get("camera_model", "No disponible"))
        camera_make = str(meta.get("camera_make", "No disponible"))
        has_camera = camera_model != "No disponible" or camera_make != "No disponible"
        if has_camera:
            self._add_section_header("Dispositivo")
            if camera_make != "No disponible":
                self._add_key_value("Fabricante", camera_make)
            if camera_model != "No disponible":
                self._add_key_value("Cámara", camera_model)
            lens = str(meta.get("lens", "No disponible"))
            if lens != "No disponible":
                self._add_key_value("Objetivo", lens)

        # Sección: Exposición y Ajustes
        exposure_time = str(meta.get("exposure_time", "No disponible"))
        f_number = str(meta.get("f_number", "No disponible"))
        iso = str(meta.get("iso", "No disponible"))
        focal_length = str(meta.get("focal_length", "No disponible"))
        has_exposure = any(
            v != "No disponible" for v in [exposure_time, f_number, iso, focal_length]
        )
        if has_exposure:
            self._add_section_header("Ajustes de disparo")
            if exposure_time != "No disponible":
                self._add_key_value("Tiempo de exposición", exposure_time)
            if f_number != "No disponible":
                self._add_key_value("Apertura", f_number)
            if iso != "No disponible":
                self._add_key_value("Sensibilidad", iso)
            if focal_length != "No disponible":
                self._add_key_value("Distancia focal", focal_length)

        # Sección: Ubicación de archivo
        self._add_section_header("Ubicación del archivo")
        
        path_box = QWidget()
        path_box.setStyleSheet("background: transparent;")
        path_layout = QVBoxLayout(path_box)
        path_layout.setContentsMargins(0, 0, 0, 0)
        path_layout.setSpacing(6)

        path_label = QLabel(str(meta.get("file_path", file_path)))
        path_label.setStyleSheet(f"color: {path_color}; font-size: 12px; line-height: 1.4; background: transparent;")
        path_label.setWordWrap(True)
        path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        path_layout.addWidget(path_label)

        # Botones de acción compactos con iconos estilo Windows 11
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(6)
        btn_layout.setContentsMargins(0, 0, 0, 0)

        open_loc_btn = QPushButton(" Explorador")
        open_loc_btn.setIcon(get_icon("folder", 14, icon_color))
        open_loc_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        open_loc_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {btn_bg};
                border: 1px solid {btn_border};
                border-radius: 4px;
                padding: 4px 10px;
                font-size: 11px;
                color: {btn_text};
            }}
            QPushButton:hover {{
                background-color: {btn_hover};
            }}
        """)
        open_loc_btn.clicked.connect(self._open_in_explorer)

        copy_path_btn = QPushButton(" Copiar ruta")
        copy_path_btn.setIcon(get_icon("copy", 14, icon_color))
        copy_path_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        copy_path_btn.setStyleSheet(open_loc_btn.styleSheet())
        copy_path_btn.clicked.connect(self._copy_path)

        btn_layout.addWidget(open_loc_btn)
        btn_layout.addWidget(copy_path_btn)
        btn_layout.addStretch()
        path_layout.addLayout(btn_layout)

        self._content_layout.addWidget(path_box)

        self._content_layout.addStretch()

        # Establecer el nuevo widget en el área de scroll
        self._scroll.setWidget(self._content_widget)

    def _add_section_header(self, title: str) -> None:
        header = QLabel(title)
        is_dark = getattr(self, "_is_dark", True)
        hdr_color = "#60cdff" if is_dark else "#0078d4"
        header.setStyleSheet(f"""
            font-size: 11px;
            font-weight: 700;
            color: {hdr_color};
            margin-top: 10px;
            margin-bottom: 2px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            background: transparent;
        """)
        self._content_layout.addWidget(header)

    def _add_key_value(self, key: str, value: str) -> None:
        row = QHBoxLayout()
        row.setContentsMargins(0, 3, 0, 3)
        row.setSpacing(12)

        k_lbl = QLabel(key)
        k_color = "#9d9d9d" if getattr(self, "_is_dark", True) else "#5c5c5c"
        k_lbl.setStyleSheet(f"color: {k_color}; font-size: 13px; background: transparent;")

        v_lbl = QLabel(str(value))
        v_color = "#ffffff" if getattr(self, "_is_dark", True) else "#1c1c1c"
        v_lbl.setStyleSheet(f"color: {v_color}; font-size: 13px; font-weight: 500; background: transparent;")
        v_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        v_lbl.setWordWrap(True)

        row.addWidget(k_lbl, 0)
        row.addWidget(v_lbl, 1)
        self._content_layout.addLayout(row)

    def set_theme(self, is_dark: bool) -> None:
        """Aplica el tema claro u oscuro al panel de información."""
        self._is_dark = is_dark
        bg = "#242424" if is_dark else "#f3f3f3"
        border = "rgba(255, 255, 255, 0.08)" if is_dark else "rgba(0, 0, 0, 0.08)"
        title_color = "#ffffff" if is_dark else "#1c1c1c"

        self.setStyleSheet(f"""
            QFrame#sidePanel {{
                background-color: {bg};
                border-left: 1px solid {border};
            }}
            QScrollArea, QScrollArea > QWidget, QScrollArea > QWidget > QWidget {{
                background: transparent;
                background-color: transparent;
                border: none;
            }}
        """)
        self._header_title.setStyleSheet(f"font-size: 16px; font-weight: 600; color: {title_color}; background: transparent;")
        self._close_btn.setIcon(get_icon("close", 16, title_color))
        if self._current_path:
            self.load_file(self._current_path)

    def _open_in_explorer(self) -> None:
        if self._current_path and os.path.exists(self._current_path):
            norm_path = os.path.normpath(self._current_path)
            subprocess.run(f'explorer /select,"{norm_path}"', shell=True)

    def _copy_path(self) -> None:
        if self._current_path:
            QApplication.clipboard().setText(self._current_path)
