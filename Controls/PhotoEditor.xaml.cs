using System;
using System.IO;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Shapes;
using System.Windows.Threading;
using FotosApp.Services;
using Microsoft.Win32;

namespace FotosApp.Controls
{
    public partial class PhotoEditor : UserControl
    {
        private string _filePath = string.Empty;
        private BitmapSource? _originalBitmap;
        private BitmapSource? _transformedBase;
        private BitmapSource? _currentRendered;

        private string _activeFilter = "Original";
        private readonly DispatcherTimer _debounceTimer;

        public event EventHandler? Closed;
        public event EventHandler<string>? Saved;

        public PhotoEditor()
        {
            InitializeComponent();

            _debounceTimer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(50) };
            _debounceTimer.Tick += (s, e) =>
            {
                _debounceTimer.Stop();
                ApplyCurrentPipeline();
            };

            InitFiltersUI();
            InitColorPalette();
        }

        public void LoadPhoto(string filePath)
        {
            _filePath = filePath;
            var bmp = ImageProcessingService.LoadBitmap(filePath);
            if (bmp != null)
            {
                _originalBitmap = bmp;
                _transformedBase = bmp;
                _currentRendered = bmp;
                ImgPreview.Source = bmp;

                DrawCanvas.Clear();
                CropLayer.ResetCrop();
                ResetAdjustmentsValues();
                _activeFilter = "Original";
            }
        }

        private void InitFiltersUI()
        {
            string[] filters = { "Original", "Vívido", "Cálido", "Frío", "B&W", "Sepia", "Cine", "Noir", "Pastel" };
            FiltersWrap.Children.Clear();

            foreach (var filter in filters)
            {
                var btn = new Button
                {
                    Content = filter,
                    Width = 85,
                    Height = 36,
                    Margin = new Thickness(0, 0, 8, 8),
                    Style = (Style)FindResource("FluentButton"),
                    Tag = filter
                };
                btn.Click += (s, e) =>
                {
                    _activeFilter = (string)btn.Tag;
                    TriggerPipeline();
                };
                FiltersWrap.Children.Add(btn);
            }
        }

        private void InitColorPalette()
        {
            Color[] colors = {
                Colors.Red, Colors.Orange, Colors.Yellow, Colors.LimeGreen,
                Colors.DeepSkyBlue, Colors.BlueViolet, Colors.White, Colors.Black
            };

            ColorPaletteWrap.Children.Clear();
            foreach (var col in colors)
            {
                var el = new Ellipse
                {
                    Width = 24,
                    Height = 24,
                    Margin = new Thickness(0, 0, 8, 8),
                    Fill = new SolidColorBrush(col),
                    Stroke = Brushes.White,
                    StrokeThickness = 1.5,
                    Cursor = Cursors.Hand
                };
                el.MouseDown += (s, e) => DrawCanvas.SetColor(col);
                ColorPaletteWrap.Children.Add(el);
            }
        }

        private void TabBtn_Click(object sender, RoutedEventArgs e)
        {
            if (sender is Button btn && btn.Tag != null)
            {
                int tabIdx = int.Parse(btn.Tag.ToString()!);
                PanelCrop.Visibility = tabIdx == 0 ? Visibility.Visible : Visibility.Collapsed;
                PanelAdjust.Visibility = tabIdx == 1 ? Visibility.Visible : Visibility.Collapsed;
                PanelFilters.Visibility = tabIdx == 2 ? Visibility.Visible : Visibility.Collapsed;
                PanelMarkup.Visibility = tabIdx == 3 ? Visibility.Visible : Visibility.Collapsed;

                CropLayer.Visibility = tabIdx == 0 ? Visibility.Visible : Visibility.Collapsed;
                DrawCanvas.Visibility = tabIdx == 3 ? Visibility.Visible : Visibility.Collapsed;
            }
        }

        private void TriggerPipeline()
        {
            _debounceTimer.Stop();
            _debounceTimer.Start();
        }

