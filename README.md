# 📷 Fotos — Réplica de Microsoft Photos para Windows 11

<p align="center">
  <img src="https://img.shields.io/badge/.NET-8.0-512BD4?logo=dotnet&logoColor=white" alt=".NET 8"/>
  <img src="https://img.shields.io/badge/WPF-Desktop-0078D4?logo=windows&logoColor=white" alt="WPF"/>
  <img src="https://img.shields.io/badge/Fluent_Design-Windows_11-0078D4?logo=microsoft&logoColor=white" alt="Fluent Design"/>
  <img src="https://img.shields.io/badge/Licencia-MIT-green" alt="MIT License"/>
</p>

Réplica fiel de la aplicación **Fotos de Windows 11** construida desde cero con **C# / .NET 8 WPF**. Diseñada con estética **Fluent Design** (modo oscuro y claro, bordes redondeados, paleta de colores Windows 11 y barra de título oscura integrada mediante la API DWM nativa).

> **Sin dependencias externas.** Solo .NET 8 SDK — sin NuGet, sin paquetes de terceros.

---

## 🌟 Características

### 🖼️ Visor de Fotos
- **Zoom interactivo** enfocado al puntero del mouse (rueda de desplazamiento), con botones de aumento/reducción, ajuste automático a la ventana (`Ctrl+0`) y tamaño real 100% (`Ctrl+1`).
- **Paneo y arrastre** fluido de la imagen con cursor dinámico.
- **GIFs Animados** — reproducción continua y fluida con composición completa de fotogramas (soporta GIF89a con disposal methods y sub-rectángulos).
- **Navegación inmersiva** — botones flotantes laterales (anterior/siguiente) con desvanecimiento automático.
- **Drag & Drop** — arrastra cualquier archivo o carpeta directamente a la ventana.

### 🗂️ Galería y Explorador de Carpetas
- Navegación recursiva por subcarpetas con tarjetas interactivas.
- Cuadrícula responsiva con ajuste dinámico de columnas.
- Búsqueda en tiempo real por nombre de archivo y carpeta.
- Ordenamiento múltiple: fecha (reciente/antigua), nombre (A-Z / Z-A), tamaño.
- Carga asíncrona multihilo de miniaturas para interfaz siempre fluida.
- Pestaña de Favoritos con marcado por corazón.

### ✏️ Editor de Fotos Completo
- **Recorte** con cuadrícula de tercios y proporciones predefinidas (Libre, 1:1, 16:9, 4:3, 3:2, etc.).
- **Rotación** en pasos de 90°, volteo horizontal/vertical y enderezado (-45° a +45°).
- **Ajustes de Luz y Color** — brillo, contraste, exposición, luces, sombras, saturación, calidez, tinte, viñeta y nitidez.
- **Filtros** estilo Windows Photos (*Original, Vívido, Cálido, Frío, B&W, Sepia, Cine, Noir, Pastel*) con intensidad ajustable.
- **Herramientas de Dibujo** — pincel, resaltador semitransparente y borrador con colores y grosor ajustable.
- **Comparar** — mantén presionado para ver la imagen original vs. editada en vivo.
- Guardado seguro como copia o sobrescritura con respaldo.

### 📐 Cambiar Tamaño de Imagen
- Escalado por píxeles o porcentaje.
- Bloqueo automático de relación de aspecto.
- Control de calidad de compresión.

### 🎞️ Presentación de Diapositivas
- Modo pantalla completa sin marcos.
- Controles flotantes auto-ocultables en píldora translúcida.
- Pausar/reproducir y velocidad ajustable (2s, 4s, 6s, 10s).

### 📋 Panel de Información EXIF
- Dimensiones, resolución en Megapíxeles, tamaño de archivo.
- Fecha de captura y modificación.
- Cámara, modelo, objetivo, exposición, apertura, ISO, distancia focal.
- Botones de acción: Abrir en Explorador y Copiar ruta.

### 🎨 Temas y Diseño
- **Tema Oscuro y Claro** con cambio dinámico en tiempo real (`Ctrl+T`).
- Barra de título DWM nativa integrada con el tema activo.
- Tipografía Segoe UI Variable, bordes redondeados y animaciones suaves.

### 🔗 Integración Nativa con Windows
- **Papelera de Reciclaje** — envío seguro mediante `SHFileOperation` (Ctrl+Z para deshacer).
- **Fondo de Escritorio** — establecer la foto actual como wallpaper (`SystemParametersInfo`).
- **Explorador de Archivos** — abrir ubicación del archivo con selección (`explorer /select`).

---

## ⌨️ Atajos de Teclado

