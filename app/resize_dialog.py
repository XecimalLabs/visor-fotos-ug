"""
Diálogo para cambiar el tamaño de una foto estilo Windows 11 Fotos.
Permite reescalar por píxeles o porcentaje manteniendo la relación de aspecto.
"""

from typing import Optional, Tuple
import os
from PIL import Image

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QCheckBox, QSlider, QRadioButton, QButtonGroup,
    QFrame, QMessageBox, QFileDialog
)
from PyQt6.QtGui import QIntValidator
from PyQt6.QtCore import Qt, pyqtSignal

from app.icons import get_icon
from app.image_ops import load_image, format_file_size

class ResizeDialog(QDialog):
    """Diálogo modal para cambiar el tamaño de una imagen estilo Windows 11."""
    resized_saved = pyqtSignal(str)

    def __init__(self, file_path: str, parent: Optional[QDialog] = None):
        super().__init__(parent)
        self.file_path = file_path
        self.setWindowTitle("Cambiar tamaño de imagen")
        self.setFixedSize(420, 480)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        self.setStyleSheet("""
            QDialog {
                background-color: #2b2b2b;
                color: #ffffff;
                font-family: "Segoe UI Variable Text", "Segoe UI", system-ui, sans-serif;
            }
            QLabel {
                color: #ffffff;
                background: transparent;
            }
            QLineEdit {
                background-color: #202020;
                color: #ffffff;
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 6px;
                padding: 6px 10px;
                font-size: 13px;
            }
            QLineEdit:focus {
                border: 1px solid #60cdff;
            }
            QCheckBox, QRadioButton {
                color: #e0e0e0;
                background: transparent;
                font-size: 13px;
                spacing: 8px;
            }
            QPushButton {
                background-color: rgba(255, 255, 255, 0.08);
                color: #ffffff;
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.14);
            }
            QPushButton#saveBtn {
                background-color: #0078d4;
                border: 1px solid #1084d9;
                font-weight: 600;
            }
            QPushButton#saveBtn:hover {
                background-color: #1084d9;
            }
        """)

        # Obtener dimensiones originales
        self._orig_w = 800
        self._orig_h = 600
        self._orig_size = 0
        try:
            with Image.open(file_path) as im:
                self._orig_w, self._orig_h = im.size
            self._orig_size = os.path.getsize(file_path)
        except Exception:
            pass

        self._aspect_ratio = self._orig_w / max(1, self._orig_h)
        self._updating = False

        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        # Título
        title_lbl = QLabel("Definir nuevas dimensiones")
        title_lbl.setStyleSheet("font-size: 16px; font-weight: 600; color: #ffffff;")
        layout.addWidget(title_lbl)

        # Información original
        orig_info = QLabel(f"Tamaño original: {self._orig_w} × {self._orig_h} px ({format_file_size(self._orig_size)})")
        orig_info.setStyleSheet("color: #a0a0a0; font-size: 12px;")
        layout.addWidget(orig_info)

        # Selector de modo: Píxeles o Porcentaje
        mode_box = QHBoxLayout()
        self._rb_pixels = QRadioButton("Píxeles")
        self._rb_pixels.setChecked(True)
        self._rb_percent = QRadioButton("Porcentaje")
        self._mode_group = QButtonGroup(self)
        self._mode_group.addButton(self._rb_pixels)
        self._mode_group.addButton(self._rb_percent)
        self._rb_pixels.toggled.connect(self._on_mode_toggled)

        mode_box.addWidget(self._rb_pixels)
        mode_box.addWidget(self._rb_percent)
        mode_box.addStretch()
        layout.addLayout(mode_box)

        # Campos de ancho y alto
        dims_layout = QHBoxLayout()
        dims_layout.setSpacing(14)

        # Ancho
        w_box = QVBoxLayout()
        self._lbl_w = QLabel("Ancho (px)")
        self._lbl_w.setStyleSheet("color: #cccccc; font-size: 12px;")
        self._edit_w = QLineEdit(str(self._orig_w))
        self._edit_w.setValidator(QIntValidator(1, 20000, self))
        self._edit_w.textEdited.connect(self._on_width_edited)
        w_box.addWidget(self._lbl_w)
        w_box.addWidget(self._edit_w)
        dims_layout.addLayout(w_box)

        # Alto
        h_box = QVBoxLayout()
        self._lbl_h = QLabel("Alto (px)")
        self._lbl_h.setStyleSheet("color: #cccccc; font-size: 12px;")
        self._edit_h = QLineEdit(str(self._orig_h))
        self._edit_h.setValidator(QIntValidator(1, 20000, self))
        self._edit_h.textEdited.connect(self._on_height_edited)
        h_box.addWidget(self._lbl_h)
        h_box.addWidget(self._edit_h)
        dims_layout.addLayout(h_box)

        layout.addLayout(dims_layout)

        # Mantener proporción
        self._cb_aspect = QCheckBox("Mantener relación de aspecto")
        self._cb_aspect.setChecked(True)
        layout.addWidget(self._cb_aspect)

        # Calidad de compresión
        quality_layout = QVBoxLayout()
        quality_layout.setSpacing(6)
        q_label_row = QHBoxLayout()
        q_title = QLabel("Calidad de imagen")
        q_title.setStyleSheet("color: #cccccc; font-size: 12px;")
        self._q_val_lbl = QLabel("90%")
        self._q_val_lbl.setStyleSheet("color: #60cdff; font-size: 12px; font-weight: 600;")
        q_label_row.addWidget(q_title)
        q_label_row.addStretch()
        q_label_row.addWidget(self._q_val_lbl)
        quality_layout.addLayout(q_label_row)

        self._quality_slider = QSlider(Qt.Orientation.Horizontal)
        self._quality_slider.setRange(20, 100)
        self._quality_slider.setValue(90)
        self._quality_slider.valueChanged.connect(lambda v: self._q_val_lbl.setText(f"{v}%"))
        quality_layout.addWidget(self._quality_slider)
        layout.addLayout(quality_layout)

        layout.addStretch()

        # Botones inferiores: Guardar y Cancelar
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)
        btn_layout.addStretch()

        cancel_btn = QPushButton("Cancelar")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton("Guardar")
        save_btn.setObjectName("saveBtn")
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.clicked.connect(self._do_save)

        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)
        layout.addLayout(btn_layout)

    def _on_mode_toggled(self, is_pixels: bool) -> None:
        self._updating = True
        if is_pixels:
            self._lbl_w.setText("Ancho (px)")
            self._lbl_h.setText("Alto (px)")
            self._edit_w.setValidator(QIntValidator(1, 20000, self))
            self._edit_h.setValidator(QIntValidator(1, 20000, self))
            self._edit_w.setText(str(self._orig_w))
            self._edit_h.setText(str(self._orig_h))
        else:
            self._lbl_w.setText("Ancho (%)")
            self._lbl_h.setText("Alto (%)")
            self._edit_w.setValidator(QIntValidator(1, 500, self))
            self._edit_h.setValidator(QIntValidator(1, 500, self))
            self._edit_w.setText("100")
            self._edit_h.setText("100")
        self._updating = False

    def _on_width_edited(self, text: str) -> None:
        if self._updating or not self._cb_aspect.isChecked() or not text:
            return
        try:
            val = int(text)
            self._updating = True
            if self._rb_pixels.isChecked():
                new_h = max(1, round(val / self._aspect_ratio))
                self._edit_h.setText(str(new_h))
            else:
                self._edit_h.setText(str(val))
            self._updating = False
        except ValueError:
            pass

    def _on_height_edited(self, text: str) -> None:
        if self._updating or not self._cb_aspect.isChecked() or not text:
            return
        try:
            val = int(text)
            self._updating = True
            if self._rb_pixels.isChecked():
                new_w = max(1, round(val * self._aspect_ratio))
                self._edit_w.setText(str(new_w))
            else:
                self._edit_w.setText(str(val))
            self._updating = False
        except ValueError:
            pass

    def _do_save(self) -> None:
        try:
            w_val = int(self._edit_w.text())
            h_val = int(self._edit_h.text())
        except ValueError:
            QMessageBox.warning(self, "Valor inválido", "Por favor introduce dimensiones válidas.")
            return

        if self._rb_pixels.isChecked():
            target_w = w_val
            target_h = h_val
        else:
            target_w = max(1, round(self._orig_w * (w_val / 100.0)))
            target_h = max(1, round(self._orig_h * (h_val / 100.0)))

        # Preguntar dónde guardar
        base, ext = os.path.splitext(self.file_path)
        default_name = f"{base}_redimensionada{ext}"
        filters = f"Imagen (*{ext});;Todos los archivos (*.*)"
        out_path, _ = QFileDialog.getSaveFileName(self, "Guardar imagen redimensionada", default_name, filters)
        if not out_path:
            return

        try:
            img = load_image(self.file_path)
            if not img:
                raise RuntimeError("No se pudo cargar la imagen para redimensionar")

            # Resample de alta calidad LANCZOS
            resized_img = img.resize((target_w, target_h), Image.Resampling.LANCZOS)
            ext_out = os.path.splitext(out_path)[1].lower()
            if ext_out in (".jpg", ".jpeg") and resized_img.mode in ("RGBA", "P"):
                resized_img = resized_img.convert("RGB")

            quality = self._quality_slider.value()
            if ext_out in (".jpg", ".jpeg"):
                resized_img.save(out_path, quality=quality, optimize=True)
            elif ext_out == ".webp":
                resized_img.save(out_path, quality=quality)
            else:
                resized_img.save(out_path)

            self.resized_saved.emit(out_path)
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Error al guardar", f"No se pudo guardar la imagen redimensionada:\n{e}")
