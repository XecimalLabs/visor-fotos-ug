"""
Diálogo 'Acerca de Fotos UG' con estilo Windows 11 Fluent Design.
Muestra información de versión, autoría de Xecimal Labs y sistema real de
comprobación, descarga y aplicación de actualizaciones vía GitHub Releases.
"""

from typing import Optional

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app import __app_name__, __author__, __version__
from app.icons import get_icon, get_pixmap
from app.updater import (
    GITHUB_RELEASES_URL,
    ReleaseInfo,
    UpdateCheckWorker,
    UpdateDownloadWorker,
    apply_update_and_restart,
)


class AboutDialog(QDialog):
    def __init__(self, is_dark: bool = True, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._is_dark = is_dark
        self._check_worker: Optional[UpdateCheckWorker] = None
        self._download_worker: Optional[UpdateDownloadWorker] = None
        self._pending_release: Optional[ReleaseInfo] = None
        self._downloaded_path: Optional[str] = None

        self.setWindowTitle(f"Acerca de {__app_name__}")
        self.setMinimumSize(520, 400)
        self.resize(520, 420)
        self.setWindowFlags(
            self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint
        )

        self._init_ui()
        self.set_theme(is_dark)

    def _init_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(28, 24, 28, 24)
        main_layout.setSpacing(14)

        # 1. Cabecera con icono grande y datos de la app
        header_layout = QHBoxLayout()
        header_layout.setSpacing(18)

        self._icon_lbl = QLabel()
        self._icon_lbl.setFixedSize(52, 52)
        self._icon_lbl.setStyleSheet("background: transparent;")
        header_layout.addWidget(self._icon_lbl)

        title_vbox = QVBoxLayout()
        title_vbox.setSpacing(3)

        self._app_name_lbl = QLabel(__app_name__)
        self._app_name_lbl.setStyleSheet(
            "font-size: 20px; font-weight: 700; background: transparent;"
        )

        self._version_lbl = QLabel(
            f"Versión {__version__} (Windows 11 Fluent Design)"
        )
        self._version_lbl.setStyleSheet(
            "font-size: 13px; font-weight: 500; background: transparent;"
        )

        self._repo_lbl = QLabel("Repositorio: XecimalLabs/Fotos-UG")
        self._repo_lbl.setStyleSheet("font-size: 12px; background: transparent;")

        self._creator_lbl = QLabel(f"Creado por: {__author__}")
        self._creator_lbl.setStyleSheet(
            "font-size: 13px; font-weight: 600; background: transparent;"
        )

        title_vbox.addWidget(self._app_name_lbl)
        title_vbox.addWidget(self._version_lbl)
        title_vbox.addWidget(self._repo_lbl)
        title_vbox.addWidget(self._creator_lbl)
        header_layout.addLayout(title_vbox)
        header_layout.addStretch()

        main_layout.addLayout(header_layout)

        # 2. Descripción detallada
        self._desc_lbl = QLabel(
            "Visor, editor, galería y gestor de fotos de alto rendimiento con aceleración "
            "por hardware, soporte EXIF, retoque digital, filtros y presentación interactiva."
        )
        self._desc_lbl.setWordWrap(True)
        self._desc_lbl.setStyleSheet(
            "font-size: 13px; line-height: 1.4; background: transparent;"
        )
        main_layout.addWidget(self._desc_lbl)

        # Línea separadora sutil
        self._sep = QFrame()
        self._sep.setFrameShape(QFrame.Shape.HLine)
        self._sep.setFrameShadow(QFrame.Shadow.Plain)
        main_layout.addWidget(self._sep)

        # 3. Sección de Actualizaciones
        update_layout = QVBoxLayout()
        update_layout.setSpacing(8)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self._check_update_btn = QPushButton("Buscar actualizaciones")
        self._check_update_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._check_update_btn.clicked.connect(self._check_for_updates)

        self._action_update_btn = QPushButton("Descargar e instalar")
        self._action_update_btn.setObjectName("primaryButton")
        self._action_update_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._action_update_btn.clicked.connect(self._on_action_update_clicked)
        self._action_update_btn.hide()

        self._open_release_btn = QPushButton("Ver en GitHub")
        self._open_release_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._open_release_btn.clicked.connect(self._open_releases_page)
        self._open_release_btn.hide()

        btn_row.addWidget(self._check_update_btn)
        btn_row.addWidget(self._action_update_btn)
        btn_row.addWidget(self._open_release_btn)
        btn_row.addStretch()
        update_layout.addLayout(btn_row)

        self._progress_bar = QProgressBar()
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        self._progress_bar.setTextVisible(True)
        self._progress_bar.setFixedHeight(18)
        self._progress_bar.hide()
        update_layout.addWidget(self._progress_bar)

        self._status_lbl = QLabel("")
        self._status_lbl.setWordWrap(True)
        self._status_lbl.setStyleSheet(
            "font-size: 12px; font-weight: 500; background: transparent;"
        )
        update_layout.addWidget(self._status_lbl)

        main_layout.addLayout(update_layout)
        main_layout.addStretch()

        # 4. Botón inferior Aceptar
        bottom_layout = QHBoxLayout()
        bottom_layout.addStretch()

        self._ok_btn = QPushButton("Aceptar")
        self._ok_btn.setObjectName("primaryButton")
        self._ok_btn.setFixedSize(100, 32)
        self._ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._ok_btn.clicked.connect(self.accept)
        bottom_layout.addWidget(self._ok_btn)

        main_layout.addLayout(bottom_layout)

    # -------------------------------------------------------------
    # Flujo de comprobación, descarga y aplicación de actualizaciones
    # -------------------------------------------------------------
    def _check_for_updates(self) -> None:
        if self._check_worker and self._check_worker.isRunning():
            return
        if self._download_worker and self._download_worker.isRunning():
            return

        self._pending_release = None
        self._downloaded_path = None
        self._action_update_btn.hide()
        self._open_release_btn.hide()
        self._progress_bar.hide()

        self._check_update_btn.setEnabled(False)
        self._check_update_btn.setText("Comprobando...")
        self._set_status("Conectando con GitHub Releases (XecimalLabs/Fotos-UG)...", "#0078d4")

        self._check_worker = UpdateCheckWorker(self)
        self._check_worker.up_to_date.connect(self._on_up_to_date)
        self._check_worker.update_available.connect(self._on_update_available)
        self._check_worker.no_releases_yet.connect(self._on_no_releases_yet)
        self._check_worker.error_occurred.connect(self._on_check_error)
        self._check_worker.start()

    def _on_up_to_date(self, current_ver: str, releases_url: str) -> None:
        self._reset_check_button()
        ok_col = "#34c759" if self._is_dark else "#0e7b26"
        self._set_status(
            f"✓ Estás al día. Tienes instalada la versión más reciente ({current_ver}).",
            ok_col,
        )

    def _on_no_releases_yet(self, releases_url: str) -> None:
        self._reset_check_button()
        info_col = "#9d9d9d" if self._is_dark else "#616161"
        self._set_status(
            f"Versión actual {__version__}. Aún no hay releases publicados en GitHub.",
            info_col,
        )
        self._open_release_btn.show()

    def _on_update_available(self, info: ReleaseInfo) -> None:
        self._reset_check_button()
        self._pending_release = info
        accent_col = "#60cdff" if self._is_dark else "#0078d4"

        if info.asset_url:
            size_mb = f" ({info.asset_size / (1024 * 1024):.1f} MB)" if info.asset_size > 0 else ""
            self._set_status(
                f"¡Nueva versión disponible: {info.tag_name}!{size_mb}\n"
                f"Lista para descargar e instalar sin perder tus datos.",
                accent_col,
            )
            self._action_update_btn.setText(f"Descargar {info.tag_name}")
            self._action_update_btn.setEnabled(True)
            self._action_update_btn.show()
        else:
            self._set_status(
                f"¡Nueva versión disponible: {info.tag_name}! "
                "Ábrela en GitHub para descargar el instalador.",
                accent_col,
            )
        self._open_release_btn.show()

    def _on_check_error(self, message: str) -> None:
        self._reset_check_button()
        err_col = "#ff6b6b" if self._is_dark else "#c42b1c"
        self._set_status(f"⚠ {message}", err_col)

    def _on_action_update_clicked(self) -> None:
        if self._downloaded_path:
            self._apply_downloaded_update()
            return

        if not self._pending_release or not self._pending_release.asset_url:
            self._open_releases_page()
            return

        self._start_download(self._pending_release)

    def _start_download(self, info: ReleaseInfo) -> None:
        if not info.asset_url or not info.asset_name:
            return

        self._check_update_btn.setEnabled(False)
        self._action_update_btn.setEnabled(False)
        self._action_update_btn.setText("Descargando...")
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        self._progress_bar.show()
        self._set_status(f"Descargando {info.asset_name}...", "#0078d4")

        self._download_worker = UpdateDownloadWorker(info.asset_url, info.asset_name, self)
        self._download_worker.progress.connect(self._on_download_progress)
        self._download_worker.download_finished.connect(self._on_download_finished)
        self._download_worker.error_occurred.connect(self._on_download_error)
        self._download_worker.start()

    def _on_download_progress(self, pct: int) -> None:
        if pct < 0:
            self._progress_bar.setRange(0, 0)
        else:
            if self._progress_bar.maximum() == 0:
                self._progress_bar.setRange(0, 100)
            self._progress_bar.setValue(pct)

    def _on_download_finished(self, path: str) -> None:
        self._downloaded_path = path
        self._check_update_btn.setEnabled(True)
        self._action_update_btn.setEnabled(True)
        self._action_update_btn.setText("Instalar y reiniciar")
        ok_col = "#34c759" if self._is_dark else "#0e7b26"
        self._set_status(
            "✓ Descarga completada. Haz clic en 'Instalar y reiniciar' para aplicar la actualización.",
            ok_col,
        )

    def _on_download_error(self, message: str) -> None:
        self._progress_bar.hide()
        self._check_update_btn.setEnabled(True)
        self._action_update_btn.setEnabled(True)
        self._action_update_btn.setText("Reintentar descarga")
        err_col = "#ff6b6b" if self._is_dark else "#c42b1c"
        self._set_status(f"⚠ {message}", err_col)

    def _apply_downloaded_update(self) -> None:
        if not self._downloaded_path:
            return
        ok, msg = apply_update_and_restart(self._downloaded_path)
        if not ok:
            QMessageBox.warning(self, "Error de actualización", msg)
            return

        import sys
        if getattr(sys, "frozen", False):
            QApplication.quit()
        else:
            QMessageBox.information(self, "Actualización descargada", msg)

    def _open_releases_page(self) -> None:
        url = self._pending_release.html_url if self._pending_release else GITHUB_RELEASES_URL
        QDesktopServices.openUrl(QUrl(url))

    def _reset_check_button(self) -> None:
        self._check_update_btn.setEnabled(True)
        self._check_update_btn.setText("Buscar actualizaciones")

    def _set_status(self, text: str, color: str) -> None:
        self._status_lbl.setText(text)
        self._status_lbl.setStyleSheet(
            f"font-size: 12px; font-weight: 600; color: {color}; background: transparent;"
        )

    def closeEvent(self, event) -> None:
        if self._download_worker and self._download_worker.isRunning():
            self._download_worker.cancel()
            self._download_worker.wait(1500)
        if self._check_worker and self._check_worker.isRunning():
            self._check_worker.wait(1500)
        super().closeEvent(event)

    def set_theme(self, is_dark: bool) -> None:
        self._is_dark = is_dark
        bg = "#202020" if is_dark else "#ffffff"
        text_color = "#ffffff" if is_dark else "#1a1a1a"
        sec_color = "#9d9d9d" if is_dark else "#616161"
        brand_color = "#60cdff" if is_dark else "#0078d4"
        sep_color = "rgba(255, 255, 255, 0.12)" if is_dark else "rgba(0, 0, 0, 0.12)"
        bar_bg = "rgba(255, 255, 255, 0.08)" if is_dark else "rgba(0, 0, 0, 0.08)"

        self.setStyleSheet(f"""
            QDialog {{
                background-color: {bg};
                color: {text_color};
            }}
            QPushButton {{
                background-color: {'rgba(255, 255, 255, 0.06)' if is_dark else 'rgba(0, 0, 0, 0.05)'};
                color: {text_color};
                border: 1px solid {'rgba(255, 255, 255, 0.12)' if is_dark else 'rgba(0, 0, 0, 0.15)'};
                border-radius: 6px;
                padding: 6px 14px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                background-color: {'rgba(255, 255, 255, 0.12)' if is_dark else 'rgba(0, 0, 0, 0.08)'};
            }}
            QPushButton:disabled {{
                opacity: 0.6;
            }}
            QPushButton#primaryButton {{
                background-color: #0078d4;
                color: #ffffff;
                border: 1px solid #1084d9;
                font-weight: 600;
            }}
            QPushButton#primaryButton:hover {{
                background-color: #1084d9;
            }}
            QProgressBar {{
                background-color: {bar_bg};
                border: none;
                border-radius: 4px;
                text-align: center;
                color: {text_color};
                font-size: 11px;
            }}
            QProgressBar::chunk {{
                background-color: #0078d4;
                border-radius: 4px;
            }}
        """)

        icon_color = "#60cdff" if is_dark else "#0078d4"
        self._icon_lbl.setPixmap(get_pixmap("gallery", 48, icon_color))
        self._app_name_lbl.setStyleSheet(
            f"font-size: 20px; font-weight: 700; color: {text_color}; background: transparent;"
        )
        self._version_lbl.setStyleSheet(
            f"font-size: 13px; font-weight: 500; color: {sec_color}; background: transparent;"
        )
        self._repo_lbl.setStyleSheet(
            f"font-size: 12px; color: {sec_color}; background: transparent;"
        )
        self._creator_lbl.setStyleSheet(
            f"font-size: 13px; font-weight: 600; color: {brand_color}; background: transparent;"
        )
        self._desc_lbl.setStyleSheet(
            f"font-size: 13px; color: {text_color}; line-height: 1.4; background: transparent;"
        )
        self._sep.setStyleSheet(f"color: {sep_color}; margin: 4px 0;")
        self._check_update_btn.setIcon(get_icon("rotate_right", 16, text_color))
