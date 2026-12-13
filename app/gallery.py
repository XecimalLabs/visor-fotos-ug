"""
Vista de Galería / Explorador en cuadrícula responsiva estilo Windows 11 Fotos.
Soporta navegación recursiva por subcarpetas, búsqueda en tiempo real,
ordenamiento inteligente, carga asíncrona de miniaturas y modo claro/oscuro.
"""

from typing import List, Optional, Dict
import os
from PIL import Image, ImageOps
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QComboBox, QScrollArea, QFrame, QFileDialog,
    QGridLayout, QSizePolicy
)
from PyQt6.QtGui import QPixmap, QImage, QPainter, QColor, QMouseEvent, QCursor
from PyQt6.QtCore import Qt, pyqtSignal, QSize, QRunnable, QThreadPool, QObject, QTimer
from app.icons import get_icon, get_pixmap
from app.image_ops import is_image_file, pil_to_qimage, pil_to_qpixmap, format_file_size

GRID_THUMB_SIZE = 160

class GalleryWorkerSignals(QObject):
    finished = pyqtSignal(str, QImage)

class GalleryThumbWorker(QRunnable):
    def __init__(self, file_path: str):
        super().__init__()
        self.file_path = file_path
        self.signals = GalleryWorkerSignals()

    def run(self) -> None:
        try:
            with Image.open(self.file_path) as img:
                img = ImageOps.exif_transpose(img)
                # Convertir modos especiales a RGB/RGBA para evitar errores de color
                if img.mode not in ("RGB", "RGBA"):
                    img = img.convert("RGBA" if "transparency" in img.info or img.mode in ("P", "PA", "LA") else "RGB")
                img.thumbnail((GRID_THUMB_SIZE * 2, GRID_THUMB_SIZE * 2), Image.Resampling.BILINEAR)
                qimage = pil_to_qimage(img)
                self.signals.finished.emit(self.file_path, qimage)
        except Exception:
            pass

class FolderCard(QFrame):
    """Tarjeta de subcarpeta con diseño Windows 11 Fluent."""
    clicked = pyqtSignal(str)

    def __init__(self, folder_path: str, is_dark: bool = True, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.folder_path = folder_path
        self._is_dark = is_dark
        self.setFixedSize(GRID_THUMB_SIZE + 12, 58)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(10)

        self._icon_lbl = QLabel()
        self._icon_lbl.setStyleSheet("background: transparent;")

        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(2)

        self._name_lbl = QLabel(os.path.basename(folder_path) or folder_path)
        self._name_lbl.setStyleSheet("font-size: 12px; font-weight: 600; background: transparent;")
        self._name_lbl.setToolTip(folder_path)

        count_str = "Carpeta"
        try:
            items = len([e for e in os.scandir(folder_path) if not e.name.startswith(".")])
            count_str = f"{items} elementos"
        except Exception:
            pass

        self._count_lbl = QLabel(count_str)
        self._count_lbl.setStyleSheet("font-size: 11px; background: transparent;")

        text_layout.addWidget(self._name_lbl)
        text_layout.addWidget(self._count_lbl)

        layout.addWidget(self._icon_lbl)
        layout.addLayout(text_layout)
        layout.addStretch()

        self.update_style(is_dark)

    def update_style(self, is_dark: bool) -> None:
        self._is_dark = is_dark
        folder_col = "#60cdff" if is_dark else "#0078d4"
        self._icon_lbl.setPixmap(get_pixmap("folder", 26, folder_col))
        bg = "rgba(255, 255, 255, 0.04)" if is_dark else "#ffffff"
        bg_hover = "rgba(255, 255, 255, 0.09)" if is_dark else "rgba(0, 120, 212, 0.08)"
        border = "rgba(255, 255, 255, 0.07)" if is_dark else "rgba(0, 0, 0, 0.08)"
        self.setStyleSheet(f"""
            FolderCard {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: 8px;
            }}
            FolderCard:hover {{
                background-color: {bg_hover};
                border: 1px solid rgba(96, 205, 255, 0.6);
            }}
        """)
        text_color = "#ffffff" if is_dark else "#1a1a1a"
        sub_color = "#9d9d9d" if is_dark else "#616161"
        self._name_lbl.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {text_color}; background: transparent;")
        self._count_lbl.setStyleSheet(f"font-size: 11px; color: {sub_color}; background: transparent;")

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.folder_path)
            event.accept()
        else:
            super().mousePressEvent(event)


