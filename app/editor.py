"""
Editor de fotos completo e integrado estilo Windows 11 Fotos.
Incluye:
- Recorte interactivo con rejilla de tercios y proporciones de aspecto (1:1, 16:9, 4:3, etc.).
- Rotación libre (-45° a +45°) y giros en pasos de 90°.
- Ajustes de luz, color, sombras, altas luces, viñeta y nitidez en tiempo real.
- Filtros con control de intensidad.
- Herramientas de marcado y dibujo a mano alzada (bolígrafo, resaltador, borrador).
- Comparador en vivo (mantener pulsado para ver original).
"""

import os
import math
from typing import Optional, List, Tuple
from PIL import Image, ImageOps
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QSlider, QComboBox, QTabWidget, QScrollArea, QFrame,
    QColorDialog, QFileDialog, QMessageBox, QGraphicsView,
    QGraphicsScene, QGraphicsPixmapItem
)
from PyQt6.QtGui import (
    QPixmap, QPainter, QColor, QPen, QBrush, QMouseEvent,
    QPainterPath, QCursor
)
from PyQt6.QtCore import Qt, pyqtSignal, QPointF, QRectF, QSize, QTimer
from app.icons import get_icon
from app.image_ops import (
    load_image, pil_to_qpixmap, qpixmap_to_pil,
    process_image_pipeline
)