| Atajo | Acción |
|---|---|
| `→` / `←` | Foto siguiente / anterior |
| `Rueda del mouse` | Zoom enfocado al cursor |
| `Doble clic` | Alternar Ajustar a ventana ↔ 100% |
| `Ctrl + +` / `Ctrl + -` | Acercar / Alejar |
| `Ctrl + 0` | Ajustar a la ventana |
| `Ctrl + 1` | Tamaño real (100%) |
| `Ctrl + E` | Abrir editor de fotos |
| `Ctrl + R` | Girar 90° a la derecha |
| `Ctrl + S` | Guardar como copia |
| `Ctrl + O` | Abrir foto desde el disco |
| `Ctrl + C` | Copiar imagen al portapapeles |
| `Ctrl + T` | Alternar tema claro / oscuro |
| `Supr` | Eliminar (enviar a Papelera) |
| `F5` | Iniciar presentación |
| `F11` | Pantalla completa |
| `L` | Marcar / desmarcar favorito |
| `I` / `Alt + Enter` | Panel de información EXIF |
| `Esc` | Volver a galería / Salir |

---

## 📁 Estructura del Proyecto

```
CSharp/
├── App.xaml / App.xaml.cs              # Punto de entrada, temas dinámicos
├── MainWindow.xaml / .cs               # Ventana principal y navegación
├── Fotos_CSharp.csproj                 # Proyecto .NET 8 WPF
│
├── Controls/                           # Controles de interfaz
│   ├── PhotoViewer.xaml / .cs          # Visor con zoom, pan y GIF animado
│   ├── GalleryView.xaml / .cs          # Galería con búsqueda y ordenamiento
│   ├── PhotoEditor.xaml / .cs          # Editor completo de fotos
│   ├── InfoPanel.xaml / .cs            # Panel lateral EXIF
│   ├── CropOverlay.xaml / .cs          # Overlay de recorte interactivo
│   ├── DrawingCanvas.xaml / .cs        # Lienzo de dibujo/marcado
│   └── Filmstrip.xaml / .cs            # Tira de miniaturas
│
├── Dialogs/                            # Ventanas de diálogo
│   ├── AboutDialog.xaml / .cs          # Acerca de Fotos
│   ├── ResizeDialog.xaml / .cs         # Cambiar tamaño de imagen
│   └── SlideshowWindow.xaml / .cs      # Presentación de diapositivas
│
├── Services/                           # Lógica de negocio
│   ├── ImageProcessingService.cs       # Carga, rotación, recorte, resize, filtros
│   ├── GifAnimationService.cs          # Decodificación y composición de GIFs
│   ├── ExifService.cs                  # Lectura de metadatos EXIF
│   └── NativeMethods.cs               # P/Invoke: DWM, Shell32, Wallpaper
│
├── Models/                             # Modelos de datos
│   ├── ImageItem.cs                    # Modelo de imagen para galería
│   └── ExifMetadata.cs                 # Modelo de metadatos EXIF
│
└── Themes/                             # Recursos visuales
    ├── DarkTheme.xaml                  # Paleta tema oscuro
    ├── LightTheme.xaml                 # Paleta tema claro
    ├── Icons.xaml                      # Iconografía Fluent (PathGeometry)
    └── Styles.xaml                     # Estilos globales de controles
```

---

## 🚀 Requisitos

| Requisito | Versión |
|---|---|
| **Sistema Operativo** | Windows 10 (build 19041+) o Windows 11 |
| **.NET SDK** | 8.0 o superior |

> Verificar instalación: `dotnet --version`
>
> Descargar .NET 8: [https://dotnet.microsoft.com/download/dotnet/8.0](https://dotnet.microsoft.com/download/dotnet/8.0)

---

## 🔧 Instalación y Ejecución

### Opción 1: Doble clic en el lanzador
```
iniciar_fotos_csharp.bat
```

### Opción 2: Desde la terminal
```bash
cd CSharp
dotnet run
```

### Opción 3: Abrir una imagen directamente
```bash
dotnet run --project Fotos_CSharp.csproj -- "C:\Ruta\A\Tu\Foto.jpg"
```

### Opción 4: Compilar y ejecutar el binario
```bash
dotnet build
bin\Debug\net8.0-windows\Fotos.exe
```

---

## 📸 Formatos Soportados

| Formato | Extensión |
|---|---|
| JPEG | `.jpg`, `.jpeg` |
| PNG | `.png` |
| WebP | `.webp` |
| GIF (animado) | `.gif` |
| BMP | `.bmp` |
| TIFF | `.tiff`, `.tif` |
| ICO | `.ico` |

---

## 🤝 Contribuciones

¡Las contribuciones son bienvenidas! Para contribuir:

1. Haz un **fork** del repositorio.
2. Crea una rama para tu cambio: `git checkout -b feature/mi-mejora`.
3. Realiza tus cambios y haz commit: `git commit -m "Agregar mi mejora"`.
4. Envía un **Pull Request**.

---

## 📄 Licencia

Este proyecto está licenciado bajo la **Licencia MIT**. Consulta el archivo [LICENSE](LICENSE) para más detalles.

---

## 👤 Autor

Desarrollado por **Nobar**.

---

<p align="center">
  <i>Construido con ❤️ en C# / .NET 8 WPF</i>
</p>