class GalleryCard(QFrame):
    """Tarjeta individual para cada fotografía en la cuadrícula."""
    clicked = pyqtSignal(str)

    def __init__(self, file_path: str, is_dark: bool = True, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.file_path = file_path
        self._is_dark = is_dark
        self.setFixedSize(GRID_THUMB_SIZE + 12, GRID_THUMB_SIZE + 32)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        self._thumb_lbl = QLabel()
        self._thumb_lbl.setFixedSize(GRID_THUMB_SIZE, GRID_THUMB_SIZE)
        self._thumb_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._thumb_lbl.setStyleSheet("background-color: transparent; border-radius: 6px;")
        self._thumb_lbl.setScaledContents(False)

        self._name_lbl = QLabel(os.path.basename(file_path))
        self._name_lbl.setWordWrap(False)
        self._name_lbl.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)
        self._name_lbl.setToolTip(os.path.basename(file_path))
        self._name_lbl.setMaximumWidth(GRID_THUMB_SIZE)

        layout.addWidget(self._thumb_lbl)
        layout.addWidget(self._name_lbl)

        self.update_style(is_dark)

    def update_style(self, is_dark: bool) -> None:
        self._is_dark = is_dark
        bg = "rgba(255, 255, 255, 0.04)" if is_dark else "#ffffff"
        bg_hover = "rgba(255, 255, 255, 0.09)" if is_dark else "rgba(0, 120, 212, 0.08)"
        border = "rgba(255, 255, 255, 0.07)" if is_dark else "rgba(0, 0, 0, 0.08)"
        self.setStyleSheet(f"""
            GalleryCard {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: 8px;
            }}
            GalleryCard:hover {{
                background-color: {bg_hover};
                border: 1px solid rgba(96, 205, 255, 0.6);
            }}
        """)
        text_color = "#e0e0e0" if is_dark else "#1a1a1a"
        self._name_lbl.setStyleSheet(f"color: {text_color}; font-size: 11px; font-weight: 500; background: transparent; padding: 0px;")

    def set_thumbnail(self, pixmap: QPixmap) -> None:
        scaled = pixmap.scaled(
            GRID_THUMB_SIZE, GRID_THUMB_SIZE,
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation
        )
        self._thumb_lbl.setPixmap(scaled)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.file_path)
            event.accept()
        else:
            super().mousePressEvent(event)


