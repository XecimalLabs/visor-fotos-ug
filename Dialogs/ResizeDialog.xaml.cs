using System;
using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Interop;
using FotosApp.Models;
using FotosApp.Services;
using Microsoft.Win32;

namespace FotosApp.Dialogs
{
    public partial class ResizeDialog : Window
    {
        private readonly string _filePath;
        private int _origWidth = 800;
        private int _origHeight = 600;
        private long _origSize = 0;
        private double _aspectRatio = 1.33;
        private bool _isUpdating = false;

        public string? SavedPath { get; private set; }

        public ResizeDialog(string filePath)
        {
            InitializeComponent();
            _filePath = filePath;

            LoadImageInfo();
        }

        private void Border_MouseDown(object sender, System.Windows.Input.MouseButtonEventArgs e)
        {
            if (e.ChangedButton == System.Windows.Input.MouseButton.Left)
            {
                DragMove();
            }
        }

        private void LoadImageInfo()
        {
            try
            {
                var fi = new FileInfo(_filePath);
                _origSize = fi.Length;

                var bmp = ImageProcessingService.LoadBitmap(_filePath);
                if (bmp != null)
                {
                    _origWidth = bmp.PixelWidth;
                    _origHeight = bmp.PixelHeight;
                }
            }
            catch { }

            _aspectRatio = (double)_origWidth / Math.Max(1, _origHeight);
            TxtOrigInfo.Text = $"Tamaño original: {_origWidth} × {_origHeight} px ({ImageItem.FormatBytes(_origSize)})";

            _isUpdating = true;
            TxtWidth.Text = _origWidth.ToString();
            TxtHeight.Text = _origHeight.ToString();
            _isUpdating = false;
        }

        private void Mode_Checked(object sender, RoutedEventArgs e)
        {
            if (!IsLoaded) return;
            _isUpdating = true;

            if (RbPixels.IsChecked == true)
            {
                LblWidth.Text = "Ancho (px)";
                LblHeight.Text = "Alto (px)";
                TxtWidth.Text = _origWidth.ToString();
                TxtHeight.Text = _origHeight.ToString();
            }
            else
            {
                LblWidth.Text = "Ancho (%)";
                LblHeight.Text = "Alto (%)";
                TxtWidth.Text = "100";
                TxtHeight.Text = "100";
            }

            _isUpdating = false;
        }

        private void TxtWidth_TextChanged(object sender, TextChangedEventArgs e)
        {
            if (_isUpdating || CbAspect.IsChecked != true) return;
            if (int.TryParse(TxtWidth.Text, out int w) && w > 0)
            {
                _isUpdating = true;
                if (RbPixels.IsChecked == true)
                {
                    int newH = Math.Max(1, (int)Math.Round(w / _aspectRatio));
                    TxtHeight.Text = newH.ToString();
                }
                else
                {
                    TxtHeight.Text = w.ToString();
                }
                _isUpdating = false;
            }
        }

        private void TxtHeight_TextChanged(object sender, TextChangedEventArgs e)
        {
            if (_isUpdating || CbAspect.IsChecked != true) return;
            if (int.TryParse(TxtHeight.Text, out int h) && h > 0)
            {
                _isUpdating = true;
                if (RbPixels.IsChecked == true)
                {
                    int newW = Math.Max(1, (int)Math.Round(h * _aspectRatio));
                    TxtWidth.Text = newW.ToString();
                }
                else
                {
                    TxtWidth.Text = h.ToString();
                }
                _isUpdating = false;
            }
        }

        private void SliderQuality_ValueChanged(object sender, RoutedPropertyChangedEventArgs<double> e)
        {
            if (TxtQualityVal != null)
            {
                TxtQualityVal.Text = $"{(int)e.NewValue}%";
            }
        }

        private void BtnCancel_Click(object sender, RoutedEventArgs e)
        {
            DialogResult = false;
            Close();
        }

        private void BtnSave_Click(object sender, RoutedEventArgs e)
        {
            if (!int.TryParse(TxtWidth.Text, out int w) || !int.TryParse(TxtHeight.Text, out int h) || w <= 0 || h <= 0)
            {
                MessageBox.Show("Por favor introduzca dimensiones válidas.", "Fotos", MessageBoxButton.OK, MessageBoxImage.Warning);
                return;
            }

            int targetW = RbPixels.IsChecked == true ? w : Math.Max(1, (int)Math.Round(_origWidth * (w / 100.0)));
            int targetH = RbPixels.IsChecked == true ? h : Math.Max(1, (int)Math.Round(_origHeight * (h / 100.0)));

            string dir = Path.GetDirectoryName(_filePath) ?? "";
            string name = Path.GetFileNameWithoutExtension(_filePath);
            string ext = Path.GetExtension(_filePath);

            var dlg = new SaveFileDialog
            {
                InitialDirectory = dir,
                FileName = $"{name}_redimensionada{ext}",
                Filter = $"Formato actual (*{ext})|*{ext}|JPEG (*.jpg)|*.jpg|PNG (*.png)|*.png|Todos los archivos (*.*)|*.*"
            };

            if (dlg.ShowDialog() == true)
            {
                try
                {
                    var bmp = ImageProcessingService.LoadBitmap(_filePath);
                    if (bmp != null)
                    {
                        var resized = ImageProcessingService.Resize(bmp, targetW, targetH);
                        ImageProcessingService.SaveBitmap(resized, dlg.FileName, (int)SliderQuality.Value);
                        SavedPath = dlg.FileName;
                        DialogResult = true;
                        Close();
                    }
                }
                catch (Exception ex)
                {
                    MessageBox.Show($"Error al redimensionar imagen:\n{ex.Message}", "Fotos", MessageBoxButton.OK, MessageBoxImage.Error);
                }
            }
        }
    }
}
