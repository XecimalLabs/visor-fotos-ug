"""
Ventana Principal de Fotos estilo Windows 11 Fluent Design.
Orquesta el Visor de Fotos, la Galería, la Tira de Miniaturas (Filmstrip),
el Panel de Información EXIF, el Editor Integrado y la Presentación de Diapositivas.
"""

import os
import sys
import json
import ctypes
from ctypes import wintypes, Structure, byref
from typing import List, Optional, Set

from PIL import Image, ImageOps

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QToolButton, QStackedWidget, QFileDialog,
    QMessageBox, QMenu, QFrame, QApplication, QButtonGroup,
    QSizePolicy
)
from PyQt6.QtGui import (
    QIcon, QPixmap, QKeySequence, QShortcut, QAction, QPainter,
    QDragEnterEvent, QDropEvent, QDesktopServices
)
from PyQt6.QtCore import Qt, QSize, pyqtSignal, QTimer, QPoint, QUrl
from PyQt6.QtPrintSupport import QPrinter, QPrintDialog

from app import COLLABORATE_URL
from app.theme import DARK_STYLESHEET, LIGHT_STYLESHEET, apply_windows_dark_titlebar
from app.icons import get_icon, get_pixmap
from app.image_ops import (
    is_image_file, load_image, pil_to_qpixmap, SUPPORTED_EXTENSIONS
)
from app.viewer import PhotoViewer
from app.gallery import GalleryView
from app.info_panel import InfoPanel
from app.slideshow import SlideshowDialog
from app.editor import PhotoEditor
from app.resize_dialog import ResizeDialog
from app.about_dialog import AboutDialog

# Estructura para mover a la papelera nativa de Windows
class SHFILEOPSTRUCTW(Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("wFunc", wintypes.UINT),
        ("pFrom", wintypes.LPCWSTR),
        ("pTo", wintypes.LPCWSTR),
        ("fFlags", wintypes.WORD),
        ("fAnyOperationsAborted", wintypes.BOOL),
        ("hNameMappings", wintypes.LPVOID),
        ("lpszProgressTitle", wintypes.LPCWSTR),
    ]

def send_to_windows_recycle_bin(file_path: str) -> bool:
    """Mueve el archivo a la Papelera de reciclaje de Windows con soporte de deshacer."""
    if sys.platform == "win32":
        try:
            FO_DELETE = 3
            FOF_ALLOWUNDO = 0x0040
            FOF_NOCONFIRMATION = 0x0010
            FOF_SILENT = 0x0004

            path_double_null = os.path.abspath(file_path) + "\0\0"
            fileop = SHFILEOPSTRUCTW()
            fileop.hwnd = None
            fileop.wFunc = FO_DELETE
            fileop.pFrom = path_double_null
            fileop.pTo = None
            fileop.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT
            fileop.fAnyOperationsAborted = False
            fileop.hNameMappings = None
            fileop.lpszProgressTitle = None

            res = ctypes.windll.shell32.SHFileOperationW(byref(fileop))
            return res == 0 and not fileop.fAnyOperationsAborted
        except Exception as e:
            print(f"Error con SHFileOperationW: {e}")
    try:
        os.remove(file_path)
        return True
    except Exception as e:
        print(f"Error borrando archivo: {e}")
        return False


