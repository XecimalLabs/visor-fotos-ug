"""
Sistema de comprobación, descarga y aplicación segura de actualizaciones
desde GitHub Releases API para Fotos UG.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from typing import Optional, Tuple

from PyQt6.QtCore import QThread, pyqtSignal

from app import __app_name__, __version__, GITHUB_OWNER, GITHUB_REPO

GITHUB_API_LATEST_URL = (
    f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
)
GITHUB_RELEASES_URL = f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/releases"
REQUEST_TIMEOUT = 15


@dataclass
class ReleaseInfo:
    """Información estructurada de un release publicado en GitHub."""

    tag_name: str
    version: str
    html_url: str
    body: str
    published_at: str
    asset_name: Optional[str] = None
    asset_url: Optional[str] = None
    asset_size: int = 0


def parse_version(version_str: str) -> Tuple[int, ...]:
    """Convierte una cadena de versión semántica (p. ej. 'v1.0.0') en una tupla comparable."""
    cleaned = version_str.strip().lstrip("vV")
    # Ignorar sufijos de pre-release como -beta.1 o +build
    cleaned = cleaned.split("-")[0].split("+")[0]
    parts = []
    for part in cleaned.split("."):
        try:
            parts.append(int(part))
        except ValueError:
            parts.append(0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def is_newer_version(remote_version: str, current_version: str = __version__) -> bool:
    """Retorna True si la versión remota es estrictamente mayor que la actual."""
    return parse_version(remote_version) > parse_version(current_version)


def _select_windows_asset(assets: list) -> Tuple[Optional[str], Optional[str], int]:
    """Selecciona el mejor artefacto descargable para Windows (.exe o .zip)."""
    exe_candidate = None
    zip_candidate = None

    for asset in assets:
        name = str(asset.get("name", ""))
        lower = name.lower()
        url = asset.get("browser_download_url")
        size = int(asset.get("size", 0) or 0)
        if not url:
            continue
        if lower.endswith(".exe") and exe_candidate is None:
            exe_candidate = (name, url, size)
        elif lower.endswith(".zip") and zip_candidate is None:
            zip_candidate = (name, url, size)

    if exe_candidate:
        return exe_candidate
    if zip_candidate:
        return zip_candidate
    return None, None, 0


class UpdateCheckWorker(QThread):
    """Hilo en segundo plano para consultar el último release en GitHub."""

    up_to_date = pyqtSignal(str, str)       # current_version, releases_url
    update_available = pyqtSignal(object)   # ReleaseInfo
    no_releases_yet = pyqtSignal(str)       # releases_url
    error_occurred = pyqtSignal(str)        # user_friendly_message

    def run(self) -> None:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": f"{__app_name__.replace(' ', '-')}/{__version__}",
        }
        req = urllib.request.Request(GITHUB_API_LATEST_URL, headers=headers)

        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
                raw = resp.read().decode("utf-8")
                data = json.loads(raw)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                self.no_releases_yet.emit(GITHUB_RELEASES_URL)
                return
            if e.code in (403, 429):
                remaining = e.headers.get("X-RateLimit-Remaining") if e.headers else None
                if remaining == "0" or e.code == 429:
                    self.error_occurred.emit(
                        "Se alcanzó el límite de consultas de la API de GitHub. "
                        "Inténtalo nuevamente en unos minutos."
                    )
                    return
            self.error_occurred.emit(
                f"GitHub respondió con un error HTTP {e.code} al buscar actualizaciones."
            )
            return
        except urllib.error.URLError:
            self.error_occurred.emit(
                "No se pudo conectar con GitHub. Verifica tu conexión a Internet."
            )
            return
        except TimeoutError:
            self.error_occurred.emit(
                "Tiempo de espera agotado al consultar GitHub. Inténtalo de nuevo."
            )
            return
        except Exception as e:
            self.error_occurred.emit(f"Error inesperado al buscar actualizaciones: {e}")
            return

        tag_name = str(data.get("tag_name", "")).strip()
        if not tag_name:
            self.no_releases_yet.emit(GITHUB_RELEASES_URL)
            return

        remote_ver = tag_name.lstrip("vV")
        html_url = str(data.get("html_url") or GITHUB_RELEASES_URL)

        if not is_newer_version(remote_ver, __version__):
            self.up_to_date.emit(__version__, html_url)
            return

        asset_name, asset_url, asset_size = _select_windows_asset(data.get("assets", []))
        info = ReleaseInfo(
            tag_name=tag_name,
            version=remote_ver,
            html_url=html_url,
            body=str(data.get("body") or "").strip(),
            published_at=str(data.get("published_at") or "").strip(),
            asset_name=asset_name,
            asset_url=asset_url,
            asset_size=asset_size,
        )
        self.update_available.emit(info)


class UpdateDownloadWorker(QThread):
    """Descarga el paquete de actualización a una ruta temporal sin bloquear la UI."""

    progress = pyqtSignal(int)          # 0..100 (o -1 si tamaño desconocido)
    download_finished = pyqtSignal(str) # ruta del archivo descargado
    error_occurred = pyqtSignal(str)    # mensaje de error

    def __init__(self, url: str, filename: str, parent=None):
        super().__init__(parent)
        self._url = url
        self._filename = filename
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        headers = {
            "User-Agent": f"{__app_name__.replace(' ', '-')}/{__version__}",
        }
        req = urllib.request.Request(self._url, headers=headers)
        update_dir = os.path.join(tempfile.gettempdir(), "FotosUG_Updates")
        os.makedirs(update_dir, exist_ok=True)

        final_path = os.path.join(update_dir, self._filename)
        part_path = final_path + ".part"

        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                total_size = int(resp.headers.get("Content-Length", 0) or 0)
                downloaded = 0
                chunk_size = 16384

                with open(part_path, "wb") as out:
                    while True:
                        if self._cancelled:
                            break
                        chunk = resp.read(chunk_size)
                        if not chunk:
                            break
                        out.write(chunk)
                        downloaded += len(chunk)
                        if total_size > 0:
                            pct = min(100, int(downloaded * 100 / total_size))
                            self.progress.emit(pct)
                        else:
                            self.progress.emit(-1)

            if self._cancelled:
                if os.path.exists(part_path):
                    os.remove(part_path)
                self.error_occurred.emit("Descarga cancelada por el usuario.")
                return

            if os.path.exists(final_path):
                os.remove(final_path)
            os.replace(part_path, final_path)
            self.progress.emit(100)
            self.download_finished.emit(final_path)
        except Exception as e:
            if os.path.exists(part_path):
                try:
                    os.remove(part_path)
                except OSError:
                    pass
            self.error_occurred.emit(f"Error al descargar la actualización: {e}")


def apply_update_and_restart(downloaded_path: str) -> Tuple[bool, str]:
    """
    Prepara la aplicación segura de la actualización sin corromper el binario en uso.
    - En modo ejecutable congelado (PyInstaller), genera un script temporal .bat que
      espera a que termine el proceso actual, reemplaza el ejecutable (o extrae el .zip)
      y relanza Fotos UG.
    - En modo código fuente Python, abre la carpeta/instalador descargado de forma segura.
    """
    if not os.path.exists(downloaded_path):
        return False, "No se encontró el archivo descargado."

    is_frozen = getattr(sys, "frozen", False)
    lower_path = downloaded_path.lower()

    if not is_frozen:
        # Ejecución desde código fuente: abrir carpeta contenedora sin sobreescribir .py
        try:
            if sys.platform == "win32":
                subprocess.Popen(f'explorer /select,"{os.path.normpath(downloaded_path)}"', shell=True)
            return True, (
                "La actualización se descargó correctamente.\n"
                "Como estás ejecutando desde código fuente Python, se abrió la carpeta "
                "con el paquete descargado."
            )
        except Exception as e:
            return False, f"No se pudo abrir la carpeta de descarga: {e}"

    current_exe = os.path.abspath(sys.executable)
    app_dir = os.path.dirname(current_exe)
    pid = os.getpid()
    bat_path = os.path.join(tempfile.gettempdir(), f"fotos_ug_updater_{pid}.bat")

    if lower_path.endswith(".exe"):
        script = f"""@echo off
