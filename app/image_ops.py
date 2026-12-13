"""
Motor de procesamiento de imágenes y extracción de metadatos EXIF.
Optimizado con Pillow para alto rendimiento, bajo consumo de RAM y cero bloqueos.
"""

import os
import math
from typing import Dict, Any, Optional, Tuple
from PIL import Image, ImageEnhance, ImageFilter, ImageOps, ExifTags
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtCore import Qt

SUPPORTED_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tiff", ".tif", ".ico"
}

def is_image_file(path: str) -> bool:
    """Verifica si una ruta corresponde a un formato de imagen soportado."""
    ext = os.path.splitext(path)[1].lower()
    return ext in SUPPORTED_EXTENSIONS

def load_image(file_path: str) -> Optional[Image.Image]:
    """Carga una imagen corrigiendo automáticamente la orientación EXIF y liberando el handle del archivo."""
    try:
        with Image.open(file_path) as raw_img:
            img = ImageOps.exif_transpose(raw_img)
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGBA" if "transparency" in img.info or img.mode == "P" else "RGB")
            else:
                img = img.copy()
            return img
    except Exception as e:
        print(f"Error cargando imagen {file_path}: {e}")
        return None

def pil_to_qimage(pil_img: Image.Image) -> QImage:
    """Convierte una imagen Pillow a QImage preservando colores fieles y thread-safe."""
    # Asegurar conversión correcta de modos especiales (P, CMYK, LA, I, F, etc.)
    if pil_img.mode == "RGBA":
        data = pil_img.tobytes("raw", "RGBA")
        bytes_per_line = pil_img.width * 4
        qimage = QImage(data, pil_img.width, pil_img.height, bytes_per_line, QImage.Format.Format_RGBA8888)
    elif pil_img.mode == "RGB":
        data = pil_img.tobytes("raw", "RGB")
        bytes_per_line = pil_img.width * 3
        qimage = QImage(data, pil_img.width, pil_img.height, bytes_per_line, QImage.Format.Format_RGB888)
    else:
        # Convertir cualquier modo no estándar a RGB con manejo especial
        if pil_img.mode in ("LA", "PA"):
            pil_img = pil_img.convert("RGBA")
            data = pil_img.tobytes("raw", "RGBA")
            bytes_per_line = pil_img.width * 4
            qimage = QImage(data, pil_img.width, pil_img.height, bytes_per_line, QImage.Format.Format_RGBA8888)
        else:
            pil_img = pil_img.convert("RGB")
            data = pil_img.tobytes("raw", "RGB")
            bytes_per_line = pil_img.width * 3
            qimage = QImage(data, pil_img.width, pil_img.height, bytes_per_line, QImage.Format.Format_RGB888)
    
    return qimage.copy()

def pil_to_qpixmap(pil_img: Image.Image) -> QPixmap:
    """Convierte una imagen Pillow a QPixmap con alta fidelidad y rendimiento."""
    return QPixmap.fromImage(pil_to_qimage(pil_img))

def qpixmap_to_pil(pixmap: QPixmap) -> Image.Image:
    """Convierte un QPixmap a imagen Pillow."""
    qimage = pixmap.toImage().convertToFormat(QImage.Format.Format_RGBA8888)
    width = qimage.width()
    height = qimage.height()
    ptr = qimage.bits()
    ptr.setsize(height * width * 4)
    arr = bytes(ptr)
    return Image.frombytes("RGBA", (width, height), arr)