        private void ApplyCurrentPipeline()
        {
            if (_transformedBase == null) return;

            int b = (int)SliderBrightness.Value;
            int exp = (int)SliderExposure.Value;
            int c = (int)SliderContrast.Value;
            int hl = (int)SliderHighlights.Value;
            int sh = (int)SliderShadows.Value;
            int sat = (int)SliderSaturation.Value;
            int w = (int)SliderWarmth.Value;
            int t = (int)SliderTint.Value;
            int vig = (int)SliderVignette.Value;
            int intensity = (int)SliderFilterIntensity.Value;

            bool isClean = b == 0 && exp == 0 && c == 0 && hl == 0 && sh == 0 && sat == 0 && w == 0 && t == 0 && vig == 0 && _activeFilter == "Original";
            if (isClean)
            {
                _currentRendered = _transformedBase;
                ImgPreview.Source = _currentRendered;
                return;
            }

            var processed = ImageProcessingService.ApplyPipeline(
                _transformedBase,
                brightness: b,
                contrast: c,
                exposure: exp,
                highlights: hl,
                shadows: sh,
                saturation: sat,
                warmth: w,
                tint: t,
                vignette: vig,
                filterName: _activeFilter,
                filterIntensity: intensity
            );

            _currentRendered = processed;
            ImgPreview.Source = processed;
        }

        private void Adjustment_ValueChanged(object sender, RoutedPropertyChangedEventArgs<double> e)
        {
            if (IsLoaded) TriggerPipeline();
        }

        private void ResetAdjustmentsValues()
        {
            SliderBrightness.Value = 0;
            SliderExposure.Value = 0;
            SliderContrast.Value = 0;
            SliderHighlights.Value = 0;
            SliderShadows.Value = 0;
            SliderSaturation.Value = 0;
            SliderWarmth.Value = 0;
            SliderTint.Value = 0;
            SliderVignette.Value = 0;
            SliderFilterIntensity.Value = 100;
        }

        private void BtnResetAdjust_Click(object sender, RoutedEventArgs e)
        {
            ResetAdjustmentsValues();
            TriggerPipeline();
        }

        // --- Crop & Transforms ---
        private void ComboAspect_SelectionChanged(object sender, SelectionChangedEventArgs e)
        {
            if (CropLayer == null || _transformedBase == null) return;

            double? ratio = ComboAspect.SelectedIndex switch
            {
                1 => (double)_transformedBase.PixelWidth / _transformedBase.PixelHeight, // Original
                2 => 1.0,   // 1:1
                3 => 16.0 / 9.0, // 16:9
                4 => 9.0 / 16.0, // 9:16
                5 => 4.0 / 3.0,  // 4:3
                6 => 3.0 / 2.0,  // 3:2
                _ => null   // 0: Libre
            };

            CropLayer.SetAspectRatio(ratio);
        }

        private void BtnRotateL_Click(object sender, RoutedEventArgs e)
        {
            if (_transformedBase != null)
            {
                _transformedBase = ImageProcessingService.Rotate(_transformedBase, -90);
                TriggerPipeline();
            }
        }

        private void BtnRotateR_Click(object sender, RoutedEventArgs e)
        {
            if (_transformedBase != null)
            {
                _transformedBase = ImageProcessingService.Rotate(_transformedBase, 90);
                TriggerPipeline();
            }
        }

        private void BtnFlipH_Click(object sender, RoutedEventArgs e)
        {
            if (_transformedBase != null)
            {
                _transformedBase = ImageProcessingService.Flip(_transformedBase, true, false);
                TriggerPipeline();
            }
        }

        private void BtnResetCrop_Click(object sender, RoutedEventArgs e)
        {
            CropLayer.ResetCrop();
            ComboAspect.SelectedIndex = 0;
        }

        // --- Markup ---
        private void ToolBtn_Click(object sender, RoutedEventArgs e)
        {
            if (sender is Button btn && btn.Tag is string tool)
            {
                DrawCanvas.SetTool(tool);
            }
        }

        private void SliderBrushSize_ValueChanged(object sender, RoutedPropertyChangedEventArgs<double> e)
        {
            DrawCanvas?.SetBrushSize(e.NewValue);
        }

        private void BtnUndoDraw_Click(object sender, RoutedEventArgs e) => DrawCanvas.Undo();
        private void BtnRedoDraw_Click(object sender, RoutedEventArgs e) => DrawCanvas.Redo();
        private void BtnClearDraw_Click(object sender, RoutedEventArgs e) => DrawCanvas.Clear();