class GalleryView(QWidget):
    photo_opened = pyqtSignal(str)
    folder_changed = pyqtSignal(str)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._is_dark = True
        self.setStyleSheet("background-color: #202020;")

        self._all_files: List[str] = []
        self._subfolders: List[str] = []
        self._filtered_files: List[str] = []
        self._current_folder: str = ""
        self._thumb_cache: Dict[str, QPixmap] = {}
        self._cards: Dict[str, GalleryCard] = {}
        self._folder_cards: List[FolderCard] = []
        self._thread_pool = QThreadPool.globalInstance()

        self._init_ui()

    def _init_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 16, 20, 16)
        main_layout.setSpacing(14)

        # Barra de navegación superior de la galería
        top_bar = QHBoxLayout()
        top_bar.setSpacing(10)

        # Botón Subir a carpeta superior (Up folder)
        self._btn_up = QPushButton()
        self._btn_up.setIcon(get_icon("up_folder", 16))
        self._btn_up.setToolTip("Subir a la carpeta superior (Alt + Flecha Arriba)")
        self._btn_up.setFixedSize(34, 34)
        self._btn_up.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_up.clicked.connect(self._go_up_folder)
        top_bar.addWidget(self._btn_up)

        # Título de la carpeta actual
        self._folder_title = QLabel("Galería de fotos")
        self._folder_title.setObjectName("titleLabel")
        self._folder_title.setStyleSheet("font-size: 18px; font-weight: 600; color: #ffffff;")

        # Contador de fotos y carpetas
        self._count_lbl = QLabel("0 fotos")
        self._count_lbl.setObjectName("secondaryLabel")
        self._count_lbl.setStyleSheet("color: #9d9d9d; font-size: 13px; margin-left: 4px;")

        top_bar.addWidget(self._folder_title)
        top_bar.addWidget(self._count_lbl)
        top_bar.addStretch()

        # Buscador en tiempo real
        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("Buscar fotos...")
        self._search_input.setFixedWidth(200)
        self._search_input.textChanged.connect(self._on_search_changed)

        # Selector de ordenamiento
        self._sort_combo = QComboBox()
        self._sort_combo.addItems([
            "Fecha (Más reciente)", "Fecha (Más antigua)",
            "Nombre (A-Z)", "Nombre (Z-A)",
            "Tamaño (Mayor a menor)"
        ])
        self._sort_combo.currentIndexChanged.connect(self._on_sort_changed)

        # Botón Abrir carpeta
        self._btn_open_folder = QPushButton("Abrir carpeta")
        self._btn_open_folder.setIcon(get_icon("folder", 16, "#ffffff" if self._is_dark else "#1a1a1a"))
        self._btn_open_folder.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_open_folder.clicked.connect(self._browse_folder)

        top_bar.addWidget(self._search_input)
        top_bar.addWidget(self._sort_combo)
        top_bar.addWidget(self._btn_open_folder)

        main_layout.addLayout(top_bar)

        # Área de desplazamiento para subcarpetas y cuadrícula
        self._scroll_area = QScrollArea()
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll_area.setStyleSheet("background: transparent; border: none;")
        if self._scroll_area.viewport():
            self._scroll_area.viewport().setStyleSheet("background: transparent; border: none;")

        self._container = QWidget()
        self._container.setStyleSheet("background: transparent;")
        self._container_layout = QVBoxLayout(self._container)
        self._container_layout.setContentsMargins(0, 4, 0, 16)
        self._container_layout.setSpacing(16)

        # 1. Sección de Subcarpetas
        self._folders_section = QWidget()
        self._folders_section.setStyleSheet("background: transparent;")
        self._folders_vbox = QVBoxLayout(self._folders_section)
        self._folders_vbox.setContentsMargins(0, 0, 0, 0)
        self._folders_vbox.setSpacing(8)

        self._folders_header = QLabel("Carpetas")
        self._folders_header.setStyleSheet("font-size: 14px; font-weight: 600; color: #60cdff; background: transparent;")
        self._folders_vbox.addWidget(self._folders_header)

        self._folders_grid = QGridLayout()
        self._folders_grid.setContentsMargins(0, 0, 0, 0)
        self._folders_grid.setSpacing(10)
        self._folders_grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._folders_vbox.addLayout(self._folders_grid)

        self._container_layout.addWidget(self._folders_section)

        # 2. Sección de Fotografías
        self._photos_section = QWidget()
        self._photos_section.setStyleSheet("background: transparent;")
        self._photos_vbox = QVBoxLayout(self._photos_section)
        self._photos_vbox.setContentsMargins(0, 0, 0, 0)
        self._photos_vbox.setSpacing(8)

        self._photos_header = QLabel("Fotos")
        self._photos_header.setStyleSheet("font-size: 14px; font-weight: 600; color: #60cdff; background: transparent;")
        self._photos_vbox.addWidget(self._photos_header)

        self._grid_layout = QGridLayout()
        self._grid_layout.setContentsMargins(0, 0, 0, 0)
        self._grid_layout.setSpacing(12)
        self._grid_layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._photos_vbox.addLayout(self._grid_layout)

        self._container_layout.addWidget(self._photos_section)
        self._container_layout.addStretch()

        self._scroll_area.setWidget(self._container)
        main_layout.addWidget(self._scroll_area)

    def set_theme(self, is_dark: bool) -> None:
        """Aplica el tema claro u oscuro a la galería."""
        self._is_dark = is_dark
        bg = "#202020" if is_dark else "#f3f3f3"
        self.setStyleSheet(f"background-color: {bg};")
        title_color = "#ffffff" if is_dark else "#1a1a1a"
        sub_color = "#9d9d9d" if is_dark else "#616161"
        header_color = "#60cdff" if is_dark else "#0078d4"

        self._folder_title.setStyleSheet(f"font-size: 18px; font-weight: 600; color: {title_color};")
        self._count_lbl.setStyleSheet(f"color: {sub_color}; font-size: 13px; margin-left: 4px;")
        self._folders_header.setStyleSheet(f"font-size: 14px; font-weight: 600; color: {header_color}; background: transparent;")
        self._photos_header.setStyleSheet(f"font-size: 14px; font-weight: 600; color: {header_color}; background: transparent;")

        self._btn_up.setIcon(get_icon("up_folder", 16, title_color))
        if hasattr(self, "_btn_open_folder"):
            self._btn_open_folder.setIcon(get_icon("folder", 16, title_color))

        for card in self._folder_cards:
            card.update_style(is_dark)
        for card in self._cards.values():
            card.update_style(is_dark)

    def load_folder(self, folder_path: str) -> None:
        """Carga y muestra todas las subcarpetas e imágenes de la ruta indicada."""
        norm_path = os.path.abspath(folder_path)
        if not os.path.exists(norm_path):
            return

        self._current_folder = norm_path
        self._folder_title.setText(os.path.basename(norm_path) or norm_path)

        # Actualizar botón de subir nivel
        parent_dir = os.path.dirname(self._current_folder)
        can_go_up = bool(parent_dir and parent_dir != self._current_folder and os.path.exists(parent_dir))
        self._btn_up.setEnabled(can_go_up)

        subfolders = []
        files = []
        try:
            for entry in os.scandir(norm_path):
                try:
                    if entry.is_dir() and not entry.name.startswith("."):
                        subfolders.append(os.path.abspath(entry.path))
                    elif entry.is_file() and is_image_file(entry.name):
                        files.append(os.path.abspath(entry.path))
                except PermissionError:
                    continue
        except Exception as e:
            print(f"Error explorando carpeta {folder_path}: {e}")

        # Ordenar subcarpetas por nombre
        subfolders.sort(key=lambda x: os.path.basename(x).lower())
        self._subfolders = subfolders
        self._all_files = files

        self._apply_filter_and_sort()

    def _go_up_folder(self) -> None:
        """Navega a la carpeta padre."""
        if not self._current_folder:
            return
        parent_dir = os.path.dirname(self._current_folder)
        if parent_dir and parent_dir != self._current_folder and os.path.exists(parent_dir):
            self.load_folder(parent_dir)
            self.folder_changed.emit(parent_dir)

    def _browse_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Seleccionar carpeta de fotos", self._current_folder or "")
        if folder:
            self.load_folder(folder)
            self.folder_changed.emit(folder)

    def _on_search_changed(self, query: str) -> None:
        self._apply_filter_and_sort()

    def _on_sort_changed(self, idx: int) -> None:
        self._apply_filter_and_sort()

    def _apply_filter_and_sort(self) -> None:
        query = self._search_input.text().strip().lower()
        if query:
            filtered = [f for f in self._all_files if query in os.path.basename(f).lower()]
            filtered_folders = [f for f in self._subfolders if query in os.path.basename(f).lower()]
        else:
            filtered = list(self._all_files)
            filtered_folders = list(self._subfolders)

        sort_idx = self._sort_combo.currentIndex()
        if sort_idx == 0:  # Fecha más reciente
            filtered.sort(key=lambda x: os.path.getmtime(x) if os.path.exists(x) else 0, reverse=True)
        elif sort_idx == 1:  # Fecha más antigua
            filtered.sort(key=lambda x: os.path.getmtime(x) if os.path.exists(x) else 0)
        elif sort_idx == 2:  # Nombre A-Z
            filtered.sort(key=lambda x: os.path.basename(x).lower())
        elif sort_idx == 3:  # Nombre Z-A
            filtered.sort(key=lambda x: os.path.basename(x).lower(), reverse=True)
        elif sort_idx == 4:  # Tamaño mayor
            filtered.sort(key=lambda x: os.path.getsize(x) if os.path.exists(x) else 0, reverse=True)

        self._filtered_files = filtered

        # Actualizar etiqueta de conteo
        parts = []
        if filtered_folders:
            parts.append(f"{len(filtered_folders)} {'carpetas' if len(filtered_folders) != 1 else 'carpeta'}")
        parts.append(f"{len(filtered)} {'fotos' if len(filtered) != 1 else 'foto'}")
        self._count_lbl.setText(" • ".join(parts))

        self._rebuild_grid(filtered_folders)

    def _rebuild_grid(self, filtered_folders: Optional[List[str]] = None) -> None:
        if filtered_folders is None:
            query = self._search_input.text().strip().lower()
            if query:
                filtered_folders = [f for f in self._subfolders if query in os.path.basename(f).lower()]
            else:
                filtered_folders = list(self._subfolders)

        # 1. Limpiar subcarpetas
        while self._folders_grid.count() > 0:
            item = self._folders_grid.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        self._folder_cards.clear()

        # 2. Limpiar fotos
        while self._grid_layout.count() > 0:
            item = self._grid_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        self._cards.clear()

        # Determinar el ancho disponible real considerando márgenes y estado de renderizado
        vp_w = self._scroll_area.viewport().width() if (self._scroll_area and self._scroll_area.viewport()) else 0
        if vp_w > 200:
            area_width = vp_w - 20
        elif self.width() > 200:
            area_width = self.width() - 40
        else:
            win_w = self.window().width() if self.window() else 1200
            area_width = max(800, win_w - 60)

        # Población de Subcarpetas
        if filtered_folders:
            self._folders_section.show()
            cols_folders = max(1, area_width // (GRID_THUMB_SIZE + 24))
            for idx, folder_p in enumerate(filtered_folders):
                r = idx // cols_folders
                c = idx % cols_folders
                f_card = FolderCard(folder_p, is_dark=self._is_dark)
                f_card.clicked.connect(self._on_subfolder_clicked)
                self._folders_grid.addWidget(f_card, r, c)
                self._folder_cards.append(f_card)
        else:
            self._folders_section.hide()

        # Población de Fotos
        if self._filtered_files:
            self._photos_section.show()
            cols_photos = max(1, area_width // (GRID_THUMB_SIZE + 24))
            for idx, file_path in enumerate(self._filtered_files):
                r = idx // cols_photos
                c = idx % cols_photos
                card = GalleryCard(file_path, is_dark=self._is_dark)
                card.clicked.connect(self.photo_opened.emit)
                self._grid_layout.addWidget(card, r, c)
                self._cards[file_path] = card

                # Cargar de caché o asíncronamente
                if file_path in self._thumb_cache:
                    card.set_thumbnail(self._thumb_cache[file_path])
                else:
                    worker = GalleryThumbWorker(file_path)
                    worker.signals.finished.connect(self._on_thumb_ready)
                    self._thread_pool.start(worker)
        else:
            if not filtered_folders:
                self._photos_section.show()
                empty_lbl = QLabel("No hay imágenes en esta carpeta")
                empty_lbl.setStyleSheet("color: #888888; font-size: 14px; margin: 30px;")
                self._grid_layout.addWidget(empty_lbl, 0, 0)
            else:
                self._photos_section.hide()

    def _on_subfolder_clicked(self, subfolder_path: str) -> None:
        """Al hacer clic en una subcarpeta, navega directamente a ella."""
        self.load_folder(subfolder_path)
        self.folder_changed.emit(subfolder_path)

    def _on_thumb_ready(self, file_path: str, qimage: QImage) -> None:
        pixmap = QPixmap.fromImage(qimage)
        self._thumb_cache[file_path] = pixmap
        if file_path in self._cards:
            self._cards[file_path].set_thumbnail(pixmap)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        # Asegurar cálculo con dimensiones definitivas tras el primer pase de diseño
        QTimer.singleShot(0, self._rebuild_grid)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._rebuild_grid()