def get_image_metadata(file_path: str) -> Dict[str, Any]:
    """Extrae metadatos EXIF completos y propiedades del archivo."""
    ext = os.path.splitext(file_path)[1].lstrip(".").upper()
    meta = {
        "file_name": os.path.basename(file_path),
        "file_path": file_path,
        "file_size": 0,
        "file_type": ext if ext else "Imagen",
        "dimensions": "0 × 0",
        "megapixels": "0 MP",
        "date_taken": "No disponible",
        "date_modified": "No disponible",
        "camera_make": "No disponible",
        "camera_model": "No disponible",
        "lens": "No disponible",
        "exposure_time": "No disponible",
        "f_number": "No disponible",
        "iso": "No disponible",
        "focal_length": "No disponible",
        "flash": "No disponible"
    }

    try:
        stat = os.stat(file_path)
        meta["file_size"] = stat.st_size
        import datetime
        meta["date_modified"] = datetime.datetime.fromtimestamp(stat.st_mtime).strftime("%d/%m/%Y %H:%M:%S")

        with Image.open(file_path) as img:
            w, h = img.size
            meta["dimensions"] = f"{w} × {h}"
            mp = (w * h) / 1_000_000
            meta["megapixels"] = f"{mp:.1f} MP"
            if img.format:
                meta["file_type"] = img.format.upper()

            exif_raw = img.getexif()
            if exif_raw:
                exif_dict = {}
                for tag_id, value in exif_raw.items():
                    tag = ExifTags.TAGS.get(tag_id, tag_id)
                    exif_dict[tag] = value
                
                # Buscar también en sub-IFD
                for sub_id in [ExifTags.IFD.Exif, ExifTags.IFD.GPSInfo]:
                    try:
                        sub_data = exif_raw.get_ifd(sub_id)
                        for tag_id, value in sub_data.items():
                            tag = ExifTags.TAGS.get(tag_id, tag_id)
                            exif_dict[tag] = value
                    except Exception:
                        pass

                if "Make" in exif_dict:
                    meta["camera_make"] = str(exif_dict["Make"]).strip()
                if "Model" in exif_dict:
                    meta["camera_model"] = str(exif_dict["Model"]).strip()
                if "LensModel" in exif_dict:
                    meta["lens"] = str(exif_dict["LensModel"]).strip()
                if "DateTimeOriginal" in exif_dict:
                    meta["date_taken"] = str(exif_dict["DateTimeOriginal"]).strip()
                elif "DateTime" in exif_dict:
                    meta["date_taken"] = str(exif_dict["DateTime"]).strip()
                
                if "ExposureTime" in exif_dict:
                    val = exif_dict["ExposureTime"]
                    if isinstance(val, (int, float)):
                        if val > 0 and val < 1:
                            meta["exposure_time"] = f"1/{int(round(1/val))} s"
                        else:
                            meta["exposure_time"] = f"{val:.1f} s"
                    else:
                        meta["exposure_time"] = str(val)

                if "FNumber" in exif_dict:
                    val = exif_dict["FNumber"]
                    try:
                        meta["f_number"] = f"f/{float(val):.1f}"
                    except Exception:
                        meta["f_number"] = f"f/{val}"

                if "ISOSpeedRatings" in exif_dict:
                    meta["iso"] = f"ISO {exif_dict['ISOSpeedRatings']}"
                elif "PhotographicSensitivity" in exif_dict:
                    meta["iso"] = f"ISO {exif_dict['PhotographicSensitivity']}"

                if "FocalLength" in exif_dict:
                    val = exif_dict["FocalLength"]
                    try:
                        meta["focal_length"] = f"{float(val):.0f} mm"
                    except Exception:
                        meta["focal_length"] = f"{val} mm"
    except Exception as e:
        print(f"Error leyendo metadatos de {file_path}: {e}")

    return meta

