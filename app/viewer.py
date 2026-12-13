"""
Visor interactivo de fotos con aceleración de hardware, zoom fluido al cursor,
paneo, reproducción de GIFs animados y controles flotantes estilo Windows 11.
"""

from typing import Optional
from PyQt6.QtWidgets import (
    QGraphicsView, QGraphicsScene, QGraphicsPixmapItem,
    QWidget, QPushButton, QHBoxLayout, QVBoxLayout
)
from PyQt6.QtGui import (
    QPixmap, QPainter, QWheelEvent, QMouseEvent, QResizeEvent,
    QColor, QCursor, QMovie, QKeyEvent, QDragEnterEvent, QDropEvent
)
from PyQt6.QtCore import Qt, pyqtSignal, QPointF, QRectF, QSize, QTimer
from app.icons import get_icon

class PhotoViewer(QGraphicsView):
    # Señales para comunicación con la barra de herramientas y la ventana principal
    zoom_changed = pyqtSignal(float)
    next_requested = pyqtSignal()
    prev_requested = pyqtSignal()
    file_dropped = pyqtSignal(str)
    double_clicked = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)

        # Configuración de renderizado de alta calidad y rendimiento
        self.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFrameShape(QGraphicsView.Shape.NoFrame)
        self.setStyleSheet("background-color: #202020;")

        # Elemento de imagen principal
        self._pixmap_item = QGraphicsPixmapItem()
        self._pixmap_item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self._scene.addItem(self._pixmap_item)

        # Soporte para GIFs animados
        self._movie: Optional[QMovie] = None

        # Estado del zoom y paneo
        self._zoom_factor = 1.0
        self._fit_scale = 1.0
        self._is_fitting = True
        self._panning = False
        self._pan_start = QPointF()

        # Botones flotantes de navegación (izq y der)
        self._prev_btn = QPushButton(self)
        self._prev_btn.setIcon(get_icon("chevron_left", 24))
        self._prev_btn.setIconSize(QSize(24, 24))
        self._prev_btn.setFixedSize(48, 48)
        self._prev_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._prev_btn.setStyleSheet("""
            QPushButton {
                background-color: rgba(30, 30, 30, 0.7);
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 24px;
            }
            QPushButton:hover {
                background-color: rgba(50, 50, 50, 0.95);
                border: 1px solid rgba(96, 205, 255, 0.5);
            }
            QPushButton:pressed {
                background-color: rgba(20, 20, 20, 0.9);
            }
        """)
        self._prev_btn.clicked.connect(self.prev_requested.emit)

        self._next_btn = QPushButton(self)
        self._next_btn.setIcon(get_icon("chevron_right", 24))
        self._next_btn.setIconSize(QSize(24, 24))
        self._next_btn.setFixedSize(48, 48)
        self._next_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._next_btn.clicked.connect(self.next_requested.emit)

        # Ocultar o mostrar controles con temporizador de actividad del cursor
        self.setMouseTracking(True)
        self._hide_timer = QTimer(self)
        self._hide_timer.setInterval(2500)
        self._hide_timer.timeout.connect(self._fade_nav_buttons)
        self._hide_timer.start()

        self.setAcceptDrops(True)

    def set_theme(self, is_dark: bool) -> None:
        """Actualiza el fondo y estilo de los botones de navegación del visor según el tema."""
        bg = "#202020" if is_dark else "#f3f3f3"
        self.setStyleSheet(f"background-color: {bg};")
        
        btn_bg = "rgba(30, 30, 30, 0.7)" if is_dark else "rgba(240, 240, 240, 0.85)"
        btn_hover = "rgba(50, 50, 50, 0.95)" if is_dark else "rgba(255, 255, 255, 1.0)"
        btn_pressed = "rgba(20, 20, 20, 0.9)" if is_dark else "rgba(220, 220, 220, 0.9)"
        border_col = "rgba(255, 255, 255, 0.15)" if is_dark else "rgba(0, 0, 0, 0.12)"
        icon_col = "#ffffff" if is_dark else "#1a1a1a"

        nav_style = f"""
            QPushButton {{
                background-color: {btn_bg};
                border: 1px solid {border_col};
                border-radius: 24px;
            }}
            QPushButton:hover {{
                background-color: {btn_hover};
                border: 1px solid rgba(96, 205, 255, 0.6);
            }}
            QPushButton:pressed {{
                background-color: {btn_pressed};
            }}
        """
        self._prev_btn.setStyleSheet(nav_style)
        self._next_btn.setStyleSheet(nav_style)
        self._prev_btn.setIcon(get_icon("chevron_left", 24, icon_col))
        self._next_btn.setIcon(get_icon("chevron_right", 24, icon_col))

    def set_pixmap(self, pixmap: QPixmap, fit: bool = True) -> None:
        """Establece una imagen estática en el visor."""
        self._stop_movie()
        self._pixmap_item.setPixmap(pixmap)
        self._scene.setSceneRect(QRectF(pixmap.rect()))
        if fit:
            self.fit_to_window()
        else:
            self._update_zoom_signal()

    def set_gif(self, file_path: str) -> None:
        """Carga y reproduce fluidamente un GIF animado."""
        self._stop_movie()
        self._movie = QMovie(file_path)
        if self._movie.isValid():
            self._movie.frameChanged.connect(self._on_movie_frame)
            self._movie.start()
            # Ajustar con el primer cuadro
            first_frame = self._movie.currentPixmap()
            if not first_frame.isNull():
                self._pixmap_item.setPixmap(first_frame)
                self._scene.setSceneRect(QRectF(first_frame.rect()))
                self.fit_to_window()
        else:
            # Fallback a pixmap normal si el GIF falla
            pix = QPixmap(file_path)
            self.set_pixmap(pix, fit=True)

    def _on_movie_frame(self) -> None:
        if self._movie:
            frame = self._movie.currentPixmap()
            if not frame.isNull():
                self._pixmap_item.setPixmap(frame)

    def _stop_movie(self) -> None:
        if self._movie:
            self._movie.stop()
            self._movie = None

    def fit_to_window(self) -> None:
        """Ajusta perfectamente la imagen completa dentro del área visible."""
        pix = self._pixmap_item.pixmap()
        if pix.isNull():
            return
        
        self.resetTransform()
        vw = self.viewport().width()
        vh = self.viewport().height()
        pw = pix.width()
        ph = pix.height()

        if pw == 0 or ph == 0 or vw == 0 or vh == 0:
            return

        scale_w = vw / pw
        scale_h = vh / ph
        # Mantener proporción sin recortar
        self._fit_scale = min(scale_w, scale_h, 1.0)
        self.scale(self._fit_scale, self._fit_scale)
        self._zoom_factor = self._fit_scale
        self._is_fitting = True
        self.centerOn(self._pixmap_item)
        self._update_zoom_signal()

    def set_actual_size(self) -> None:
        """Establece el zoom al 100% (tamaño real píxel por píxel)."""
        self.resetTransform()
        self._zoom_factor = 1.0
        self._is_fitting = False
        self.scale(1.0, 1.0)
        self.centerOn(self._pixmap_item)
        self._update_zoom_signal()

    def zoom_in(self) -> None:
        """Aumenta el zoom un 20%."""
        self._apply_zoom(1.2)

    def zoom_out(self) -> None:
        """Reduce el zoom un 20%."""
        self._apply_zoom(1.0 / 1.2)

    def _apply_zoom(self, factor: float, anchor_center: bool = True) -> None:
        new_zoom = self._zoom_factor * factor
        # Límites de zoom: 5% a 5000%
        if 0.05 <= new_zoom <= 50.0:
            self._zoom_factor = new_zoom
            self._is_fitting = False
            self.scale(factor, factor)
            self._update_zoom_signal()

    def set_zoom_percentage(self, percent: float) -> None:
        """Establece un zoom específico en porcentaje (ej: 100 para 100%)."""
        target_factor = percent / 100.0
        if self._zoom_factor > 0:
            scale_delta = target_factor / self._zoom_factor
            self._apply_zoom(scale_delta)

    def _update_zoom_signal(self) -> None:
        self.zoom_changed.emit(self._zoom_factor * 100.0)

    # --- Gestión de Eventos del Mouse ---
    def wheelEvent(self, event: QWheelEvent) -> None:
        """Zoom fluido enfocado exactamente en la posición del puntero del mouse."""
        delta = event.angleDelta().y()
        if delta == 0:
            return

        zoom_multiplier = 1.15 if delta > 0 else 1.0 / 1.15
        self._apply_zoom(zoom_multiplier, anchor_center=False)
        event.accept()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._panning = True
            self._pan_start = event.pos()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        # Mostrar botones de navegación al mover el mouse
        self._show_nav_buttons()
        self._hide_timer.start()

        if self._panning:
            delta = event.pos() - self._pan_start
            self._pan_start = event.pos()
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - int(delta.x()))
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - int(delta.y()))
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._panning = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        """Doble clic alterna entre ajustar a la ventana y tamaño real 100%."""
        if event.button() == Qt.MouseButton.LeftButton:
            if self._is_fitting or abs(self._zoom_factor - self._fit_scale) < 0.05:
                self.set_actual_size()
            else:
                self.fit_to_window()
            self.double_clicked.emit()
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        # Posicionar botones flotantes centrados verticalmente
        h = self.height()
        w = self.width()
        self._prev_btn.move(16, (h - self._prev_btn.height()) // 2)
        self._next_btn.move(w - self._next_btn.width() - 16, (h - self._next_btn.height()) // 2)

        if self._is_fitting:
            self.fit_to_window()

    def _show_nav_buttons(self) -> None:
        self._prev_btn.show()
        self._next_btn.show()

    def _fade_nav_buttons(self) -> None:
        # Ocultar botones tras inactividad para una experiencia limpia e inmersiva
        self._prev_btn.hide()
        self._next_btn.hide()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        urls = event.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            if path:
                self.file_dropped.emit(path)
                event.acceptProposedAction()