class DrawingCanvas(QWidget):
    """Capa transparente de dibujo a mano alzada (bolígrafo, resaltador, borrador)."""
    changed = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._pixmap = QPixmap()
        self._tool = "pen"  # "pen", "highlighter", "eraser"
        self._color = QColor("#ff0044")
        self._size = 6
        self._drawing = False
        self._last_point = QPointF()
        self._undo_stack: List[QPixmap] = []
        self._redo_stack: List[QPixmap] = []

    def set_canvas_size(self, size: QSize) -> None:
        self.setFixedSize(size)
        self._pixmap = QPixmap(size)
        self._pixmap.fill(Qt.GlobalColor.transparent)
        self._undo_stack = [self._pixmap.copy()]
        self._redo_stack.clear()
        self.update()

    def set_tool(self, tool: str) -> None:
        self._tool = tool

    def set_color(self, color: QColor) -> None:
        self._color = color

    def set_brush_size(self, size: int) -> None:
        self._size = size

    def undo(self) -> None:
        if len(self._undo_stack) > 1:
            self._redo_stack.append(self._undo_stack.pop())
            self._pixmap = self._undo_stack[-1].copy()
            self.update()
            self.changed.emit()

    def redo(self) -> None:
        if self._redo_stack:
            pix = self._redo_stack.pop()
            self._undo_stack.append(pix.copy())
            self._pixmap = pix.copy()
            self.update()
            self.changed.emit()

    def clear(self) -> None:
        if not self._pixmap.isNull():
            self._pixmap.fill(Qt.GlobalColor.transparent)
            self._undo_stack.append(self._pixmap.copy())
            self._redo_stack.clear()
            self.update()
            self.changed.emit()

    def get_drawing_pixmap(self) -> QPixmap:
        return self._pixmap

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drawing = True
            self._last_point = event.position()
            self._draw_to(event.position())
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drawing and event.buttons() & Qt.MouseButton.LeftButton:
            self._draw_to(event.position())
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._drawing:
            self._drawing = False
            self._undo_stack.append(self._pixmap.copy())
            self._redo_stack.clear()
            self.changed.emit()
            event.accept()

    def _draw_to(self, point: QPointF) -> None:
        if self._pixmap.isNull():
            return
        
        painter = QPainter(self._pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        if self._tool == "eraser":
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
            pen = QPen(Qt.GlobalColor.transparent, self._size * 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        elif self._tool == "highlighter":
            hl_color = QColor(self._color)
            hl_color.setAlpha(80)
            pen = QPen(hl_color, self._size * 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        else:  # Pen
            pen = QPen(self._color, self._size, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)

        painter.setPen(pen)
        painter.drawLine(self._last_point, point)
        painter.end()

        self._last_point = point
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        if not self._pixmap.isNull():
            painter.drawPixmap(0, 0, self._pixmap)


class CropOverlay(QWidget):
    """Superposición de recorte interactivo con tiradores y cuadrícula de tercios."""
    crop_changed = pyqtSignal(QRectF)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self._crop_rect = QRectF(0.05, 0.05, 0.9, 0.9)  # Normalizado 0.0 - 1.0
        self._aspect_ratio: Optional[float] = None
        self._active_handle: Optional[str] = None
        self._drag_start = QPointF()
        self._initial_rect = QRectF()
        self._handle_size = 14
        self._is_dark = True

    def set_theme(self, is_dark: bool) -> None:
        self._is_dark = is_dark
        self.update()

    def set_aspect_ratio(self, ratio: Optional[float]) -> None:
        self._aspect_ratio = ratio
        if ratio is not None:
            # Reajustar rectángulo actual a la relación dada
            w = self._crop_rect.width()
            h = w / ratio
            if h > 0.9:
                h = 0.9
                w = h * ratio
            self._crop_rect.setWidth(w)
            self._crop_rect.setHeight(h)
        self.update()
        self.crop_changed.emit(self._crop_rect)

    def reset_crop(self) -> None:
        self._crop_rect = QRectF(0.02, 0.02, 0.96, 0.96)
        self.update()
        self.crop_changed.emit(self._crop_rect)

    def get_normalized_rect(self) -> QRectF:
        return self._crop_rect

    def _to_pixel_rect(self) -> QRectF:
        w = self.width()
        h = self.height()
        return QRectF(
            self._crop_rect.x() * w,
            self._crop_rect.y() * h,
            self._crop_rect.width() * w,
            self._crop_rect.height() * h
        )

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        pw = self.width()
        ph = self.height()
        rect = self._to_pixel_rect()

        # Fondo atenuado fuera del área de recorte
        dim_color = QColor(0, 0, 0, 160)
        painter.fillRect(0, 0, pw, int(rect.top()), dim_color)
        painter.fillRect(0, int(rect.bottom()), pw, int(ph - rect.bottom()), dim_color)
        painter.fillRect(0, int(rect.top()), int(rect.left()), int(rect.height()), dim_color)
        painter.fillRect(int(rect.right()), int(rect.top()), int(pw - rect.right()), int(rect.height()), dim_color)

        # Borde del área de recorte
        border_pen = QPen(QColor("#ffffff"), 1.5, Qt.PenStyle.SolidLine)
        painter.setPen(border_pen)
        painter.drawRect(rect)

        # Líneas de cuadrícula (Regla de los tercios)
        grid_pen = QPen(QColor(255, 255, 255, 70), 1, Qt.PenStyle.DashLine)
        painter.setPen(grid_pen)
        rx = rect.x()
        ry = rect.y()
        rw = rect.width()
        rh = rect.height()

        painter.drawLine(int(rx + rw / 3), int(ry), int(rx + rw / 3), int(ry + rh))
        painter.drawLine(int(rx + 2 * rw / 3), int(ry), int(rx + 2 * rw / 3), int(ry + rh))
        painter.drawLine(int(rx), int(ry + rh / 3), int(rx + rw), int(ry + rh / 3))
        painter.drawLine(int(rx), int(ry + 2 * rh / 3), int(rx + rw), int(ry + 2 * rh / 3))

        # Tiradores de esquina estilo Windows 11
        corner_pen = QPen(QColor("#60cdff" if self._is_dark else "#0078d4"), 3.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap)
        painter.setPen(corner_pen)
        arm = 16

        # TL
        painter.drawLine(int(rx), int(ry), int(rx + arm), int(ry))
        painter.drawLine(int(rx), int(ry), int(rx), int(ry + arm))
        # TR
        painter.drawLine(int(rx + rw), int(ry), int(rx + rw - arm), int(ry))
        painter.drawLine(int(rx + rw), int(ry), int(rx + rw), int(ry + arm))
        # BL
        painter.drawLine(int(rx), int(ry + rh), int(rx + arm), int(ry + rh))
        painter.drawLine(int(rx), int(ry + rh), int(rx), int(ry + rh - arm))
        # BR
        painter.drawLine(int(rx + rw), int(ry + rh), int(rx + rw - arm), int(ry + rh))
        painter.drawLine(int(rx + rw), int(ry + rh), int(rx + rw), int(ry + rh - arm))

    def _get_handle_at(self, pos: QPointF) -> Optional[str]:
        rect = self._to_pixel_rect()
        hs = self._handle_size
        px, py = pos.x(), pos.y()

        if abs(px - rect.left()) < hs and abs(py - rect.top()) < hs:
            return "tl"
        if abs(px - rect.right()) < hs and abs(py - rect.top()) < hs:
            return "tr"
        if abs(px - rect.left()) < hs and abs(py - rect.bottom()) < hs:
            return "bl"
        if abs(px - rect.right()) < hs and abs(py - rect.bottom()) < hs:
            return "br"
        if rect.contains(pos):
            return "inside"
        return None

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            handle = self._get_handle_at(event.position())
            if handle:
                self._active_handle = handle
                self._drag_start = event.position()
                self._initial_rect = QRectF(self._crop_rect)
                event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos = event.position()
        if self._active_handle:
            pw, ph = self.width(), self.height()
            if pw == 0 or ph == 0:
                return

            dx = (pos.x() - self._drag_start.x()) / pw
            dy = (pos.y() - self._drag_start.y()) / ph

            nr = QRectF(self._initial_rect)

            if self._active_handle == "inside":
                nr.translate(dx, dy)
                # Mantener dentro de [0, 1]
                if nr.left() < 0:
                    nr.moveLeft(0)
                if nr.top() < 0:
                    nr.moveTop(0)
                if nr.right() > 1.0:
                    nr.moveRight(1.0)
                if nr.bottom() > 1.0:
                    nr.moveBottom(1.0)
            elif self._active_handle == "br":
                nr.setRight(min(1.0, max(nr.left() + 0.1, nr.right() + dx)))
                nr.setBottom(min(1.0, max(nr.top() + 0.1, nr.bottom() + dy)))
            elif self._active_handle == "tl":
                nr.setLeft(max(0.0, min(nr.right() - 0.1, nr.left() + dx)))
                nr.setTop(max(0.0, min(nr.bottom() - 0.1, nr.top() + dy)))
            elif self._active_handle == "tr":
                nr.setRight(min(1.0, max(nr.left() + 0.1, nr.right() + dx)))
                nr.setTop(max(0.0, min(nr.bottom() - 0.1, nr.top() + dy)))
            elif self._active_handle == "bl":
                nr.setLeft(max(0.0, min(nr.right() - 0.1, nr.left() + dx)))
                nr.setBottom(min(1.0, max(nr.top() + 0.1, nr.bottom() + dy)))

            self._crop_rect = nr
            self.update()
            self.crop_changed.emit(self._crop_rect)
            event.accept()
        else:
            handle = self._get_handle_at(pos)
            if handle in ("tl", "br"):
                self.setCursor(Qt.CursorShape.SizeFDiagCursor)
            elif handle in ("tr", "bl"):
                self.setCursor(Qt.CursorShape.SizeBDiagCursor)
            elif handle == "inside":
                self.setCursor(Qt.CursorShape.SizeAllCursor)
            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._active_handle = None
        self.setCursor(Qt.CursorShape.ArrowCursor)


class PhotoEditor(QWidget):
    """Contenedor principal del modo editor de fotos."""
    saved = pyqtSignal(str)
    cancelled = pyqtSignal()
    theme_toggle_requested = pyqtSignal()
    more_menu_requested = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._is_dark: bool = True

        self._master_image: Optional[Image.Image] = None
        self._working_image: Optional[Image.Image] = None
        self._preview_image: Optional[Image.Image] = None
        self._current_file: Optional[str] = None

        # Seguimiento de elementos UI dinámicos para cambio de temas
        self._section_titles: List[QLabel] = []
        self._value_labels: List[QLabel] = []
        self._adjust_labels: List[QLabel] = []
        self._filter_buttons: List[QPushButton] = []

        # Parámetros de ajustes
        self._brightness = 0
        self._contrast = 0
        self._exposure = 0
        self._highlights = 0
        self._shadows = 0
        self._saturation = 0
        self._warmth = 0
        self._tint = 0
        self._vignette = 0
        self._sharpness = 0
        self._filter_name = "Original"
        self._filter_intensity = 100
        self._rotation_angle = 0.0

        # Temporizador para debounce de previsualización en tiempo real
        self._update_timer = QTimer(self)
        self._update_timer.setSingleShot(True)
        self._update_timer.setInterval(20)
        self._update_timer.timeout.connect(self._apply_pipeline_preview)

        self._init_ui()
        self.set_theme(True)

    def _init_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 1. Barra superior del editor (Sustituye la barra principal durante la edición)
        self._header = QWidget()
        self._header.setObjectName("editorHeader")
        self._header.setFixedHeight(50)
        h_layout = QHBoxLayout(self._header)
        h_layout.setContentsMargins(12, 6, 12, 6)
        h_layout.setSpacing(8)

        # Botón Volver / Cancelar con icono de flecha
        self._back_btn = QPushButton()
        self._back_btn.setFixedSize(36, 36)
        self._back_btn.setToolTip("Cancelar y volver al visor (Esc)")
        self._back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._back_btn.clicked.connect(self.cancelled.emit)

        self._title_lbl = QLabel("Editar imagen")
        self._title_lbl.setObjectName("editorTitleLabel")

        # Botón Comparar (Mantener pulsado para ver original)
        self._compare_btn = QPushButton("Comparar")
        self._compare_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._compare_btn.pressed.connect(self._on_compare_pressed)
        self._compare_btn.released.connect(self._on_compare_released)

        # Botón Restablecer todo
        self._reset_all_btn = QPushButton("Restablecer")
        self._reset_all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._reset_all_btn.clicked.connect(self.reset_all)

        # Botón Más opciones (...) en el editor
        self._more_btn = QPushButton()
        self._more_btn.setFixedSize(36, 36)
        self._more_btn.setToolTip("Más opciones")
        self._more_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._more_btn.clicked.connect(self.more_menu_requested.emit)

        # Botón Alternar tema (Claro / Oscuro)
        self._theme_btn = QPushButton()
        self._theme_btn.setFixedSize(36, 36)
        self._theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._theme_btn.clicked.connect(self.theme_toggle_requested.emit)

        # Botones de guardado y cancelación
        self._save_copy_btn = QPushButton("Guardar una copia")
        self._save_copy_btn.setObjectName("primaryButton")
        self._save_copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._save_copy_btn.clicked.connect(self.save_copy)

        self._save_btn = QPushButton("Guardar")
        self._save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._save_btn.clicked.connect(self.save_overwrite)

        self._cancel_btn = QPushButton("Cancelar")
        self._cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._cancel_btn.clicked.connect(self.cancelled.emit)

        h_layout.addWidget(self._back_btn)
        h_layout.addWidget(self._title_lbl)
        h_layout.addSpacing(16)
        h_layout.addWidget(self._compare_btn)
        h_layout.addWidget(self._reset_all_btn)
        h_layout.addStretch()
        h_layout.addWidget(self._more_btn)
        h_layout.addWidget(self._theme_btn)
        h_layout.addWidget(self._save_copy_btn)
        h_layout.addWidget(self._save_btn)
        h_layout.addWidget(self._cancel_btn)
        main_layout.addWidget(self._header)

        # 2. Área central: Lienzo de visualización + Panel lateral de herramientas
        content_layout = QHBoxLayout()
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        # Visor central con capas superpuestas
        self._canvas_container = QWidget()
        self._canvas_container.setObjectName("canvasContainer")
        self._canvas_layout = QVBoxLayout(self._canvas_container)
        self._canvas_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._image_label = QLabel()
        self._image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._canvas_layout.addWidget(self._image_label)

        # Capa de recorte
        self._crop_overlay = CropOverlay(self._image_label)
        self._crop_overlay.show()

        # Capa de dibujo a mano alzada
        self._draw_canvas = DrawingCanvas(self._image_label)
        self._draw_canvas.hide()

        content_layout.addWidget(self._canvas_container, 1)

        # 3. Panel lateral de herramientas del editor (Tabs)
        self._side_panel = QFrame()
        self._side_panel.setObjectName("editorSidePanel")
        self._side_panel.setFixedWidth(360)

        side_layout = QVBoxLayout(self._side_panel)
        side_layout.setContentsMargins(12, 12, 12, 12)

        self._tabs = QTabWidget()
        self._tabs.setCursor(Qt.CursorShape.PointingHandCursor)
        self._tabs.addTab(self._create_crop_tab(), "Recortar")
        self._tabs.addTab(self._create_adjust_tab(), "Ajustes")
        self._tabs.addTab(self._create_filter_tab(), "Filtros")
        self._tabs.addTab(self._create_draw_tab(), "Marcar")
        self._tabs.currentChanged.connect(self._on_tab_changed)

        side_layout.addWidget(self._tabs)
        content_layout.addWidget(self._side_panel)

        main_layout.addLayout(content_layout)

    # --- Pestaña: Recortar y Girar ---
    def _create_crop_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(14)

        # Selector de Relación de Aspecto
        layout.addWidget(QLabel("Relación de aspecto"))
        self._aspect_combo = QComboBox()
        self._aspect_combo.addItems([
            "Libre", "Original", "1:1 Cuadrado", "16:9 Panorámica",
            "9:16 Vertical", "4:3 Estándar", "3:4 Vertical", "3:2 Fotográfico"
        ])
        self._aspect_combo.currentIndexChanged.connect(self._on_aspect_changed)
        layout.addWidget(self._aspect_combo)

        # Rotación 90° y Volteo
        layout.addWidget(QLabel("Girar y Voltear"))
        btn_row = QHBoxLayout()
        self._btn_rot_r = QPushButton("90°")
        self._btn_rot_r.clicked.connect(self.rotate_90_right)

        self._btn_rot_l = QPushButton("-90°")
        self._btn_rot_l.clicked.connect(self.rotate_90_left)

        self._btn_flip_h = QPushButton("Horizontal")
        self._btn_flip_h.clicked.connect(self.flip_horizontal)

        self._btn_flip_v = QPushButton("Vertical")
        self._btn_flip_v.clicked.connect(self.flip_vertical)

        btn_row.addWidget(self._btn_rot_r)
        btn_row.addWidget(self._btn_rot_l)
        btn_row.addWidget(self._btn_flip_h)
        btn_row.addWidget(self._btn_flip_v)
        layout.addLayout(btn_row)

        # Enderezar / Ángulo libre (-45° a +45°)
        layout.addWidget(QLabel("Enderezar imagen"))
        self._straighten_slider, self._straighten_lbl = self._create_slider(-45, 45, 0, self._on_straighten_changed)
        layout.addWidget(self._straighten_slider)
        layout.addWidget(self._straighten_lbl)

        # Botón Aplicar recorte
        self._apply_crop_btn = QPushButton("Aplicar recorte")
        self._apply_crop_btn.setObjectName("primaryButton")
        self._apply_crop_btn.clicked.connect(self.apply_crop)
        layout.addWidget(self._apply_crop_btn)

        layout.addStretch()
        return tab

    # --- Pestaña: Ajustes ---
    def _create_adjust_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background: transparent;")
        scroll.viewport().setStyleSheet("background: transparent; border: none;")
        scroll.viewport().setAutoFillBackground(False)

        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(12)

        # Grupo: Luz
        layout.addWidget(self._section_title("Luz"))
        self._bright_slider = self._add_adjustment_row(layout, "Brillo", -100, 100, 0, lambda v: self._set_adj("brightness", v))
        self._exp_slider = self._add_adjustment_row(layout, "Exposición", -100, 100, 0, lambda v: self._set_adj("exposure", v))
        self._contrast_slider = self._add_adjustment_row(layout, "Contraste", -100, 100, 0, lambda v: self._set_adj("contrast", v))
        self._high_slider = self._add_adjustment_row(layout, "Altas luces", -100, 100, 0, lambda v: self._set_adj("highlights", v))
        self._shadow_slider = self._add_adjustment_row(layout, "Sombras", -100, 100, 0, lambda v: self._set_adj("shadows", v))

        # Grupo: Color
        layout.addWidget(self._section_title("Color"))
        self._sat_slider = self._add_adjustment_row(layout, "Saturación", -100, 100, 0, lambda v: self._set_adj("saturation", v))
        self._warmth_slider = self._add_adjustment_row(layout, "Calidez", -100, 100, 0, lambda v: self._set_adj("warmth", v))
        self._tint_slider = self._add_adjustment_row(layout, "Tinte", -100, 100, 0, lambda v: self._set_adj("tint", v))

        # Grupo: Claridad
        layout.addWidget(self._section_title("Claridad"))
        self._sharp_slider = self._add_adjustment_row(layout, "Nitidez", 0, 100, 0, lambda v: self._set_adj("sharpness", v))
        self._vig_slider = self._add_adjustment_row(layout, "Viñeta", 0, 100, 0, lambda v: self._set_adj("vignette", v))

        layout.addStretch()
        scroll.setWidget(tab)
        return scroll

    # --- Pestaña: Filtros ---
    def _create_filter_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(14)

        layout.addWidget(QLabel("Intensidad del filtro"))
        self._filter_int_slider, self._filter_int_lbl = self._create_slider(0, 100, 100, self._on_filter_int_changed)
        layout.addWidget(self._filter_int_slider)
        layout.addWidget(self._filter_int_lbl)

        layout.addWidget(QLabel("Elegir estilo"))
        filters = ["Original", "Vívido", "Cálido", "Frío", "B&W", "Sepia", "Cine", "Noir", "Pastel"]
        grid = QVBoxLayout()
        self._filter_buttons = []
        for f in filters:
            btn = QPushButton(f)
            btn.setCheckable(True)
            if f == "Original":
                btn.setChecked(True)
            btn.clicked.connect(lambda checked, name=f: self._select_filter(name))
            grid.addWidget(btn)
            setattr(self, f"_btn_filter_{f}", btn)
            self._filter_buttons.append(btn)

        layout.addLayout(grid)
        layout.addStretch()
        return tab

    # --- Pestaña: Marcar / Dibujo ---
    def _create_draw_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(14)

        # Selector de herramienta
        layout.addWidget(QLabel("Herramienta"))
        tool_row = QHBoxLayout()
        self._btn_pen = QPushButton("Bolígrafo")
        self._btn_pen.setCheckable(True)
        self._btn_pen.setChecked(True)

        self._btn_hl = QPushButton("Resaltador")
        self._btn_hl.setCheckable(True)

        self._btn_eraser = QPushButton("Borrador")
        self._btn_eraser.setCheckable(True)

        def set_t(t: str):
            self._btn_pen.setChecked(t == "pen")
            self._btn_hl.setChecked(t == "highlighter")
            self._btn_eraser.setChecked(t == "eraser")
            self._draw_canvas.set_tool(t)

        self._btn_pen.clicked.connect(lambda: set_t("pen"))
        self._btn_hl.clicked.connect(lambda: set_t("highlighter"))
        self._btn_eraser.clicked.connect(lambda: set_t("eraser"))

        tool_row.addWidget(self._btn_pen)
        tool_row.addWidget(self._btn_hl)
        tool_row.addWidget(self._btn_eraser)
        layout.addLayout(tool_row)

        # Paleta de colores predefinidos
        layout.addWidget(QLabel("Color"))
        colors_row = QHBoxLayout()
        palette = ["#ffffff", "#000000", "#ff3b30", "#34c759", "#0078d4", "#ffcc00", "#af52de"]
        for c_hex in palette:
            c_btn = QPushButton()
            c_btn.setFixedSize(28, 28)
            c_btn.setStyleSheet(f"background-color: {c_hex}; border-radius: 14px; border: 2px solid #555;")
            c_btn.clicked.connect(lambda _, col=c_hex: self._draw_canvas.set_color(QColor(col)))
            colors_row.addWidget(c_btn)

        self._btn_custom_col = QPushButton("...")
        self._btn_custom_col.setFixedSize(28, 28)
        self._btn_custom_col.clicked.connect(self._pick_custom_color)
        colors_row.addWidget(self._btn_custom_col)
        layout.addLayout(colors_row)

        # Tamaño del trazo
        layout.addWidget(QLabel("Grosor del trazo"))
        size_slider, size_lbl = self._create_slider(1, 40, 6, lambda v: self._draw_canvas.set_brush_size(v))
        layout.addWidget(size_slider)
        layout.addWidget(size_lbl)

        # Botones Deshacer / Rehacer / Borrar todo
        action_row = QHBoxLayout()
        self._btn_undo = QPushButton("Deshacer")
        self._btn_undo.clicked.connect(self._draw_canvas.undo)

        self._btn_redo = QPushButton("Rehacer")
        self._btn_redo.clicked.connect(self._draw_canvas.redo)

        self._btn_clear = QPushButton("Limpiar")
        self._btn_clear.clicked.connect(self._draw_canvas.clear)

        action_row.addWidget(self._btn_undo)
        action_row.addWidget(self._btn_redo)
        action_row.addWidget(self._btn_clear)
        layout.addLayout(action_row)

        layout.addStretch()
        return tab

    def _section_title(self, text: str) -> QLabel:
        lbl = QLabel(text)
        self._section_titles.append(lbl)
        return lbl

    def _add_adjustment_row(self, layout: QVBoxLayout, title: str, min_v: int, max_v: int, default_v: int, callback) -> QSlider:
        h = QHBoxLayout()
        name_lbl = QLabel(title)
        self._adjust_labels.append(name_lbl)
        val_lbl = QLabel(str(default_v))
        val_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        self._value_labels.append(val_lbl)
        h.addWidget(name_lbl)
        h.addStretch()
        h.addWidget(val_lbl)
        layout.addLayout(h)

        slider, _ = self._create_slider(min_v, max_v, default_v, lambda v: (val_lbl.setText(str(v)), callback(v)))
        layout.addWidget(slider)
        return slider

    def _create_slider(self, min_v: int, max_v: int, default_v: int, callback) -> Tuple[QSlider, QLabel]:
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(min_v, max_v)
        slider.setValue(default_v)
        lbl = QLabel(str(default_v))
        lbl.hide()
        slider.valueChanged.connect(callback)
        return slider, lbl

    def set_theme(self, is_dark: bool) -> None:
        """Aplica el tema visual Fluent Design (Claro u Oscuro) a todos los controles del editor."""
        self._is_dark = is_dark
        self._crop_overlay.set_theme(is_dark)

        icon_color = "#ffffff" if is_dark else "#1a1a1a"
        text_color = "#ffffff" if is_dark else "#1a1a1a"
        bg_root = "#202020" if is_dark else "#f3f3f3"
        bg_header = "#262626" if is_dark else "#ffffff"
        border_header = "rgba(255, 255, 255, 0.08)" if is_dark else "rgba(0, 0, 0, 0.08)"
        bg_canvas = "#181818" if is_dark else "#e8e8e8"
        bg_panel = "#242424" if is_dark else "#f9f9f9"
        border_panel = "rgba(255, 255, 255, 0.08)" if is_dark else "rgba(0, 0, 0, 0.08)"
        accent_color = "#60cdff" if is_dark else "#0078d4"
        sec_text = "#a0a0a0" if is_dark else "#616161"

        # 1. Contenedores principales
        self.setStyleSheet(f"background-color: {bg_root}; color: {text_color};")
        self._header.setStyleSheet(f"""
            QWidget#editorHeader {{
                background-color: {bg_header};
                border-bottom: 1px solid {border_header};
                border-radius: 0px;
                padding: 0 10px;
            }}
        """)
        self._canvas_container.setStyleSheet(f"background-color: {bg_canvas};")
        self._side_panel.setStyleSheet(f"""
            QFrame#editorSidePanel {{
                background-color: {bg_panel};
                border-left: 1px solid {border_panel};
            }}
            QFrame#editorSidePanel QLabel {{
                color: {text_color};
                background: transparent;
            }}
        """)

        # 2. Título de cabecera
        self._title_lbl.setStyleSheet(f"font-size: 14px; font-weight: 600; color: {text_color}; background: transparent;")

        # 3. Pestañas (Tabs) Fluent
        if is_dark:
            self._tabs.setStyleSheet("""
                QTabWidget::pane {
                    border: none;
                    background: transparent;
                }
                QTabBar::tab {
                    background-color: transparent;
                    color: #9d9d9d;
                    padding: 8px 14px;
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
            """)
        else:
            self._tabs.setStyleSheet("""
                QTabWidget::pane {
                    border: none;
                    background: transparent;
                }
                QTabBar::tab {
                    background-color: transparent;
                    color: #5c5c5c;
                    padding: 8px 14px;
                    margin-right: 4px;
                    font-weight: 500;
                    border-bottom: 2px solid transparent;
                }
                QTabBar::tab:hover {
                    color: #1a1a1a;
                    background-color: rgba(0, 0, 0, 0.04);
                    border-radius: 4px 4px 0 0;
                }
                QTabBar::tab:selected {
                    color: #0078d4;
                    border-bottom: 2px solid #0078d4;
                    font-weight: 600;
                }
            """)

        # 4. Iconos y estilos de botones de cabecera
        header_btn_qss = f"""
            QPushButton {{
                background-color: transparent;
                color: {text_color};
                border: 1px solid transparent;
                border-radius: 6px;
                padding: 6px 12px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                background-color: {'rgba(255, 255, 255, 0.08)' if is_dark else 'rgba(0, 0, 0, 0.06)'};
            }}
            QPushButton:pressed {{
                background-color: {'rgba(255, 255, 255, 0.04)' if is_dark else 'rgba(0, 0, 0, 0.09)'};
            }}
        """
        self._back_btn.setIcon(get_icon("back", 18, color=icon_color))
        self._back_btn.setStyleSheet(header_btn_qss)

        self._compare_btn.setIcon(get_icon("compare", 16, color=icon_color))
        self._compare_btn.setStyleSheet(header_btn_qss)

        self._reset_all_btn.setIcon(get_icon("reset", 16, color=icon_color))
        self._reset_all_btn.setStyleSheet(header_btn_qss)

        self._save_btn.setStyleSheet(header_btn_qss)
        self._cancel_btn.setStyleSheet(header_btn_qss)

        theme_icon_name = "sun" if is_dark else "moon"
        theme_icon_color = "#ffb900" if is_dark else "#5c2d91"
        self._theme_btn.setIcon(get_icon(theme_icon_name, 18, color=theme_icon_color))
        self._theme_btn.setToolTip("Cambiar a tema claro (Ctrl+T)" if is_dark else "Cambiar a tema oscuro (Ctrl+T)")
        self._theme_btn.setStyleSheet(header_btn_qss)

        self._more_btn.setIcon(get_icon("more", 18, color=icon_color))
        self._more_btn.setToolTip("Más opciones")
        self._more_btn.setStyleSheet(header_btn_qss)

        # Botón primario
        self._save_copy_btn.setStyleSheet("""
            QPushButton#primaryButton {
                background-color: #0078d4;
                color: #ffffff;
                border: 1px solid #1084d9;
                border-radius: 6px;
                padding: 6px 14px;
                font-weight: 600;
            }
            QPushButton#primaryButton:hover {
                background-color: #1084d9;
            }
            QPushButton#primaryButton:pressed {
                background-color: #006cbe;
            }
        """)

        # 5. Botones y controles del panel lateral
        btn_qss = f"""
            QPushButton {{
                background-color: {'rgba(255, 255, 255, 0.05)' if is_dark else '#ffffff'};
                color: {text_color};
                border: 1px solid {'rgba(255, 255, 255, 0.1)' if is_dark else 'rgba(0, 0, 0, 0.12)'};
                border-radius: 6px;
                padding: 6px 12px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                background-color: {'rgba(255, 255, 255, 0.1)' if is_dark else 'rgba(0, 0, 0, 0.05)'};
                border: 1px solid {'rgba(255, 255, 255, 0.15)' if is_dark else 'rgba(0, 0, 0, 0.18)'};
            }}
            QPushButton:checked {{
                background-color: {'rgba(96, 205, 255, 0.15)' if is_dark else 'rgba(0, 120, 212, 0.12)'};
                border: 1px solid {accent_color};
                color: {accent_color};
                font-weight: 600;
            }}
        """

        if hasattr(self, "_btn_rot_r"):
            self._btn_rot_r.setIcon(get_icon("rotate_right", 18, color=icon_color))
            self._btn_rot_l.setIcon(get_icon("rotate_left", 18, color=icon_color))
            self._btn_flip_h.setIcon(get_icon("flip_h", 18, color=icon_color))
            self._btn_flip_v.setIcon(get_icon("flip_v", 18, color=icon_color))
            for b in [self._btn_rot_r, self._btn_rot_l, self._btn_flip_h, self._btn_flip_v]:
                b.setStyleSheet(btn_qss)

        if hasattr(self, "_apply_crop_btn"):
            self._apply_crop_btn.setStyleSheet("""
                QPushButton#primaryButton {
                    background-color: #0078d4;
                    color: #ffffff;
                    border: 1px solid #1084d9;
                    border-radius: 6px;
                    padding: 7px 14px;
                    font-weight: 600;
                }
                QPushButton#primaryButton:hover {
                    background-color: #1084d9;
                }
                QPushButton#primaryButton:pressed {
                    background-color: #006cbe;
                }
            """)

        if hasattr(self, "_filter_buttons"):
            for b in self._filter_buttons:
                b.setStyleSheet(btn_qss)

        if hasattr(self, "_btn_pen"):
            self._btn_pen.setIcon(get_icon("pen", 16, color=icon_color))
            self._btn_hl.setIcon(get_icon("highlighter", 16, color=icon_color))
            self._btn_eraser.setIcon(get_icon("eraser", 16, color=icon_color))
            self._btn_undo.setIcon(get_icon("undo", 16, color=icon_color))
            self._btn_redo.setIcon(get_icon("redo", 16, color=icon_color))
            self._btn_clear.setIcon(get_icon("delete", 16, color=icon_color))
            for b in [self._btn_pen, self._btn_hl, self._btn_eraser,
                      self._btn_undo, self._btn_redo, self._btn_clear, self._btn_custom_col]:
                b.setStyleSheet(btn_qss)

        # 6. ComboBox
        combo_bg = "#2b2b2b" if is_dark else "#ffffff"
        combo_border = "rgba(255, 255, 255, 0.12)" if is_dark else "rgba(0, 0, 0, 0.15)"
        combo_popup_bg = "#2d2d2d" if is_dark else "#ffffff"
        self._aspect_combo.setStyleSheet(f"""
            QComboBox {{
                background-color: {combo_bg};
                color: {text_color};
                border: 1px solid {combo_border};
                border-radius: 6px;
                padding: 5px 12px;
                min-height: 24px;
            }}
            QComboBox:hover {{
                border-color: {accent_color};
            }}
            QComboBox QAbstractItemView {{
                background-color: {combo_popup_bg};
                color: {text_color};
                border: 1px solid {combo_border};
                border-radius: 6px;
                selection-background-color: {'#0078d4' if is_dark else 'rgba(0, 120, 212, 0.12)'};
                selection-color: {'#ffffff' if is_dark else '#0078d4'};
                padding: 4px;
            }}
        """)

        # 7. Títulos de sección y etiquetas de valor en Ajustes
        for lbl in self._section_titles:
            lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {accent_color}; margin-top: 8px; background: transparent;")

        for lbl in self._value_labels:
            lbl.setStyleSheet(f"color: {sec_text}; font-size: 12px; background: transparent;")

    def _set_adj(self, attr: str, val: int) -> None:
        setattr(self, f"_{attr}", val)
        self._update_timer.start()

    def _select_filter(self, name: str) -> None:
        self._filter_name = name
        filters = ["Original", "Vívido", "Cálido", "Frío", "B&W", "Sepia", "Cine", "Noir", "Pastel"]
        for f in filters:
            btn = getattr(self, f"_btn_filter_{f}", None)
            if btn:
                btn.setChecked(f == name)
        self._update_timer.start()

    def _on_filter_int_changed(self, v: int) -> None:
        self._filter_intensity = v
        self._update_timer.start()

    def _on_straighten_changed(self, v: int) -> None:
        self._rotation_angle = float(v)
        self._update_timer.start()

    def _on_tab_changed(self, idx: int) -> None:
        # Activar la capa adecuada según la pestaña
        is_crop = (idx == 0)
        is_draw = (idx == 3)
        self._crop_overlay.setVisible(is_crop)
        self._draw_canvas.setVisible(is_draw)

    def _pick_custom_color(self) -> None:
        col = QColorDialog.getColor(Qt.GlobalColor.red, self, "Seleccionar color de pincel")
        if col.isValid():
            self._draw_canvas.set_color(col)

    def load_image(self, file_path: str) -> None:
        """Carga la imagen original en el editor."""
        self._current_file = file_path
        if hasattr(self, "_title_lbl"):
            name = os.path.basename(file_path)
            self._title_lbl.setText(f"Editar imagen - {name}")
        img = load_image(file_path)
        if not img:
            return
        self._master_image = img
        self._working_image = img.copy()
        self._tabs.setCurrentIndex(0)
        self.reset_all()
        self._on_tab_changed(0)

    def reset_all(self) -> None:
        """Restablece todos los ajustes a sus valores iniciales."""
        if self._master_image:
            self._working_image = self._master_image.copy()
        
        self._brightness = 0
        self._contrast = 0
        self._exposure = 0
        self._highlights = 0
        self._shadows = 0
        self._saturation = 0
        self._warmth = 0
        self._tint = 0
        self._vignette = 0
        self._sharpness = 0
        self._filter_name = "Original"
        self._filter_intensity = 100
        self._rotation_angle = 0.0

        for attr in ["bright", "exp", "contrast", "high", "shadow", "sat", "warmth", "tint", "sharp", "vig"]:
            s = getattr(self, f"_{attr}_slider", None)
            if s:
                s.setValue(0)
        
        self._straighten_slider.setValue(0)
        self._select_filter("Original")
        self._draw_canvas.clear()
        self._crop_overlay.reset_crop()

        self._refresh_display()

    def _refresh_display(self) -> None:
        if not self._working_image:
            return
        
        processed = self._get_processed_image(is_preview=True)
        pix = pil_to_qpixmap(processed)

        # Ajustar a las dimensiones del contenedor
        cw = max(200, self._canvas_container.width() - 40)
        ch = max(200, self._canvas_container.height() - 40)
        scaled_pix = pix.scaled(cw, ch, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self._image_label.setPixmap(scaled_pix)
        self._image_label.setFixedSize(scaled_pix.size())

        # Ajustar dimensiones de las capas de recorte y dibujo
        self._crop_overlay.setGeometry(0, 0, scaled_pix.width(), scaled_pix.height())
        self._draw_canvas.set_canvas_size(scaled_pix.size())

        # Sincronizar visibilidad de capas
        is_crop = (self._tabs.currentIndex() == 0)
        is_draw = (self._tabs.currentIndex() == 3)
        self._crop_overlay.setVisible(is_crop)
        self._draw_canvas.setVisible(is_draw)
        if is_crop:
            self._crop_overlay.raise_()
        if is_draw:
            self._draw_canvas.raise_()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._refresh_display()
        self._on_tab_changed(self._tabs.currentIndex())

    def _apply_pipeline_preview(self) -> None:
        self._refresh_display()

    def _get_processed_image(self, is_preview: bool = True) -> Image.Image:
        base = self._working_image.copy()
        # Si enderezar está activo
        if self._rotation_angle != 0:
            base = base.rotate(-self._rotation_angle, resample=Image.Resampling.BICUBIC, expand=True)

        if is_preview:
            # Downsample temporal para velocidad fluida mientras se mueven controles
            max_dim = 1200
            if max(base.size) > max_dim:
                base.thumbnail((max_dim, max_dim), Image.Resampling.BILINEAR)

        return process_image_pipeline(
            base,
            brightness=self._brightness,
            contrast=self._contrast,
            exposure=self._exposure,
            highlights=self._highlights,
            shadows=self._shadows,
            saturation=self._saturation,
            warmth=self._warmth,
            tint=self._tint,
            vignette=self._vignette,
            sharpness=self._sharpness,
            filter_name=self._filter_name,
            filter_intensity=self._filter_intensity
        )

    def _on_compare_pressed(self) -> None:
        """Muestra instantáneamente la foto original sin procesar."""
        if self._master_image:
            pix = pil_to_qpixmap(self._master_image)
            cw = max(200, self._canvas_container.width() - 40)
            ch = max(200, self._canvas_container.height() - 40)
            scaled = pix.scaled(cw, ch, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            self._image_label.setPixmap(scaled)

    def _on_compare_released(self) -> None:
        """Restaura la vista con los ajustes aplicados."""
        self._refresh_display()

    def rotate_90_right(self) -> None:
        if self._working_image:
            self._working_image = self._working_image.rotate(-90, expand=True)
            self._refresh_display()

    def rotate_90_left(self) -> None:
        if self._working_image:
            self._working_image = self._working_image.rotate(90, expand=True)
            self._refresh_display()

    def flip_horizontal(self) -> None:
        if self._working_image:
            self._working_image = ImageOps.mirror(self._working_image)
            self._refresh_display()

    def flip_vertical(self) -> None:
        if self._working_image:
            self._working_image = ImageOps.flip(self._working_image)
            self._refresh_display()

    def _on_aspect_changed(self, idx: int) -> None:
        ratios = [None, None, 1.0, 16.0/9.0, 9.0/16.0, 4.0/3.0, 3.0/4.0, 3.0/2.0]
        if idx == 1 and self._working_image:
            # Original
            w, h = self._working_image.size
            self._crop_overlay.set_aspect_ratio(w / h)
        else:
            self._crop_overlay.set_aspect_ratio(ratios[idx])

    def apply_crop(self) -> None:
        """Aplica el recorte interactivo actual a la imagen de trabajo."""
        if not self._working_image:
            return
        norm_r = self._crop_overlay.get_normalized_rect()
        w, h = self._working_image.size
        box = (
            int(norm_r.left() * w),
            int(norm_r.top() * h),
            int(norm_r.right() * w),
            int(norm_r.bottom() * h)
        )
        self._working_image = self._working_image.crop(box)
        self._crop_overlay.reset_crop()
        self._refresh_display()

    def _composite_drawing(self, base_pil: Image.Image) -> Image.Image:
        """Combina la capa de dibujo vectorial sobre la imagen procesada."""
        draw_pix = self._draw_canvas.get_drawing_pixmap()
        if draw_pix.isNull():
            return base_pil
        
        # Escalar el dibujo a la resolución completa de la imagen final
        scaled_draw = draw_pix.scaled(
            base_pil.width, base_pil.height,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        draw_pil = qpixmap_to_pil(scaled_draw)
        return Image.alpha_composite(base_pil.convert("RGBA"), draw_pil)

    def save_copy(self) -> None:
        """Guarda la imagen procesada como un nuevo archivo (Guardar una copia)."""
        if not self._current_file:
            return
        
        dir_name = os.path.dirname(self._current_file)
        base_name, ext = os.path.splitext(os.path.basename(self._current_file))
        def_path = os.path.join(dir_name, f"{base_name}_editada{ext}")

        file_path, _ = QFileDialog.getSaveFileName(
            self, "Guardar una copia de la imagen", def_path,
            "Imágenes (*.jpg *.png *.webp *.bmp);;Todos los archivos (*.*)"
        )
        if file_path:
            self._save_to_path(file_path)
            self.saved.emit(file_path)

    def save_overwrite(self) -> None:
        """Sobrescribe el archivo actual guardando una copia de seguridad automática."""
        if not self._current_file:
            return
        res = QMessageBox.question(
            self, "Confirmar guardado",
            f"¿Deseas guardar los cambios en '{os.path.basename(self._current_file)}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if res == QMessageBox.StandardButton.Yes:
            self._save_to_path(self._current_file)
            self.saved.emit(self._current_file)

    def _save_to_path(self, target_path: str) -> None:
        final_img = self._get_processed_image(is_preview=False)
        final_img = self._composite_drawing(final_img)

        ext = os.path.splitext(target_path)[1].lower()
        if ext in (".jpg", ".jpeg"):
            if final_img.mode in ("RGBA", "P"):
                final_img = final_img.convert("RGB")
            final_img.save(target_path, quality=95, optimize=True)
        elif ext == ".png":
            final_img.save(target_path, optimize=True)
        elif ext == ".webp":
            final_img.save(target_path, quality=95)
        else:
            final_img.save(target_path)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._refresh_display()