def format_file_size(size_bytes: int) -> str:
    """Convierte bytes a formato legible (KB, MB, GB)."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    elif size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.2f} MB"
    else:
        return f"{size_bytes / (1024 * 1024 * 1024):.2f} GB"

def apply_color_balance(img: Image.Image, warmth: int, tint: int) -> Image.Image:
    """Ajusta temperatura de color (cálido/frío) y tinte (verde/magenta)."""
    if warmth == 0 and tint == 0:
        return img
    
    # Trabajar en modo RGB
    mode = img.mode
    has_alpha = mode == "RGBA"
    if has_alpha:
        r, g, b, a = img.split()
    else:
        r, g, b = img.split()

    # Factor de calidez (-100 a +100): positivo suma rojo y resta azul
    w_factor = warmth / 250.0
    r_factor = 1.0 + w_factor
    b_factor = 1.0 - w_factor

    # Factor de tinte (-100 a +100): positivo suma magenta (rojo+azul) y resta verde
    t_factor = tint / 350.0
    g_factor = 1.0 - t_factor

    r = r.point(lambda p: min(255, max(0, int(p * r_factor))))
    g = g.point(lambda p: min(255, max(0, int(p * g_factor))))
    b = b.point(lambda p: min(255, max(0, int(p * b_factor))))

    if has_alpha:
        return Image.merge("RGBA", (r, g, b, a))
    return Image.merge("RGB", (r, g, b))

def apply_highlights_shadows(img: Image.Image, highlights: int, shadows: int) -> Image.Image:
    """Ajusta altas luces y sombras de forma independiente."""
    if highlights == 0 and shadows == 0:
        return img
    
    has_alpha = img.mode == "RGBA"
    if has_alpha:
        channels = list(img.split())
        rgb_channels = channels[:3]
    else:
        rgb_channels = list(img.split())

    h_norm = highlights / 150.0
    s_norm = shadows / 150.0

    def tone_curve(p: int) -> int:
        norm = p / 255.0
        # Ajuste de sombras (afecta más a tonos oscuros < 0.5)
        if s_norm != 0:
            shadow_weight = max(0.0, 1.0 - norm * 2.0)
            norm += s_norm * shadow_weight * 0.25
        # Ajuste de altas luces (afecta más a tonos claros > 0.5)
        if h_norm != 0:
            highlight_weight = max(0.0, (norm - 0.5) * 2.0)
            norm += h_norm * highlight_weight * 0.25
        return min(255, max(0, int(norm * 255)))

    adjusted_rgb = [ch.point(tone_curve) for ch in rgb_channels]
    if has_alpha:
        return Image.merge("RGBA", (adjusted_rgb[0], adjusted_rgb[1], adjusted_rgb[2], channels[3]))
    return Image.merge("RGB", tuple(adjusted_rgb))

def apply_vignette(img: Image.Image, intensity: int) -> Image.Image:
    """Aplica viñeta radial oscura a la imagen."""
    if intensity <= 0:
        return img
    
    w, h = img.size
    # Crear máscara de viñeta radial
    mask = Image.new("L", (w, h), 255)
    # Dibujar viñeta con degradado radial
    cx, cy = w / 2, h / 2
    max_dist = math.hypot(cx, cy)
    factor = (intensity / 100.0) * 0.85

    # Optimización: si la imagen es grande, crear máscara a baja resolución y redimensionar
    scale = min(1.0, 400.0 / max(w, h))
    sw, sh = max(10, int(w * scale)), max(10, int(h * scale))
    scx, scy = sw / 2, sh / 2
    s_max_dist = math.hypot(scx, scy)

    s_mask = Image.new("L", (sw, sh))
    pixels = s_mask.load()
    for y in range(sh):
        for x in range(sw):
            dist = math.hypot(x - scx, y - scy)
            norm_dist = dist / s_max_dist
            if norm_dist < 0.4:
                val = 255
            else:
                drop = (norm_dist - 0.4) / 0.6
                val = int(255 * (1.0 - drop * factor))
            pixels[x, y] = min(255, max(0, val))

    mask = s_mask.resize((w, h), Image.Resampling.BILINEAR)
    black = Image.new(img.mode, (w, h), 0)
    return Image.composite(img, black, mask)

def apply_filters(img: Image.Image, filter_name: str, intensity: int = 100) -> Image.Image:
    """Aplica filtros predefinidos idénticos a Fotos de Windows."""
    if filter_name == "Original" or intensity <= 0:
        return img
    
    result = img.copy()
    if filter_name == "Vívido":
        result = ImageEnhance.Color(result).enhance(1.4)
        result = ImageEnhance.Contrast(result).enhance(1.15)
        result = ImageEnhance.Sharpness(result).enhance(1.2)
    elif filter_name == "Cálido":
        result = apply_color_balance(result, 50, 0)
        result = ImageEnhance.Color(result).enhance(1.15)
    elif filter_name == "Frío":
        result = apply_color_balance(result, -50, 0)
        result = ImageEnhance.Contrast(result).enhance(1.05)
    elif filter_name == "B&W":
        bw = ImageOps.grayscale(result).convert("RGB" if result.mode == "RGB" else "RGBA")
        result = ImageEnhance.Contrast(bw).enhance(1.3)
    elif filter_name == "Sepia":
        bw = ImageOps.grayscale(result)  # Modo "L" necesario para colorize
        sepia = ImageOps.colorize(bw, "#2e1a05", "#f0dfb7")
        result = sepia if result.mode == "RGB" else sepia.convert("RGBA")
    elif filter_name == "Cine":
        # Teal & Orange look
        result = apply_color_balance(result, 30, -15)
        result = ImageEnhance.Contrast(result).enhance(1.2)
        result = apply_highlights_shadows(result, -20, 20)
    elif filter_name == "Noir":
        bw = ImageOps.grayscale(result).convert("RGB" if result.mode == "RGB" else "RGBA")
        result = ImageEnhance.Contrast(bw).enhance(1.6)
        result = apply_vignette(result, 40)
    elif filter_name == "Pastel":
        result = ImageEnhance.Color(result).enhance(0.8)
        result = ImageEnhance.Brightness(result).enhance(1.08)
        result = ImageEnhance.Contrast(result).enhance(0.9)

    if intensity < 100:
        blend_factor = intensity / 100.0
        return Image.blend(img.convert("RGBA"), result.convert("RGBA"), blend_factor)
    return result

def process_image_pipeline(
    base_img: Image.Image,
    brightness: int = 0,
    contrast: int = 0,
    exposure: int = 0,
    highlights: int = 0,
    shadows: int = 0,
    saturation: int = 0,
    warmth: int = 0,
    tint: int = 0,
    vignette: int = 0,
    sharpness: int = 0,
    filter_name: str = "Original",
    filter_intensity: int = 100
) -> Image.Image:
    """Ejecuta el pipeline completo de ajustes con máximo rendimiento."""
    img = base_img.copy()

    # 1. Filtro
    if filter_name != "Original":
        img = apply_filters(img, filter_name, filter_intensity)

    # 2. Exposición y Brillo
    total_bright = (brightness + exposure) / 100.0
    if total_bright != 0:
        factor = 1.0 + total_bright
        img = ImageEnhance.Brightness(img).enhance(max(0.0, factor))

    # 3. Contraste
    if contrast != 0:
        factor = 1.0 + (contrast / 100.0)
        img = ImageEnhance.Contrast(img).enhance(max(0.0, factor))

    # 4. Altas luces y sombras
    if highlights != 0 or shadows != 0:
        img = apply_highlights_shadows(img, highlights, shadows)

    # 5. Saturación
    if saturation != 0:
        factor = 1.0 + (saturation / 100.0)
        img = ImageEnhance.Color(img).enhance(max(0.0, factor))

    # 6. Balance de color (Calidez y Tinte)
    if warmth != 0 or tint != 0:
        img = apply_color_balance(img, warmth, tint)

    # 7. Nitidez
    if sharpness > 0:
        factor = 1.0 + (sharpness / 30.0)
        img = ImageEnhance.Sharpness(img).enhance(factor)

    # 8. Viñeta
    if vignette > 0:
        img = apply_vignette(img, vignette)

    return img
