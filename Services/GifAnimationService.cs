using System;
using System.Collections.Generic;
using System.IO;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace FotosApp.Services
{
    public class GifFrame
    {
        public BitmapSource Bitmap { get; set; } = null!;
        public int DelayMs { get; set; } = 100;
    }

    public static class GifAnimationService
    {
        public static bool IsGif(string filePath)
        {
            if (string.IsNullOrEmpty(filePath)) return false;
            return string.Equals(Path.GetExtension(filePath), ".gif", StringComparison.OrdinalIgnoreCase);
        }

        public static List<GifFrame>? LoadFrames(string filePath)
        {
            if (!File.Exists(filePath)) return null;

            try
            {
                using var stream = new FileStream(filePath, FileMode.Open, FileAccess.Read, FileShare.ReadWrite);
                var decoder = new GifBitmapDecoder(stream, BitmapCreateOptions.None, BitmapCacheOption.OnLoad);

                if (decoder.Frames.Count <= 1) return null;

                // 1. Obtener tamaño del lienzo lógico
                int canvasWidth = decoder.Frames[0].PixelWidth;
                int canvasHeight = decoder.Frames[0].PixelHeight;

                foreach (var fr in decoder.Frames)
                {
                    var m = fr.Metadata as BitmapMetadata;
                    int l = GetInt(m, "/imgdesc/Left");
                    int t = GetInt(m, "/imgdesc/Top");
                    if (l + fr.PixelWidth > canvasWidth) canvasWidth = l + fr.PixelWidth;
                    if (t + fr.PixelHeight > canvasHeight) canvasHeight = t + fr.PixelHeight;
                }

                if (canvasWidth <= 0 || canvasHeight <= 0) return null;

                var frames = new List<GifFrame>(decoder.Frames.Count);
                BitmapSource? canvas = null;

                for (int i = 0; i < decoder.Frames.Count; i++)
                {
                    var fr = decoder.Frames[i];
                    var m = fr.Metadata as BitmapMetadata;

                    int left = GetInt(m, "/imgdesc/Left");
                    int top = GetInt(m, "/imgdesc/Top");
                    int disposal = GetInt(m, "/grctlext/Disposal");
                    int delayUnits = GetInt(m, "/grctlext/Delay");
                    int delayMs = delayUnits > 0 ? delayUnits * 10 : 100;
                    if (delayMs < 20) delayMs = 100;

                    var canvasBefore = canvas;

                    var dv = new DrawingVisual();
                    using (var dc = dv.RenderOpen())
                    {
                        if (canvas != null)
                        {
                            dc.DrawImage(canvas, new Rect(0, 0, canvasWidth, canvasHeight));
                        }
                        dc.DrawImage(fr, new Rect(left, top, fr.PixelWidth, fr.PixelHeight));
                    }

                    var rtb = new RenderTargetBitmap(canvasWidth, canvasHeight, 96, 96, PixelFormats.Pbgra32);
                    rtb.Render(dv);
                    rtb.Freeze();

                    frames.Add(new GifFrame
                    {
                        Bitmap = rtb,
                        DelayMs = delayMs
                    });

                    // Manejo de métodos de disposición (Disposal Methods según estándar GIF89a):
                    // 0 / 1: Dejar en su lugar (se dibuja encima en el siguiente fotograma)
                    // 2: Restaurar a fondo transparente
                    // 3: Restaurar al estado anterior a este fotograma
                    if (disposal == 2)
                    {
                        canvas = null;
                    }
                    else if (disposal == 3)
                    {
                        canvas = canvasBefore;
                    }
                    else
                    {
                        canvas = rtb;
                    }
                }

                return frames;
            }
            catch
            {
                return null;
            }
        }

        private static int GetInt(BitmapMetadata? meta, string query)
        {
            if (meta == null) return 0;
            try
            {
                var val = meta.GetQuery(query);
                if (val is ushort u) return u;
                if (val is int i) return i;
                if (val is byte b) return b;
                if (val is short s) return s;
                if (val is uint ui) return (int)ui;
            }
            catch { }
            return 0;
        }
    }
}
