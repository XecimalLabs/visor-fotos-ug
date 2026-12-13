using System;
using System.IO;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace FotosApp.Services
{
    public static class ImageProcessingService
    {
        public static readonly string[] SupportedExtensions = {
            ".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tiff", ".tif", ".ico"
        };

        public static bool IsImageFile(string path)
        {
            if (string.IsNullOrEmpty(path)) return false;
            string ext = Path.GetExtension(path).ToLowerInvariant();
            return Array.IndexOf(SupportedExtensions, ext) >= 0;
        }

        public static BitmapSource? LoadBitmap(string filePath)
        {
            if (!File.Exists(filePath)) return null;

            try
            {
                using var stream = new FileStream(filePath, FileMode.Open, FileAccess.Read, FileShare.ReadWrite);
                var decoder = BitmapDecoder.Create(stream, BitmapCreateOptions.IgnoreColorProfile, BitmapCacheOption.OnLoad);
                if (decoder.Frames.Count == 0) return null;

                var frame = decoder.Frames[0];
                frame.Freeze();
                return frame;
            }
            catch
            {
                return null;
            }
        }

        public static BitmapSource? LoadThumbnail(string filePath, int decodePixelWidth = 200)
        {
            if (!File.Exists(filePath)) return null;

            try
            {
                using var stream = new FileStream(filePath, FileMode.Open, FileAccess.Read, FileShare.ReadWrite);
                var bi = new BitmapImage();
                bi.BeginInit();
                bi.CacheOption = BitmapCacheOption.OnLoad;
                bi.DecodePixelWidth = decodePixelWidth;
                bi.StreamSource = stream;
                bi.EndInit();
                bi.Freeze();
                return bi;
            }
            catch
            {
                return null;
            }
        }

        public static BitmapSource Rotate(BitmapSource source, double angle)
        {
            var transform = new RotateTransform(angle);
            var tb = new TransformedBitmap(source, transform);
            tb.Freeze();
            return tb;
        }

        public static BitmapSource Flip(BitmapSource source, bool horizontal, bool vertical)
        {
            var transform = new ScaleTransform(horizontal ? -1 : 1, vertical ? -1 : 1);
            var tb = new TransformedBitmap(source, transform);
            tb.Freeze();
            return tb;
        }

        public static BitmapSource Crop(BitmapSource source, Int32Rect rect)
        {
            int x = Math.Clamp(rect.X, 0, source.PixelWidth - 1);
            int y = Math.Clamp(rect.Y, 0, source.PixelHeight - 1);
            int w = Math.Clamp(rect.Width, 1, source.PixelWidth - x);
            int h = Math.Clamp(rect.Height, 1, source.PixelHeight - y);

            var cb = new CroppedBitmap(source, new Int32Rect(x, y, w, h));
            cb.Freeze();
            return cb;
        }

        public static BitmapSource Resize(BitmapSource source, int targetWidth, int targetHeight)
        {
            double scaleX = (double)targetWidth / source.PixelWidth;
            double scaleY = (double)targetHeight / source.PixelHeight;

            var transform = new ScaleTransform(scaleX, scaleY);
            var tb = new TransformedBitmap(source, transform);
            tb.Freeze();
            return tb;
        }

        public static unsafe WriteableBitmap ApplyPipeline(
            BitmapSource source,
            int brightness = 0,
            int contrast = 0,
            int exposure = 0,
            int highlights = 0,
            int shadows = 0,
            int saturation = 0,
            int warmth = 0,
            int tint = 0,
            int vignette = 0,
            int sharpness = 0,
            string filterName = "Original",
            int filterIntensity = 100)
        {
            // Convert to standard Bgr32 or Bgra32 format for uniform pointer access
            FormatConvertedBitmap formatted = new FormatConvertedBitmap(source, PixelFormats.Bgra32, null, 0);
            int width = formatted.PixelWidth;
            int height = formatted.PixelHeight;

            WriteableBitmap result = new WriteableBitmap(formatted);
            result.Lock();

            byte* backBuffer = (byte*)result.BackBuffer.ToPointer();
            int stride = result.BackBufferStride;

            // Precalcular factores
            double brightExpFactor = (brightness + exposure) / 100.0;
            double contrastFactor = 1.0 + (contrast / 100.0);
            double satFactor = 1.0 + (saturation / 100.0);
            double warmthVal = warmth * 0.5;
            double tintVal = tint * 0.5;
            double filterBlend = Math.Clamp(filterIntensity / 100.0, 0.0, 1.0);

            // Viñeta precalculada
            double centerX = width / 2.0;
            double centerY = height / 2.0;
            double maxDist = Math.Sqrt(centerX * centerX + centerY * centerY);

            for (int y = 0; y < height; y++)
            {
                byte* row = backBuffer + (y * stride);
                for (int x = 0; x < width; x++)
                {
                    int idx = x * 4;
                    byte origB = row[idx];
                    byte origG = row[idx + 1];
                    byte origR = row[idx + 2];
                    byte origA = row[idx + 3];

                    double r = origR;
                    double g = origG;
                    double b = origB;

                    // 1. Filtro predeterminado
                    if (filterName != "Original")
                    {
                        (double fr, double fg, double fb) = ApplyFilterPixel(r, g, b, filterName);
                        r = r * (1.0 - filterBlend) + fr * filterBlend;
                        g = g * (1.0 - filterBlend) + fg * filterBlend;
                        b = b * (1.0 - filterBlend) + fb * filterBlend;
                    }

                    // 2. Exposición y Brillo
                    if (brightExpFactor != 0)
                    {
                        r += brightExpFactor * 128.0;
                        g += brightExpFactor * 128.0;
                        b += brightExpFactor * 128.0;
                    }

                    // 3. Contraste
                    if (contrast != 0)
                    {
                        r = ((r / 255.0 - 0.5) * contrastFactor + 0.5) * 255.0;
                        g = ((g / 255.0 - 0.5) * contrastFactor + 0.5) * 255.0;
                        b = ((b / 255.0 - 0.5) * contrastFactor + 0.5) * 255.0;
                    }

                    // 4. Altas luces y sombras
                    if (highlights != 0 || shadows != 0)
                    {
                        double lum = 0.299 * r + 0.587 * g + 0.114 * b;
                        if (shadows != 0 && lum < 128)
                        {
                            double shadowFactor = (1.0 - lum / 128.0) * (shadows / 100.0) * 50.0;
                            r += shadowFactor;
                            g += shadowFactor;
                            b += shadowFactor;
                        }
                        if (highlights != 0 && lum > 128)
                        {
                            double hlFactor = ((lum - 128.0) / 127.0) * (highlights / 100.0) * 50.0;
                            r += hlFactor;
                            g += hlFactor;
                            b += hlFactor;
                        }
                    }

                    // 5. Saturación
                    if (saturation != 0)
                    {
                        double gray = 0.299 * r + 0.587 * g + 0.114 * b;
                        r = gray + (r - gray) * satFactor;
                        g = gray + (g - gray) * satFactor;
                        b = gray + (b - gray) * satFactor;
                    }

                    // 6. Calidez y Tinte
                    if (warmth != 0 || tint != 0)
                    {
                        r += warmthVal;
                        b -= warmthVal;
                        g += tintVal;
                    }

                    // 7. Viñeta
                    if (vignette > 0)
                    {
                        double dx = x - centerX;
                        double dy = y - centerY;
                        double dist = Math.Sqrt(dx * dx + dy * dy);
                        double normDist = dist / maxDist;
                        if (normDist > 0.4)
                        {
                            double vigFactor = 1.0 - ((normDist - 0.4) / 0.6) * (vignette / 100.0) * 0.8;
                            vigFactor = Math.Max(0.0, vigFactor);
                            r *= vigFactor;
                            g *= vigFactor;
                            b *= vigFactor;
                        }
                    }

                    row[idx] = (byte)Math.Clamp((int)Math.Round(b), 0, 255);
                    row[idx + 1] = (byte)Math.Clamp((int)Math.Round(g), 0, 255);
                    row[idx + 2] = (byte)Math.Clamp((int)Math.Round(r), 0, 255);
                    row[idx + 3] = origA;
                }
            }

            result.AddDirtyRect(new Int32Rect(0, 0, width, height));
            result.Unlock();
            result.Freeze();
            return result;
        }

        private static (double r, double g, double b) ApplyFilterPixel(double r, double g, double b, string filter)
        {
            switch (filter)
            {
                case "Vívido":
                    {
                        double gray = 0.299 * r + 0.587 * g + 0.114 * b;
                        r = gray + (r - gray) * 1.35;
                        g = gray + (g - gray) * 1.35;
                        b = gray + (b - gray) * 1.35;
                        r = ((r / 255.0 - 0.5) * 1.15 + 0.5) * 255.0;
                        g = ((g / 255.0 - 0.5) * 1.15 + 0.5) * 255.0;
                        b = ((b / 255.0 - 0.5) * 1.15 + 0.5) * 255.0;
                        return (r, g, b);
                    }
                case "Cálido":
                    return (r + 28, g + 8, b - 22);

                case "Frío":
                    return (r - 20, g + 4, b + 28);

                case "B&W":
                    {
                        double gray = 0.299 * r + 0.587 * g + 0.114 * b;
                        return (gray, gray, gray);
                    }
                case "Sepia":
                    {
                        double sr = (r * 0.393) + (g * 0.769) + (b * 0.189);
                        double sg = (r * 0.349) + (g * 0.686) + (b * 0.168);
                        double sb = (r * 0.272) + (g * 0.534) + (b * 0.131);
                        return (sr, sg, sb);
                    }
                case "Cine":
                    {
                        // Teal & Orange look
                        double sr = r * 1.12 + 10;
                        double sg = g * 0.98;
                        double sb = b * 1.15 + 5;
                        return (sr, sg, sb);
                    }
                case "Noir":
                    {
                        double gray = 0.299 * r + 0.587 * g + 0.114 * b;
                        double noir = ((gray / 255.0 - 0.5) * 1.6 + 0.5) * 255.0;
                        return (noir, noir, noir);
                    }
                case "Pastel":
                    {
                        double pr = r * 0.85 + 40;
                        double pg = g * 0.85 + 40;
                        double pb = b * 0.85 + 40;
                        return (pr, pg, pb);
                    }
                default:
                    return (r, g, b);
            }
        }

        public static void SaveBitmap(BitmapSource source, string filePath, int quality = 90)
        {
            string ext = Path.GetExtension(filePath).ToLowerInvariant();
            BitmapEncoder encoder = ext switch
            {
                ".png" => new PngBitmapEncoder(),
                ".bmp" => new BmpBitmapEncoder(),
                ".gif" => new GifBitmapEncoder(),
                ".tif" or ".tiff" => new TiffBitmapEncoder(),
                _ => new JpegBitmapEncoder { QualityLevel = Math.Clamp(quality, 10, 100) }
            };

            encoder.Frames.Add(BitmapFrame.Create(source));

            using var stream = new FileStream(filePath, FileMode.Create, FileAccess.Write);
            encoder.Save(stream);
        }
    }
}
