"""
Modo presentación de diapositivas (Slideshow) a pantalla completa estilo Windows 11 Fotos.
Transiciones fluidas, temporizador configurable y controles flotantes auto-ocultables.
"""

from typing import List, Optional
from PyQt6.QtWidgets import (
    QDialog, QLabel, QPushButton, QHBoxLayout, QVBoxLayout,
    QWidget, QComboBox
)
from PyQt6.QtGui import QPixmap, QKeyEvent, QMouseEvent, QPainter, QColor
from PyQt6.QtCore import Qt, QTimer, QSize, pyqtSignal, QRect
from app.icons import get_icon
from app.image_ops import load_image, pil_to_qpixmap

class SlideshowDialog(QDialog):
    index_changed = pyqtSignal(int)

    def __init__(self, file_list: List[str], current_index: int = 0, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        self.setStyleSheet("background-color: #000000;")
        self.setMouseTracking(True)

        self._files = file_list
        self._current_index = current_index if 0 <= current_index < len(file_list) else 0
        self._is_playing = True
        self._interval_ms = 4000

        # Visor de imagen en pantalla completa
        self._image_label = QLabel(self)
        self._image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image_label.setStyleSheet("background-color: #000000;")

        # Píldora de controles flotantes centrada abajo
        self._controls = QWidget(self)
        self._controls.setObjectName("controlPill")
        self._controls.setFixedHeight(54)
        self._controls.setStyleSheet("""
            QWidget#controlPill {
                background-color: rgba(30, 30, 30, 0.88);
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 27px;
                padding: 4px 12px;
            }
        """)

        c_layout = QHBoxLayout(self._controls)
        c_layout.setContentsMargins(12, 4, 12, 4)
        c_layout.setSpacing(12)

        self._prev_btn = QPushButton()
        self._prev_btn.setIcon(get_icon("chevron_left", 20))
        self._prev_btn.setFixedSize(38, 38)
        self._prev_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._prev_btn.clicked.connect(self.prev_photo)

        self._play_btn = QPushButton()
        self._play_btn.setIcon(get_icon("pause", 20))
        self._play_btn.setFixedSize(38, 38)
        self._play_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._play_btn.clicked.connect(self.toggle_play)

        self._next_btn = QPushButton()
        self._next_btn.setIcon(get_icon("chevron_right", 20))
        self._next_btn.setFixedSize(38, 38)
        self._next_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._next_btn.clicked.connect(self.next_photo)

        self._speed_combo = QComboBox()
        self._speed_combo.addItems(["2 segundos", "4 segundos", "6 segundos", "10 segundos"])
        self._speed_combo.setCurrentIndex(1)
        self._speed_combo.currentIndexChanged.connect(self._on_speed_changed)

        self._exit_btn = QPushButton()
        self._exit_btn.setIcon(get_icon("close", 18))
        self._exit_btn.setFixedSize(38, 38)
        self._exit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._exit_btn.clicked.connect(self.close)

        c_layout.addWidget(self._prev_btn)
        c_layout.addWidget(self._play_btn)
        c_layout.addWidget(self._next_btn)
        c_layout.addWidget(self._speed_combo)
        c_layout.addWidget(self._exit_btn)

        # Temporizador para pase automático de diapositivas
        self._slide_timer = QTimer(self)
        self._slide_timer.timeout.connect(self.next_photo)
        self._slide_timer.start(self._interval_ms)

        # Temporizador para ocultar controles flotantes tras inactividad
        self._hide_timer = QTimer(self)
        self._hide_timer.setInterval(3000)
        self._hide_timer.timeout.connect(self._controls.hide)
        self._hide_timer.start()

        self.showFullScreen()
        self._update_photo()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._image_label.setGeometry(self.rect())
        # Centrar la píldora en la parte inferior
        cw = 380
        ch = 54
        cx = (self.width() - cw) // 2
        cy = self.height() - ch - 30
        self._controls.setGeometry(cx, cy, cw, ch)
        self._update_photo()

    def _update_photo(self) -> None:
        if not self._files:
            return
        path = self._files[self._current_index]
        pil_img = load_image(path)
        if pil_img:
            pix = pil_to_qpixmap(pil_img)
            scaled = pix.scaled(
                self.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            self._image_label.setPixmap(scaled)
        self.index_changed.emit(self._current_index)

    def next_photo(self) -> None:
        if not self._files:
            return
        self._current_index = (self._current_index + 1) % len(self._files)
        self._update_photo()

    def prev_photo(self) -> None:
        if not self._files:
            return
        self._current_index = (self._current_index - 1 + len(self._files)) % len(self._files)
        self._update_photo()

    def toggle_play(self) -> None:
        self._is_playing = not self._is_playing
        if self._is_playing:
            self._play_btn.setIcon(get_icon("pause", 20))
            self._slide_timer.start(self._interval_ms)
        else:
            self._play_btn.setIcon(get_icon("play", 20))
            self._slide_timer.stop()

    def _on_speed_changed(self, idx: int) -> None:
        speeds = [2000, 4000, 6000, 10000]
        self._interval_ms = speeds[idx]
        if self._is_playing:
            self._slide_timer.start(self._interval_ms)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        self._controls.show()
        self._hide_timer.start()
        super().mouseMoveEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if key in (Qt.Key.Key_Escape, Qt.Key.Key_F11):
            self.close()
        elif key in (Qt.Key.Key_Right, Qt.Key.Key_Down, Qt.Key.Key_PageDown):
            self.next_photo()
        elif key in (Qt.Key.Key_Left, Qt.Key.Key_Up, Qt.Key.Key_PageUp):
            self.prev_photo()
        elif key == Qt.Key.Key_Space:
            self.toggle_play()
        else:
            super().keyPressEvent(event)
