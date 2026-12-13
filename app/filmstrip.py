"""
Tira inferior de miniaturas (Filmstrip) estilo Windows 11 Fotos.
Carga asíncrona multihilo en segundo plano mediante QThreadPool para cero tirones y 60fps.
"""

from typing import List, Optional, Dict
import os
from PIL import Image, ImageOps
from PyQt6.QtWidgets import (
    QWidget, QHBoxLayout, QScrollArea, QLabel, QFrame
)
from PyQt6.QtGui import QPixmap, QImage, QPainter, QColor, QMouseEvent
from PyQt6.QtCore import (
    Qt, pyqtSignal, QSize, QRunnable, QThreadPool, QObject, QRect
)
from app.image_ops import pil_to_qimage, pil_to_qpixmap

THUMB_WIDTH = 76
THUMB_HEIGHT = 56

class ThumbnailWorkerSignals(QObject):
    finished = pyqtSignal(str, QImage)

class ThumbnailWorker(QRunnable):
    def __init__(self, file_path: str):
        super().__init__()
        self.file_path = file_path
        self.signals = ThumbnailWorkerSignals()

    def run(self) -> None:
        try:
            with Image.open(self.file_path) as img:
                img = ImageOps.exif_transpose(img)
                # Convertir modos especiales a RGB/RGBA para evitar errores de color
                if img.mode not in ("RGB", "RGBA"):
                    img = img.convert("RGBA" if "transparency" in img.info or img.mode in ("P", "PA", "LA") else "RGB")
                img.thumbnail((THUMB_WIDTH * 2, THUMB_HEIGHT * 2), Image.Resampling.BILINEAR)
                qimage = pil_to_qimage(img)
                self.signals.finished.emit(self.file_path, qimage)
        except Exception:
            pass

class FilmstripItem(QLabel):
    clicked = pyqtSignal(str)

    def __init__(self, file_path: str, is_active: bool = False, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.file_path = file_path
        self._is_active = is_active
        self.setFixedSize(THUMB_WIDTH, THUMB_HEIGHT)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._pixmap: Optional[QPixmap] = None
        self._update_style()

    def set_active(self, active: bool) -> None:
        if self._is_active != active:
            self._is_active = active
            self._update_style()
            self.update()

    def set_thumbnail(self, pixmap: QPixmap) -> None:
        self._pixmap = pixmap
        scaled = pixmap.scaled(
            THUMB_WIDTH - 6, THUMB_HEIGHT - 6,
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation
        )
        self.setPixmap(scaled)

    def _update_style(self) -> None:
        if self._is_active:
            self.setStyleSheet("""
                QLabel {
                    background-color: #2b2b2b;
                    border: 2px solid #60cdff;
                    border-radius: 6px;
                    padding: 1px;
                }
            """)
        else:
            self.setStyleSheet("""
                QLabel {
                    background-color: #2b2b2b;
                    border: 1px solid rgba(255, 255, 255, 0.1);
                    border-radius: 6px;
                    padding: 1px;
                }
                QLabel:hover {
                    border: 1px solid rgba(255, 255, 255, 0.4);
                    background-color: #383838;
                }
            """)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.file_path)
            event.accept()
        else:
            super().mousePressEvent(event)

class Filmstrip(QWidget):
    photo_selected = pyqtSignal(str)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setFixedHeight(74)
        self.setStyleSheet("""
            QWidget {
                background-color: rgba(28, 28, 28, 0.95);
                border-top: 1px solid rgba(255, 255, 255, 0.08);
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(8)

        self._scroll_area = QScrollArea(self)
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll_area.setStyleSheet("background: transparent;")

        self._container = QWidget()
        self._container.setStyleSheet("background: transparent;")
        self._items_layout = QHBoxLayout(self._container)
        self._items_layout.setContentsMargins(0, 0, 0, 0)
        self._items_layout.setSpacing(6)
        self._items_layout.addStretch()

        self._scroll_area.setWidget(self._container)
        layout.addWidget(self._scroll_area)

        self._items: Dict[str, FilmstripItem] = {}
        self._current_path: Optional[str] = None
        self._thumb_cache: Dict[str, QPixmap] = {}
        self._thread_pool = QThreadPool.globalInstance()

    def set_file_list(self, files: List[str], current_file: str) -> None:
        """Actualiza la tira completa con los archivos de la carpeta actual."""
        # Limpiar elementos anteriores
        while self._items_layout.count() > 0:
            item = self._items_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        self._items.clear()
        self._current_path = current_file

        for path in files:
            is_active = (path == current_file)
            thumb_item = FilmstripItem(path, is_active=is_active)
            thumb_item.clicked.connect(self._on_item_clicked)
            self._items_layout.addWidget(thumb_item)
            self._items[path] = thumb_item

            # Cargar de caché o generar en segundo plano
            if path in self._thumb_cache:
                thumb_item.set_thumbnail(self._thumb_cache[path])
            else:
                worker = ThumbnailWorker(path)
                worker.signals.finished.connect(self._on_thumb_ready)
                self._thread_pool.start(worker)

        self._items_layout.addStretch()
        self.scroll_to_current()

    def set_current_file(self, current_file: str) -> None:
        """Actualiza el elemento activo seleccionado."""
        if self._current_path == current_file:
            return
        
        if self._current_path in self._items:
            self._items[self._current_path].set_active(False)
        
        self._current_path = current_file
        if current_file in self._items:
            self._items[current_file].set_active(True)
            self.scroll_to_current()

    def scroll_to_current(self) -> None:
        """Desplaza automáticamente el scroll para centrar la miniatura activa."""
        if self._current_path in self._items:
            item = self._items[self._current_path]
            self._scroll_area.ensureWidgetVisible(item, 50, 0)

    def _on_item_clicked(self, file_path: str) -> None:
        self.set_current_file(file_path)
        self.photo_selected.emit(file_path)

    def _on_thumb_ready(self, file_path: str, qimage: QImage) -> None:
        pixmap = QPixmap.fromImage(qimage)
        self._thumb_cache[file_path] = pixmap
        if file_path in self._items:
            self._items[file_path].set_thumbnail(pixmap)