class MainWindow(QMainWindow):
    def __init__(self, initial_path: Optional[str] = None):
        super().__init__()
        self.setWindowTitle("Fotos UG")
        self.resize(1200, 800)
        self.setMinimumSize(850, 550)

        # Configurar icono de la aplicación
        app_icon = get_icon("gallery", 64, "#60cdff")
        self.setWindowIcon(app_icon)

        # Aplicar tema visual Fluent oscuro inicialmente
        self._is_dark_theme = True
        self.setStyleSheet(DARK_STYLESHEET)

        # Estado del explorador y visor
        self._current_folder: str = ""
        self._folder_files: List[str] = []
        self._current_index: int = -1
        self._current_file: Optional[str] = None
        self._current_zoom: float = 100.0
        self._favorites: Set[str] = self._load_favorites()

        # Configuración de interfaz
        self._separators = []
        self._init_ui()
        self._setup_shortcuts()

        # Habilitar arrastrar y soltar
        self.setAcceptDrops(True)

        # Determinar ubicación inicial
        if initial_path and os.path.exists(initial_path):
            if os.path.isdir(initial_path):
                self.open_folder(initial_path)
                self.show_gallery()
            elif is_image_file(initial_path):
                folder = os.path.dirname(os.path.abspath(initial_path))
                self.open_folder(folder)
                self.open_photo(os.path.abspath(initial_path))
        else:
            # Por defecto, carpeta Imágenes del usuario o directorio actual
            pictures_dir = os.path.expanduser("~/Pictures")
            if os.path.exists(pictures_dir):
                self.open_folder(pictures_dir)
            else:
                self.open_folder(os.path.abspath("."))
            self.show_gallery()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        # Aplicar modo oscuro a la barra de título nativa DWM de Windows 11
        try:
            apply_windows_dark_titlebar(int(self.winId()), dark=self._is_dark_theme)
        except Exception:
            pass
        if hasattr(self, "_gallery_view"):
            QTimer.singleShot(0, self._gallery_view._rebuild_grid)

    # -------------------------------------------------------------
    # Construcción de la Interfaz
    # -------------------------------------------------------------
    def _init_ui(self) -> None:
        central = QWidget(self)
        central.setObjectName("centralWidget")
        self.setCentralWidget(central)

        main_vbox = QVBoxLayout(central)
        main_vbox.setContentsMargins(0, 0, 0, 0)
        main_vbox.setSpacing(0)

        # 1. Barra de comandos superior Fluent
        self._top_bar = self._create_top_bar()
        main_vbox.addWidget(self._top_bar)

        # 2. Contenedor apilado (Galería, Visor, Editor)
        self._stack = QStackedWidget(self)

        # Página 0: Galería
        self._gallery_view = GalleryView(self)
        self._gallery_view.photo_opened.connect(self.open_photo)
        self._gallery_view.folder_changed.connect(self._on_gallery_folder_changed)
        self._stack.addWidget(self._gallery_view)

        # Página 1: Visor de fotos interactivo
        self._viewer_page = self._create_viewer_page()
        self._stack.addWidget(self._viewer_page)

        # Página 2: Editor integrado
        self._editor_view = PhotoEditor(self)
        self._editor_view.saved.connect(self._on_editor_saved)
        self._editor_view.cancelled.connect(self.show_viewer)
        self._editor_view.theme_toggle_requested.connect(self.toggle_theme)
        self._editor_view.more_menu_requested.connect(self._show_more_menu_from_editor)
        self._stack.addWidget(self._editor_view)

        main_vbox.addWidget(self._stack)

    def _create_top_bar(self) -> QWidget:
        bar = QWidget(self)
        bar.setObjectName("topBar")
        bar.setFixedHeight(50)
        bar.setStyleSheet("""
            QWidget#topBar {
                background-color: #262626;
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 0px;
                padding: 0 10px;
            }
        """)

        layout = QHBoxLayout(bar)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(6)

        # Botón Volver a la Galería (visible en Visor / Editor)
        self._btn_back = QPushButton(bar)
        self._btn_back.setIcon(get_icon("back", 18))
        self._btn_back.setToolTip("Volver a la galería (Esc)")
        self._btn_back.setFixedSize(36, 36)
        self._btn_back.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_back.clicked.connect(self.show_gallery)
        layout.addWidget(self._btn_back)

        # Nombre de la foto en la barra superior (estilo Windows 11 Fotos)
        self._lbl_photo_name = QLabel("", bar)
        self._lbl_photo_name.setStyleSheet("""
            font-size: 13px;
            font-weight: 600;
            color: #ffffff;
            margin-left: 6px;
            margin-right: 10px;
            background: transparent;
        """)
        self._lbl_photo_name.hide()
        layout.addWidget(self._lbl_photo_name)

        # Título / Pestañas de modo Galería
        self._gallery_tabs_widget = QWidget(bar)
        g_layout = QHBoxLayout(self._gallery_tabs_widget)
        g_layout.setContentsMargins(0, 0, 0, 0)
        g_layout.setSpacing(4)

        self._btn_nav_all = QPushButton("Todas las fotos", self._gallery_tabs_widget)
        self._btn_nav_all.setCheckable(True)
        self._btn_nav_all.setChecked(True)
        self._btn_nav_all.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_nav_all.clicked.connect(self._filter_all_photos)

        self._btn_nav_fav = QPushButton("Favoritos", self._gallery_tabs_widget)
        self._btn_nav_fav.setCheckable(True)
        self._btn_nav_fav.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_nav_fav.clicked.connect(self._filter_favorites)

        self._nav_group = QButtonGroup(self)
        self._nav_group.addButton(self._btn_nav_all)
        self._nav_group.addButton(self._btn_nav_fav)

        g_layout.addWidget(self._btn_nav_all)
        g_layout.addWidget(self._btn_nav_fav)
        layout.addWidget(self._gallery_tabs_widget)

        # Controles centrales del Visor (Zoom, Rotación, Favorito, Borrar, etc.)
        self._viewer_controls_widget = QWidget(bar)
        vc_layout = QHBoxLayout(self._viewer_controls_widget)
        vc_layout.setContentsMargins(0, 0, 0, 0)
        vc_layout.setSpacing(4)

        # Controles de Zoom
        self._btn_zoom_out = QPushButton(bar)
        self._btn_zoom_out.setIcon(get_icon("zoom_out", 18))
        self._btn_zoom_out.setToolTip("Alejar (-)")
        self._btn_zoom_out.setFixedSize(34, 34)
        self._btn_zoom_out.clicked.connect(self._viewer_zoom_out)

        self._lbl_zoom = QLabel("100%", bar)
        self._lbl_zoom.setFixedWidth(46)
        self._lbl_zoom.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_zoom.setStyleSheet("font-size: 12px; font-weight: 500; color: #d0d0d0;")

        self._btn_zoom_in = QPushButton(bar)
        self._btn_zoom_in.setIcon(get_icon("zoom_in", 18))
        self._btn_zoom_in.setToolTip("Acercar (+)")
        self._btn_zoom_in.setFixedSize(34, 34)
        self._btn_zoom_in.clicked.connect(self._viewer_zoom_in)

        self._btn_zoom_fit = QPushButton(bar)
        self._btn_zoom_fit.setIcon(get_icon("zoom_fit", 18))
        self._btn_zoom_fit.setToolTip("Ajustar a la ventana (Ctrl+0)")
        self._btn_zoom_fit.setFixedSize(34, 34)
        self._btn_zoom_fit.clicked.connect(self._viewer_fit)

        self._btn_zoom_actual = QPushButton(bar)
        self._btn_zoom_actual.setIcon(get_icon("zoom_actual", 18))
        self._btn_zoom_actual.setToolTip("Tamaño real 100% (Ctrl+1)")
        self._btn_zoom_actual.setFixedSize(34, 34)
        self._btn_zoom_actual.clicked.connect(self._viewer_actual)

        vc_layout.addWidget(self._btn_zoom_out)
        vc_layout.addWidget(self._lbl_zoom)
        vc_layout.addWidget(self._btn_zoom_in)
        vc_layout.addWidget(self._btn_zoom_fit)
        vc_layout.addWidget(self._btn_zoom_actual)

        # Separador vertical
        vc_layout.addWidget(self._create_separator())

        # Rotar y Voltear rápido
        self._btn_rotate = QPushButton(bar)
        self._btn_rotate.setIcon(get_icon("rotate_right", 18))
        self._btn_rotate.setToolTip("Girar 90° a la derecha (Ctrl+R)")
        self._btn_rotate.setFixedSize(34, 34)
        self._btn_rotate.clicked.connect(self.rotate_current_photo)

        self._btn_flip = QPushButton(bar)
        self._btn_flip.setIcon(get_icon("flip_h", 18))
        self._btn_flip.setToolTip("Voltear horizontalmente")
        self._btn_flip.setFixedSize(34, 34)
        self._btn_flip.clicked.connect(self.flip_current_photo)

        vc_layout.addWidget(self._btn_rotate)
        vc_layout.addWidget(self._btn_flip)

        # Separador vertical
        vc_layout.addWidget(self._create_separator())

        # Favorito
        self._btn_fav = QPushButton(bar)
        self._btn_fav.setIcon(get_icon("heart", 18))
        self._btn_fav.setToolTip("Marcar como favorito (L)")
        self._btn_fav.setFixedSize(34, 34)
        self._btn_fav.clicked.connect(self.toggle_favorite_current)

        # Eliminar
        self._btn_delete = QPushButton(bar)
        self._btn_delete.setIcon(get_icon("delete", 18))
        self._btn_delete.setToolTip("Eliminar (Supr)")
        self._btn_delete.setFixedSize(34, 34)
        self._btn_delete.clicked.connect(self.delete_current_photo)

        # Panel de información EXIF
        self._btn_info = QPushButton(bar)
        self._btn_info.setIcon(get_icon("info", 18))
        self._btn_info.setToolTip("Información de archivo (I / Alt+Enter)")
        self._btn_info.setFixedSize(34, 34)
        self._btn_info.setCheckable(True)
        self._btn_info.clicked.connect(self.toggle_info_panel)

        vc_layout.addWidget(self._btn_fav)
        vc_layout.addWidget(self._btn_delete)
        vc_layout.addWidget(self._btn_info)

        layout.addWidget(self._viewer_controls_widget)

        # Espaciador central
        layout.addStretch()

        # Acciones de la derecha (Editar, Presentación, Tira, Menú)
        self._right_actions_widget = QWidget(bar)
        ra_layout = QHBoxLayout(self._right_actions_widget)
        ra_layout.setContentsMargins(0, 0, 0, 0)
        ra_layout.setSpacing(6)

        # Botón Editar
        self._btn_edit = QPushButton("Editar", bar)
        self._btn_edit.setIcon(get_icon("edit", 16))
        self._btn_edit.setObjectName("primaryButton")
        self._btn_edit.setToolTip("Editar imagen (Ctrl+E)")
        self._btn_edit.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_edit.clicked.connect(self.open_editor)

        # Botón Presentación de diapositivas
        self._btn_slideshow = QPushButton(bar)
        self._btn_slideshow.setIcon(get_icon("slideshow", 18))
        self._btn_slideshow.setToolTip("Iniciar presentación (F5)")
        self._btn_slideshow.setFixedSize(34, 34)
        self._btn_slideshow.clicked.connect(self.start_slideshow)

        ra_layout.addWidget(self._btn_edit)
        ra_layout.addWidget(self._btn_slideshow)

        layout.addWidget(self._right_actions_widget)

        # Botón Colaborar — siempre visible en la barra, junto a Más opciones
        self._btn_collaborate = QPushButton("Colaborar", bar)
        self._btn_collaborate.setIcon(get_icon("heart", 16, "#60cdff"))
        self._btn_collaborate.setToolTip("Colaborar con Fotos UG")
        self._btn_collaborate.setFixedHeight(32)
        self._btn_collaborate.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_collaborate.clicked.connect(self._open_collaborate_url)
        layout.addWidget(self._btn_collaborate)

        # Botón Más opciones (...) — siempre visible en la barra, fuera de _right_actions_widget
        self._btn_more = QPushButton(bar)
        self._btn_more.setIcon(get_icon("more", 18))
        self._btn_more.setToolTip("Más opciones")
        self._btn_more.setFixedSize(34, 34)
        self._btn_more.clicked.connect(self._show_more_menu)
        layout.addWidget(self._btn_more)

        # Botón de alternar Tema Claro / Oscuro (visible siempre en la barra)
        self._btn_theme = QPushButton(bar)
        self._btn_theme.setIcon(get_icon("sun", 18))
        self._btn_theme.setToolTip("Cambiar a tema claro (Ctrl+T)")
        self._btn_theme.setFixedSize(34, 34)
        self._btn_theme.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_theme.clicked.connect(self.toggle_theme)
        layout.addWidget(self._btn_theme)

        return bar

    def _create_separator(self) -> QFrame:
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setFrameShadow(QFrame.Shadow.Plain)
        sep_col = "rgba(255, 255, 255, 0.12)" if getattr(self, "_is_dark_theme", True) else "rgba(0, 0, 0, 0.12)"
        sep.setStyleSheet(f"color: {sep_col}; margin: 6px 4px;")
        if hasattr(self, "_separators"):
            self._separators.append(sep)
        return sep

    def _create_viewer_page(self) -> QWidget:
        page = QWidget(self)
        page.setStyleSheet("background-color: #202020;")

        h_layout = QHBoxLayout(page)
        h_layout.setContentsMargins(0, 0, 0, 0)
        h_layout.setSpacing(0)

        # Contenedor central: Visor de fotos interactivo sin miniaturas
        center_widget = QWidget(page)
        center_vbox = QVBoxLayout(center_widget)
        center_vbox.setContentsMargins(0, 0, 0, 0)
        center_vbox.setSpacing(0)

        self._viewer = PhotoViewer(center_widget)
        self._viewer.zoom_changed.connect(self._on_zoom_changed)
        self._viewer.next_requested.connect(self.next_photo)
        self._viewer.prev_requested.connect(self.prev_photo)
        self._viewer.file_dropped.connect(self._on_file_dropped)

        center_vbox.addWidget(self._viewer, 1)

        h_layout.addWidget(center_widget, 1)

        # Panel lateral de Información EXIF a la derecha (ocultable)
        self._info_panel = InfoPanel(page)
        self._info_panel.closed.connect(self.toggle_info_panel)
        self._info_panel.hide()
        h_layout.addWidget(self._info_panel, 0)

        return page

    # -------------------------------------------------------------
    # Atajos de Teclado Estilo Windows 11 Fotos
    # -------------------------------------------------------------
    def _setup_shortcuts(self) -> None:
        # Navegación entre fotos
        QShortcut(QKeySequence(Qt.Key.Key_Right), self, self.next_photo)
        QShortcut(QKeySequence(Qt.Key.Key_Left), self, self.prev_photo)

        # Volver / Salir
        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, self._handle_escape)

        # Abrir archivo y carpeta
        QShortcut(QKeySequence("Ctrl+O"), self, self.browse_open_file)

        # Edición
        QShortcut(QKeySequence("Ctrl+E"), self, self.open_editor)

        # Rotar
        QShortcut(QKeySequence("Ctrl+R"), self, self.rotate_current_photo)

        # Guardar como
        QShortcut(QKeySequence("Ctrl+S"), self, self.save_copy_as)

        # Imprimir
        QShortcut(QKeySequence("Ctrl+P"), self, self.print_photo)

        # Copiar imagen al portapapeles
        QShortcut(QKeySequence("Ctrl+C"), self, self.copy_image_to_clipboard)

        # Eliminar
        QShortcut(QKeySequence(Qt.Key.Key_Delete), self, self.delete_current_photo)

        # Pantalla completa
        QShortcut(QKeySequence(Qt.Key.Key_F11), self, self.toggle_fullscreen)

        # Presentación
        QShortcut(QKeySequence(Qt.Key.Key_F5), self, self.start_slideshow)

        # Favorito
        QShortcut(QKeySequence("L"), self, self.toggle_favorite_current)

        # Info
        QShortcut(QKeySequence("I"), self, self.toggle_info_panel)
        QShortcut(QKeySequence("Alt+Return"), self, self.toggle_info_panel)

        # Zoom
        QShortcut(QKeySequence("Ctrl+="), self, self._viewer_zoom_in)
        QShortcut(QKeySequence("Ctrl+-"), self, self._viewer_zoom_out)
        QShortcut(QKeySequence("Ctrl+0"), self, self._viewer_fit)
        QShortcut(QKeySequence("Ctrl+1"), self, self._viewer_actual)

        # Alternar tema Claro / Oscuro
        QShortcut(QKeySequence("Ctrl+T"), self, self.toggle_theme)

    def _handle_escape(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        elif self._stack.currentIndex() == 2:  # En Editor
            self.show_viewer()
        elif self._stack.currentIndex() == 1:  # En Visor
            self.show_gallery()

    # -------------------------------------------------------------
    # Gestión de Modos y Vistas
    # -------------------------------------------------------------
    def show_gallery(self) -> None:
        """Cambia a la vista de cuadrícula de galería."""
        self._top_bar.show()
        self._stack.setCurrentIndex(0)
        self.setWindowTitle("Fotos UG")
        self._btn_back.hide()
        self._lbl_photo_name.hide()
        self._gallery_tabs_widget.show()
        self._viewer_controls_widget.hide()
        self._right_actions_widget.hide()

    def show_viewer(self) -> None:
        """Cambia al visor interactivo de fotos."""
        self._top_bar.show()
        self._stack.setCurrentIndex(1)
        self._btn_back.show()
        self._gallery_tabs_widget.hide()
        self._viewer_controls_widget.show()
        self._right_actions_widget.show()

        if self._current_file:
            name = os.path.basename(self._current_file)
            self.setWindowTitle(f"{name} - Fotos")
            self._lbl_photo_name.setText(name)
            self._lbl_photo_name.show()

    def open_editor(self) -> None:
        """Abre el editor integrado con la imagen actual."""
        if not self._current_file or not os.path.exists(self._current_file):
            return
        
        self._top_bar.hide()
        self._editor_view.set_theme(self._is_dark_theme)
        self._editor_view.load_image(self._current_file)
        self._stack.setCurrentIndex(2)
        name = os.path.basename(self._current_file)
        self.setWindowTitle(f"Editando {name} - Fotos")

    def _on_editor_saved(self, saved_path: str) -> None:
        """Callback cuando el usuario guarda cambios en el editor."""
        # Si se guardó una copia, actualizar lista de archivos de la carpeta
        folder = os.path.dirname(os.path.abspath(saved_path))
        if folder == self._current_folder:
            if saved_path not in self._folder_files:
                self._folder_files.append(saved_path)
        
        self.open_photo(saved_path)
        self.show_viewer()

    # -------------------------------------------------------------
    # Carga y Navegación de Fotos
    # -------------------------------------------------------------
    def open_folder(self, folder_path: str) -> None:
        """Explora y carga la carpeta indicada."""
        norm_folder = os.path.abspath(folder_path)
        if not os.path.exists(norm_folder):
            return
        
        self._current_folder = norm_folder
        files = []
        try:
            for entry in os.scandir(self._current_folder):
                if entry.is_file() and is_image_file(entry.name):
                    files.append(os.path.abspath(entry.path))
        except Exception as e:
            print(f"Error escaneando carpeta {folder_path}: {e}")

        # Orden natural por nombre
        files.sort(key=lambda x: os.path.basename(x).lower())
        self._folder_files = files

        # Actualizar galería si es necesario
        if self._gallery_view._current_folder != self._current_folder:
            self._gallery_view.load_folder(self._current_folder)

    def _on_gallery_folder_changed(self, folder_path: str) -> None:
        self.open_folder(folder_path)

    def open_photo(self, file_path: str) -> None:
        """Carga una foto específica en el visor y sincroniza todos los componentes."""
        file_path = os.path.abspath(file_path)
        if not os.path.exists(file_path):
            return

        # Si el archivo está en otra carpeta, cambiar carpeta activa
        folder = os.path.dirname(file_path)
        if folder != self._current_folder:
            self.open_folder(folder)

        if file_path in self._folder_files:
            self._current_index = self._folder_files.index(file_path)
        else:
            self._folder_files.append(file_path)
            self._current_index = len(self._folder_files) - 1

        self._current_file = file_path

        # Cargar imagen o GIF animado
        ext = os.path.splitext(file_path)[1].lower()
        if ext == ".gif":
            self._viewer.set_gif(file_path)
        else:
            pil_img = load_image(file_path)
            if pil_img:
                pix = pil_to_qpixmap(pil_img)
                self._viewer.set_pixmap(pix, fit=True)

        # Actualizar panel de información de inmediato
        self._info_panel.load_file(file_path)

        # Actualizar icono de favorito
        self._update_favorite_icon()

        if hasattr(self, '_lbl_photo_name'):
            self._lbl_photo_name.setText(os.path.basename(file_path))

        # Cambiar a la vista del visor
        self.show_viewer()

    def next_photo(self) -> None:
        """Avanza a la foto siguiente en la carpeta."""
        if not self._folder_files:
            return
        self._current_index = (self._current_index + 1) % len(self._folder_files)
        self.open_photo(self._folder_files[self._current_index])

    def prev_photo(self) -> None:
        """Retrocede a la foto anterior en la carpeta."""
        if not self._folder_files:
            return
        self._current_index = (self._current_index - 1 + len(self._folder_files)) % len(self._folder_files)
        self.open_photo(self._folder_files[self._current_index])

    # -------------------------------------------------------------
    # Acciones del Visor (Zoom, Rotación, Favorito, Borrado, etc.)
    # -------------------------------------------------------------
    def _on_zoom_changed(self, zoom_factor: float) -> None:
        self._current_zoom = zoom_factor
        self._lbl_zoom.setText(f"{int(round(zoom_factor))}%")

    def _viewer_zoom_in(self) -> None:
        self._viewer.zoom_in()

    def _viewer_zoom_out(self) -> None:
        self._viewer.zoom_out()

    def _viewer_fit(self) -> None:
        self._viewer.fit_to_window()

    def _viewer_actual(self) -> None:
        self._viewer.set_actual_size()

    def rotate_current_photo(self) -> None:
        """Gira la foto actual 90° en sentido horario y la guarda sin pérdida."""
        if not self._current_file or not os.path.exists(self._current_file):
            return
        
        try:
            img = load_image(self._current_file)
            if img:
                rotated = img.rotate(-90, expand=True)
                ext = os.path.splitext(self._current_file)[1].lower()
                if ext in (".jpg", ".jpeg"):
                    if rotated.mode in ("RGBA", "P"):
                        rotated = rotated.convert("RGB")
                    rotated.save(self._current_file, quality=95, optimize=True)
                else:
                    rotated.save(self._current_file)
                
                # Refrescar visor e info
                pix = pil_to_qpixmap(rotated)
                self._viewer.set_pixmap(pix, fit=False)
                self._info_panel.load_file(self._current_file)
        except Exception as e:
            QMessageBox.warning(self, "Error al girar", f"No se pudo guardar la imagen girada: {e}")

    def flip_current_photo(self) -> None:
        """Voltea la foto actual horizontalmente y guarda el cambio."""
        if not self._current_file or not os.path.exists(self._current_file):
            return
        
        try:
            img = load_image(self._current_file)
            if img:
                flipped = ImageOps.mirror(img)
                ext = os.path.splitext(self._current_file)[1].lower()
                if ext in (".jpg", ".jpeg"):
                    if flipped.mode in ("RGBA", "P"):
                        flipped = flipped.convert("RGB")
                    flipped.save(self._current_file, quality=95, optimize=True)
                else:
                    flipped.save(self._current_file)
                
                pix = pil_to_qpixmap(flipped)
                self._viewer.set_pixmap(pix, fit=False)
        except Exception as e:
            QMessageBox.warning(self, "Error al voltear", f"No se pudo guardar la imagen: {e}")

    def delete_current_photo(self) -> None:
        """Pregunta confirmación y mueve la foto a la Papelera de reciclaje."""
        if not self._current_file or not os.path.exists(self._current_file):
            return
        
        file_name = os.path.basename(self._current_file)
        res = QMessageBox.question(
            self, "Eliminar archivo",
            f"¿Deseas enviar '{file_name}' a la papelera de reciclaje?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )
        if res == QMessageBox.StandardButton.Yes:
            target = self._current_file
            success = send_to_windows_recycle_bin(target)
            if success:
                idx = self._current_index
                self._folder_files.remove(target)
                if target in self._favorites:
                    self._favorites.remove(target)
                    self._save_favorites()

                if not self._folder_files:
                    # No quedan fotos en la carpeta
                    self.show_gallery()
                else:
                    new_idx = min(idx, len(self._folder_files) - 1)
                    self.open_photo(self._folder_files[new_idx])

    def toggle_favorite_current(self) -> None:
        """Marca o desmarca la foto actual como favorita."""
        if not self._current_file:
            return
        
        if self._current_file in self._favorites:
            self._favorites.remove(self._current_file)
        else:
            self._favorites.add(self._current_file)

        self._save_favorites()
        self._update_favorite_icon()

    def _update_favorite_icon(self) -> None:
        icon_col = "#ffffff" if getattr(self, "_is_dark_theme", True) else "#1a1a1a"
        if self._current_file and self._current_file in self._favorites:
            self._btn_fav.setIcon(get_icon("heart_filled", 18, "#ff4b4b"))
            self._btn_fav.setToolTip("Quitar de favoritos (L)")
        else:
            self._btn_fav.setIcon(get_icon("heart", 18, icon_col))
            self._btn_fav.setToolTip("Agregar a favoritos (L)")

    def toggle_info_panel(self) -> None:
        """Muestra u oculta el panel lateral de información EXIF."""
        if not self._info_panel.isHidden():
            self._info_panel.hide()
            self._btn_info.setChecked(False)
        else:
            if self._current_file:
                self._info_panel.load_file(self._current_file)
            self._info_panel.show()
            self._btn_info.setChecked(True)

    def toggle_fullscreen(self) -> None:
        """Alterna el modo de pantalla completa."""
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def start_slideshow(self) -> None:
        """Inicia la presentación de diapositivas en pantalla completa."""
        if not self._folder_files:
            return
        
        dlg = SlideshowDialog(self._folder_files, self._current_index, self)
        dlg.index_changed.connect(lambda idx: self.open_photo(self._folder_files[idx]))
        dlg.exec()

    # -------------------------------------------------------------
    # Menú Más Opciones (...)
    # -------------------------------------------------------------
    def _show_more_menu(self) -> None:
        """Muestra el menú de más opciones desde el botón de la barra principal."""
        self._open_more_menu_at(self._btn_more)

    def _show_more_menu_from_editor(self) -> None:
        """Muestra el menú de más opciones desde el botón del editor."""
        self._open_more_menu_at(self._editor_view._more_btn)

    def _open_more_menu_at(self, target_btn) -> None:
        """Construye y muestra el menú contextual de más opciones alineado al botón indicado."""
        menu = QMenu(self)
        icon_col = "#ffffff" if self._is_dark_theme else "#1a1a1a"
        has_file = bool(self._current_file)

        act_open_file = menu.addAction(get_icon("folder", 16, icon_col), "Abrir archivo... (Ctrl+O)")
        act_open_file.triggered.connect(self.browse_open_file)

        act_open_folder = menu.addAction(get_icon("folder", 16, icon_col), "Abrir carpeta...")
        act_open_folder.triggered.connect(self.browse_open_folder)

        menu.addSeparator()

        act_save_as = menu.addAction(get_icon("save_as", 16, icon_col), "Guardar como... (Ctrl+S)")
        act_save_as.triggered.connect(self.save_copy_as)
        act_save_as.setEnabled(has_file)

        act_resize = menu.addAction(get_icon("edit", 16, icon_col), "Cambiar tamaño de imagen...")
        act_resize.triggered.connect(self._open_resize_dialog)
        act_resize.setEnabled(has_file)

        act_print = menu.addAction(get_icon("print", 16, icon_col), "Imprimir... (Ctrl+P)")
        act_print.triggered.connect(self.print_photo)
        act_print.setEnabled(has_file)

        act_copy = menu.addAction(get_icon("copy", 16, icon_col), "Copiar imagen (Ctrl+C)")
        act_copy.triggered.connect(self.copy_image_to_clipboard)
        act_copy.setEnabled(has_file)

        act_copy_path = menu.addAction(get_icon("save", 16, icon_col), "Copiar ruta de acceso")
        act_copy_path.triggered.connect(self.copy_path_to_clipboard)
        act_copy_path.setEnabled(has_file)

        menu.addSeparator()

        act_wallpaper = menu.addAction(get_icon("desktop", 16, icon_col), "Establecer como fondo de escritorio")
        act_wallpaper.triggered.connect(self.set_as_desktop_wallpaper)
        act_wallpaper.setEnabled(has_file)

        act_explorer = menu.addAction(get_icon("folder", 16, icon_col), "Abrir en el Explorador de archivos")
        act_explorer.triggered.connect(self.open_in_explorer)
        act_explorer.setEnabled(has_file)

        menu.addSeparator()

        act_full = menu.addAction(get_icon("fullscreen", 16, icon_col), "Pantalla completa (F11)")
        act_full.triggered.connect(self.toggle_fullscreen)

        menu.addSeparator()

        theme_txt = "Cambiar a tema claro (Ctrl+T)" if self._is_dark_theme else "Cambiar a tema oscuro (Ctrl+T)"
        theme_ico = "sun" if self._is_dark_theme else "moon"
        theme_col = "#ffb900" if self._is_dark_theme else "#5c2d91"
        act_theme = menu.addAction(get_icon(theme_ico, 16, theme_col), theme_txt)
        act_theme.triggered.connect(self.toggle_theme)

        menu.addSeparator()

        act_about = menu.addAction(get_icon("info", 16, icon_col), "Acerca de Fotos UG")
        act_about.triggered.connect(self._show_about_dialog)

        # Mostrar menú alineado debajo del botón objetivo
        menu.exec(target_btn.mapToGlobal(QPoint(0, target_btn.height())))

    def browse_open_file(self) -> None:
        filters = "Imágenes soportadas (*.jpg *.jpeg *.png *.webp *.gif *.bmp *.tiff *.ico);;Todos los archivos (*.*)"
        path, _ = QFileDialog.getOpenFileName(self, "Abrir foto", self._current_folder or "", filters)
        if path:
            self.open_photo(path)

    def browse_open_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Seleccionar carpeta de fotos", self._current_folder or "")
        if folder:
            self.open_folder(folder)
            self.show_gallery()

    def save_copy_as(self) -> None:
        if not self._current_file:
            return
        
        base, ext = os.path.splitext(self._current_file)
        def_name = f"{base}_copia{ext}"
        filters = "Imágenes (*.jpg *.png *.webp *.bmp);;Todos los archivos (*.*)"
        path, _ = QFileDialog.getSaveFileName(self, "Guardar como", def_name, filters)
        if path:
            try:
                img = load_image(self._current_file)
                if img:
                    ext_target = os.path.splitext(path)[1].lower()
                    if ext_target in (".jpg", ".jpeg") and img.mode in ("RGBA", "P"):
                        img = img.convert("RGB")
                    img.save(path)
                    QMessageBox.information(self, "Guardado", f"Copia guardada exitosamente en:\n{path}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo guardar la imagen: {e}")

    def _open_resize_dialog(self) -> None:
        """Abre el diálogo para cambiar el tamaño de la imagen."""
        if not self._current_file or not os.path.exists(self._current_file):
            return
        dlg = ResizeDialog(self._current_file, self)
        dlg.resized_saved.connect(self._on_resized_saved)
        dlg.exec()

    def _on_resized_saved(self, saved_path: str) -> None:
        """Callback cuando se guarda la foto redimensionada."""
        folder = os.path.dirname(os.path.abspath(saved_path))
        if folder == self._current_folder:
            if saved_path not in self._folder_files:
                self._folder_files.append(saved_path)
                self._folder_files.sort(key=lambda x: os.path.basename(x).lower())
        self.open_photo(saved_path)

    def print_photo(self) -> None:
        """Abre el diálogo nativo de impresión para imprimir la foto."""
        if not self._current_file:
            return
        
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        dialog = QPrintDialog(printer, self)
        if dialog.exec() == QPrintDialog.DialogCode.Accepted:
            pix = QPixmap(self._current_file)
            if not pix.isNull():
                painter = QPainter(printer)
                rect = printer.pageLayout().paintRectPixels(printer.resolution())
                scaled = pix.scaled(rect.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                # Centrar en la página impresa
                x = (rect.width() - scaled.width()) // 2
                y = (rect.height() - scaled.height()) // 2
                painter.drawPixmap(x, y, scaled)
                painter.end()

    def copy_image_to_clipboard(self) -> None:
        if self._current_file:
            pix = QPixmap(self._current_file)
            if not pix.isNull():
                QApplication.clipboard().setPixmap(pix)

    def copy_path_to_clipboard(self) -> None:
        if self._current_file:
            QApplication.clipboard().setText(self._current_file)

    def set_as_desktop_wallpaper(self) -> None:
        """Establece la foto actual como fondo de pantalla de Windows."""
        if not self._current_file:
            return
        
        if sys.platform == "win32":
            try:
                # SPI_SETDESKWALLPAPER = 20, SPIF_UPDATEINIFILE | SPIF_SENDCHANGE = 3
                norm_path = os.path.abspath(self._current_file)
                ctypes.windll.user32.SystemParametersInfoW(20, 0, norm_path, 3)
                QMessageBox.information(self, "Fondo de escritorio", "¡El fondo de escritorio se actualizó con éxito!")
            except Exception as e:
                QMessageBox.warning(self, "Error", f"No se pudo cambiar el fondo de pantalla: {e}")
        else:
            QMessageBox.information(self, "Fotos", "Función solo disponible en Windows.")

    def open_in_explorer(self) -> None:
        if self._current_file and os.path.exists(self._current_file):
            import subprocess
            norm = os.path.normpath(self._current_file)
            subprocess.run(f'explorer /select,"{norm}"', shell=True)

    def _show_about_dialog(self) -> None:
        dlg = AboutDialog(is_dark=self._is_dark_theme, parent=self)
        dlg.exec()

    def _open_collaborate_url(self) -> None:
        """Abre la página web de colaboración configurada en COLLABORATE_URL."""
        if COLLABORATE_URL:
            QDesktopServices.openUrl(QUrl(COLLABORATE_URL))

    # -------------------------------------------------------------
    # Arrastrar y Soltar (Drag & Drop)
    # -------------------------------------------------------------
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        urls = event.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            if path:
                self._on_file_dropped(path)
                event.acceptProposedAction()

    def _on_file_dropped(self, file_path: str) -> None:
        if os.path.isdir(file_path):
            self.open_folder(file_path)
            self.show_gallery()
        elif is_image_file(file_path):
            self.open_photo(file_path)

    # -------------------------------------------------------------
    # Filtros de la Galería (Todas las fotos vs Favoritos)
    # -------------------------------------------------------------
    def _filter_all_photos(self) -> None:
        if self._current_folder:
            self._gallery_view.load_folder(self._current_folder)

    def _filter_favorites(self) -> None:
        fav_list = [f for f in self._folder_files if f in self._favorites]
        self._gallery_view._all_files = fav_list
        self._gallery_view._apply_filter_and_sort()

    # -------------------------------------------------------------
    # Persistencia de Favoritos
    # -------------------------------------------------------------
    def _load_favorites(self) -> Set[str]:
        fav_path = os.path.expanduser("~/.fotos_favorites.json")
        if os.path.exists(fav_path):
            try:
                with open(fav_path, "r", encoding="utf-8") as f:
                    return set(json.load(f))
            except Exception:
                pass
        return set()

    def _save_favorites(self) -> None:
        fav_path = os.path.expanduser("~/.fotos_favorites.json")
        try:
            with open(fav_path, "w", encoding="utf-8") as f:
                json.dump(list(self._favorites), f, indent=2)
        except Exception:
            pass

    # -------------------------------------------------------------
    # Alternancia de Tema Claro / Oscuro Fluent
    # -------------------------------------------------------------
    def _update_top_bar_icons(self) -> None:
        """Actualiza todos los iconos y textos de la barra superior según el tema claro u oscuro."""
        icon_col = "#ffffff" if self._is_dark_theme else "#1a1a1a"
        lbl_col = "#d0d0d0" if self._is_dark_theme else "#2b2b2b"
        name_col = "#ffffff" if self._is_dark_theme else "#1a1a1a"

        if hasattr(self, "_btn_back"):
            self._btn_back.setIcon(get_icon("back", 18, icon_col))
        if hasattr(self, "_btn_zoom_out"):
            self._btn_zoom_out.setIcon(get_icon("zoom_out", 18, icon_col))
        if hasattr(self, "_btn_zoom_in"):
            self._btn_zoom_in.setIcon(get_icon("zoom_in", 18, icon_col))
        if hasattr(self, "_btn_zoom_fit"):
            self._btn_zoom_fit.setIcon(get_icon("zoom_fit", 18, icon_col))
        if hasattr(self, "_btn_zoom_actual"):
            self._btn_zoom_actual.setIcon(get_icon("zoom_actual", 18, icon_col))
        if hasattr(self, "_lbl_zoom"):
            self._lbl_zoom.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {lbl_col}; background: transparent;")
        if hasattr(self, "_btn_rotate"):
            self._btn_rotate.setIcon(get_icon("rotate_right", 18, icon_col))
        if hasattr(self, "_btn_flip"):
            self._btn_flip.setIcon(get_icon("flip_h", 18, icon_col))
        if hasattr(self, "_btn_delete"):
            self._btn_delete.setIcon(get_icon("delete", 18, icon_col))
        if hasattr(self, "_btn_info"):
            self._btn_info.setIcon(get_icon("info", 18, icon_col))
        if hasattr(self, "_btn_slideshow"):
            self._btn_slideshow.setIcon(get_icon("slideshow", 18, icon_col))
        if hasattr(self, "_btn_more"):
            self._btn_more.setIcon(get_icon("more", 18, icon_col))
        if hasattr(self, "_btn_collaborate"):
            accent_col = "#60cdff" if self._is_dark_theme else "#0078d4"
            self._btn_collaborate.setIcon(get_icon("heart", 16, accent_col))
        if hasattr(self, "_btn_theme"):
            icon_name = "sun" if self._is_dark_theme else "moon"
            self._btn_theme.setIcon(get_icon(icon_name, 18, icon_col))
        if hasattr(self, "_lbl_photo_name"):
            self._lbl_photo_name.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {name_col}; margin-left: 6px; margin-right: 10px; background: transparent;")

        self._update_favorite_icon()

        if hasattr(self, "_separators"):
            sep_col = "rgba(255, 255, 255, 0.12)" if self._is_dark_theme else "rgba(0, 0, 0, 0.12)"
            for sep in self._separators:
                sep.setStyleSheet(f"color: {sep_col}; margin: 6px 4px;")

    def toggle_theme(self) -> None:
        """Alterna fluidamente entre el tema oscuro y claro de Windows 11 Fluent."""
        self._is_dark_theme = not self._is_dark_theme
        theme_qss = DARK_STYLESHEET if self._is_dark_theme else LIGHT_STYLESHEET
        self.setStyleSheet(theme_qss)

        # Barra de título DWM nativa de Windows
        try:
            apply_windows_dark_titlebar(int(self.winId()), dark=self._is_dark_theme)
        except Exception:
            pass

        # Notificar a los componentes hijos
        if hasattr(self, "_gallery_view"):
            self._gallery_view.set_theme(self._is_dark_theme)
        if hasattr(self, "_viewer"):
            self._viewer.set_theme(self._is_dark_theme)
        if hasattr(self, "_info_panel"):
            self._info_panel.set_theme(self._is_dark_theme)
        if hasattr(self, "_editor_view"):
            self._editor_view.set_theme(self._is_dark_theme)

        # Actualizar botón de tema y todos los iconos de la barra superior
        tip = "Cambiar a tema claro (Ctrl+T)" if self._is_dark_theme else "Cambiar a tema oscuro (Ctrl+T)"
        self._btn_theme.setToolTip(tip)
        self._update_top_bar_icons()

        # Actualizar fondos directos
        bg_bar = "#262626" if self._is_dark_theme else "#ffffff"
        border_bar = "rgba(255, 255, 255, 0.08)" if self._is_dark_theme else "rgba(0, 0, 0, 0.08)"
        self._top_bar.setStyleSheet(f"""
            QWidget#topBar {{
                background-color: {bg_bar};
                border-bottom: 1px solid {border_bar};
                border-radius: 0px;
                padding: 0 10px;
            }}
        """)
        bg_page = "#202020" if self._is_dark_theme else "#f3f3f3"
        self._viewer_page.setStyleSheet(f"background-color: {bg_page};")


