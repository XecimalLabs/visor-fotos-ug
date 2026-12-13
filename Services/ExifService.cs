using System;
using System.IO;
using System.Windows.Media.Imaging;
using FotosApp.Models;

namespace FotosApp.Services
{
    public static class ExifService
    {
        public static ExifMetadata GetMetadata(string filePath)
        {
            var meta = new ExifMetadata
            {
                FilePath = filePath,
                FileName = Path.GetFileName(filePath)
            };

            if (!File.Exists(filePath))
                return meta;

            try
            {
                var fi = new FileInfo(filePath);
                meta.FileSize = fi.Length;
                meta.DateModified = fi.LastWriteTime.ToString("dd/MM/yyyy HH:mm:ss");
                meta.FileType = fi.Extension.ToUpperInvariant().TrimStart('.') + " Archivo de imagen";

                using var stream = new FileStream(filePath, FileMode.Open, FileAccess.Read, FileShare.ReadWrite);
                var decoder = BitmapDecoder.Create(stream, BitmapCreateOptions.IgnoreColorProfile, BitmapCacheOption.None);
                if (decoder.Frames.Count > 0)
                {
                    var frame = decoder.Frames[0];
                    int w = frame.PixelWidth;
                    int h = frame.PixelHeight;
                    meta.Dimensions = $"{w} × {h} px";
                    if (w > 0 && h > 0)
                    {
                        double mp = (w * h) / 1_000_000.0;
                        meta.Megapixels = $"{mp:0.1} MP";
                    }

                    if (frame.Metadata is BitmapMetadata bmd)
                    {
                        meta.CameraMake = QueryString(bmd, "/app1/ifd/{ushort=271}") ?? meta.CameraMake;
                        meta.CameraModel = QueryString(bmd, "/app1/ifd/{ushort=272}") ?? meta.CameraModel;
                        meta.Lens = QueryString(bmd, "/app1/ifd/exif/{ushort=42036}") ?? QueryString(bmd, "/app1/ifd/exif/{ushort=42035}") ?? meta.Lens;

                        // Date taken
                        string? dateTaken = QueryString(bmd, "/app1/ifd/exif/{ushort=36867}") ?? bmd.DateTaken;
                        if (!string.IsNullOrEmpty(dateTaken))
                        {
                            meta.DateTaken = dateTaken;
                        }

                        // Exposure time
                        object? expTime = bmd.GetQuery("/app1/ifd/exif/{ushort=33434}");
                        if (expTime != null)
                        {
                            meta.ExposureTime = FormatExposureTime(expTime);
                        }

                        // F-number
                        object? fNum = bmd.GetQuery("/app1/ifd/exif/{ushort=33437}");
                        if (fNum != null)
                        {
                            meta.FNumber = FormatFNumber(fNum);
                        }

                        // ISO
                        object? iso = bmd.GetQuery("/app1/ifd/exif/{ushort=34855}");
                        if (iso != null)
                        {
                            meta.Iso = $"ISO {iso}";
                        }

                        // Focal length
                        object? focal = bmd.GetQuery("/app1/ifd/exif/{ushort=37386}");
                        if (focal != null)
                        {
                            meta.FocalLength = FormatFocalLength(focal);
                        }
                    }
                }
            }
            catch
            {
                // Fallback silencioso en caso de archivos que no contienen EXIF o con formato atípico
            }

            return meta;
        }

        private static string? QueryString(BitmapMetadata bmd, string query)
        {
            try
            {
                if (bmd.ContainsQuery(query))
                {
                    object? val = bmd.GetQuery(query);
                    string? str = val?.ToString()?.Trim();
                    return string.IsNullOrEmpty(str) ? null : str;
                }
            }
            catch { }
            return null;
        }

        private static string FormatExposureTime(object val)
        {
            if (val is ulong ul)
            {
                uint num = (uint)(ul & 0xFFFFFFFF);
                uint den = (uint)(ul >> 32);
                if (den > 0)
                {
                    if (num == 1) return $"1/{den} s";
                    double sec = (double)num / den;
                    if (sec < 1.0) return $"1/{(int)Math.Round(1.0 / sec)} s";
                    return $"{sec:0.#} s";
                }
            }
            return $"{val} s";
        }

        private static string FormatFNumber(object val)
        {
            if (val is ulong ul)
            {
                uint num = (uint)(ul & 0xFFFFFFFF);
                uint den = (uint)(ul >> 32);
                if (den > 0)
                {
                    double f = (double)num / den;
                    return $"f/{f:0.#}";
                }
            }
            return $"f/{val}";
        }

        private static string FormatFocalLength(object val)
        {
            if (val is ulong ul)
            {
                uint num = (uint)(ul & 0xFFFFFFFF);
                uint den = (uint)(ul >> 32);
                if (den > 0)
                {
                    double mm = (double)num / den;
                    return $"{mm:0.#} mm";
                }
            }
            return $"{val} mm";
        }
    }
}