        // --- Compare ---
        private void BtnCompare_MouseDown(object sender, MouseButtonEventArgs e)
        {
            if (_originalBitmap != null)
            {
                ImgPreview.Source = _originalBitmap;
            }
        }

        private void BtnCompare_MouseUp(object sender, MouseButtonEventArgs e)
        {
            if (_currentRendered != null)
            {
                ImgPreview.Source = _currentRendered;
            }
        }

        // --- Save ---
        private BitmapSource GetFinalCompositedBitmap()
        {
            BitmapSource result = _currentRendered ?? _transformedBase ?? _originalBitmap!;

            // 1. Recorte si el usuario achicó el área
            var norm = CropLayer.NormalizedCrop;
            if (norm.Width < 0.98 || norm.Height < 0.98 || norm.X > 0.02 || norm.Y > 0.02)
            {
                int cx = (int)Math.Round(norm.X * result.PixelWidth);
                int cy = (int)Math.Round(norm.Y * result.PixelHeight);
                int cw = (int)Math.Round(norm.Width * result.PixelWidth);
                int ch = (int)Math.Round(norm.Height * result.PixelHeight);

                result = ImageProcessingService.Crop(result, new Int32Rect(cx, cy, cw, ch));
            }

            // 2. Anotaciones de dibujo
            if (DrawCanvas.HasDrawings)
            {
                var drawingBitmap = DrawCanvas.RenderToBitmap(result.PixelWidth, result.PixelHeight);
                if (drawingBitmap != null)
                {
                    var dv = new DrawingVisual();
                    using (var dc = dv.RenderOpen())
                    {
                        dc.DrawImage(result, new Rect(0, 0, result.PixelWidth, result.PixelHeight));
                        dc.DrawImage(drawingBitmap, new Rect(0, 0, result.PixelWidth, result.PixelHeight));
                    }
                    var merged = new RenderTargetBitmap(result.PixelWidth, result.PixelHeight, 96, 96, PixelFormats.Pbgra32);
                    merged.Render(dv);
                    merged.Freeze();
                    result = merged;
                }
            }

            return result;
        }

        private void BtnSave_Click(object sender, RoutedEventArgs e)
        {
            if (string.IsNullOrEmpty(_filePath)) return;

            try
            {
                var finalBmp = GetFinalCompositedBitmap();
                ImageProcessingService.SaveBitmap(finalBmp, _filePath, 92);
                Saved?.Invoke(this, _filePath);
                MessageBox.Show("Imagen guardada exitosamente.", "Fotos", MessageBoxButton.OK, MessageBoxImage.Information);
            }
            catch (Exception ex)
            {
                MessageBox.Show($"Error al guardar la imagen:\n{ex.Message}", "Fotos", MessageBoxButton.OK, MessageBoxImage.Error);
            }
        }

        private void BtnSaveCopy_Click(object sender, RoutedEventArgs e)
        {
            if (string.IsNullOrEmpty(_filePath)) return;

            string dir = System.IO.Path.GetDirectoryName(_filePath) ?? "";
            string name = System.IO.Path.GetFileNameWithoutExtension(_filePath);
            string ext = System.IO.Path.GetExtension(_filePath);

            var dlg = new SaveFileDialog
            {
                InitialDirectory = dir,
                FileName = $"{name}_editada{ext}",
                Filter = $"Formato actual (*{ext})|*{ext}|JPEG (*.jpg)|*.jpg|PNG (*.png)|*.png|Todos los archivos (*.*)|*.*"
            };

            if (dlg.ShowDialog() == true)
            {
                try
                {
                    var finalBmp = GetFinalCompositedBitmap();
                    ImageProcessingService.SaveBitmap(finalBmp, dlg.FileName, 92);
                    Saved?.Invoke(this, dlg.FileName);
                    MessageBox.Show("Copia guardada exitosamente.", "Fotos", MessageBoxButton.OK, MessageBoxImage.Information);
                }
                catch (Exception ex)
                {
                    MessageBox.Show($"Error al guardar copia:\n{ex.Message}", "Fotos", MessageBoxButton.OK, MessageBoxImage.Error);
                }
            }
        }

        private void BtnBack_Click(object sender, RoutedEventArgs e)
        {
            Closed?.Invoke(this, EventArgs.Empty);
        }
    }
}