setlocal
:wait_loop
tasklist /FI "PID eq {pid}" 2>NUL | find /I "{pid}" >NUL
if "%ERRORLEVEL%"=="0" (
    timeout /t 1 /nobreak >NUL
    goto wait_loop
)
move /Y "{downloaded_path}" "{current_exe}"
start "" "{current_exe}"
del "%~f0"
"""
    elif lower_path.endswith(".zip"):
        extract_dir = os.path.join(tempfile.gettempdir(), f"FotosUG_Extract_{pid}")
        with zipfile.ZipFile(downloaded_path, "r") as zf:
            zf.extractall(extract_dir)
        script = f"""@echo off
setlocal
:wait_loop
tasklist /FI "PID eq {pid}" 2>NUL | find /I "{pid}" >NUL
if "%ERRORLEVEL%"=="0" (
    timeout /t 1 /nobreak >NUL
    goto wait_loop
)
xcopy /E /Y /I "{extract_dir}\\*" "{app_dir}\\" >NUL
rmdir /S /Q "{extract_dir}"
del /Q "{downloaded_path}"
start "" "{current_exe}"
del "%~f0"
"""
    else:
        return False, "Formato de paquete de actualización no soportado."

    try:
        with open(bat_path, "w", encoding="utf-8") as f:
            f.write(script)
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.Popen(
            ["cmd", "/c", bat_path],
            creationflags=creationflags,
            close_fds=True,
        )
        return True, "Reiniciando para aplicar la actualización..."
    except Exception as e:
        return False, f"No se pudo iniciar el instalador de actualización: {e}"
