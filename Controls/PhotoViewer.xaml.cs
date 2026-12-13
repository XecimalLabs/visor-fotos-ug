using System;
using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media.Animation;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using FotosApp.Services;

namespace FotosApp.Controls
{
    public partial class PhotoViewer : UserControl
    {
        private BitmapSource? _currentBitmap;
        private double _zoomFactor = 1.0;
        private double _fitScale = 1.0;
        private bool _isFitting = true;

        private Point _lastDragPoint;
        private bool _isPanning = false;

        private readonly DispatcherTimer _navFadeTimer;
        private readonly DispatcherTimer _zoomPillTimer;

        private DispatcherTimer? _gifTimer;
        private List<GifFrame>? _gifFrames;
        private int _currentGifIndex = 0;

        public event EventHandler<double>? ZoomChanged;
        public event EventHandler? NextRequested;
        public event EventHandler? PrevRequested;
        public event EventHandler<string>? FileDropped;

        public PhotoViewer()
        {
            InitializeComponent();

            _navFadeTimer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(2.5) };
            _navFadeTimer.Tick += (s, e) => FadeNavButtons(false);

            _zoomPillTimer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(1.5) };
            _zoomPillTimer.Tick += (s, e) => FadeZoomPill(false);

            Loaded += (s, e) => FitToWindow();
            Unloaded += (s, e) => StopAnimation();
            SizeChanged += (s, e) =>
            {
                if (_isFitting) FitToWindow();
            };
        }

        public BitmapSource? CurrentBitmap => _currentBitmap;
        public double ZoomFactor => _zoomFactor;

        public void LoadImage(string filePath)
        {
            StopAnimation();

            if (string.IsNullOrEmpty(filePath) || !File.Exists(filePath))
                return;

            try
            {
                if (GifAnimationService.IsGif(filePath))
                {
                    var gifFrames = GifAnimationService.LoadFrames(filePath);
                    if (gifFrames != null && gifFrames.Count > 1)
                    {
                        StartGifAnimation(gifFrames);
                        return;
                    }
                }

                var bmp = ImageProcessingService.LoadBitmap(filePath);
                if (bmp != null)
                {
                    SetBitmap(bmp);
                }
            }
            catch { }
        }

        public void StartGifAnimation(List<GifFrame> frames)
        {
            StopAnimation();
            _gifFrames = frames;
            _currentGifIndex = 0;

            SetBitmap(_gifFrames[0].Bitmap, stopAnimation: false);

            _gifTimer = new DispatcherTimer(DispatcherPriority.Render);
            _gifTimer.Interval = TimeSpan.FromMilliseconds(_gifFrames[0].DelayMs);
            _gifTimer.Tick += OnGifTimerTick;
            _gifTimer.Start();
        }

        private void OnGifTimerTick(object? sender, EventArgs e)
        {
            if (_gifFrames == null || _gifFrames.Count == 0 || _gifTimer == null) return;

            _currentGifIndex = (_currentGifIndex + 1) % _gifFrames.Count;
            var frame = _gifFrames[_currentGifIndex];
            _currentBitmap = frame.Bitmap;
            MainImage.Source = frame.Bitmap;

            _gifTimer.Interval = TimeSpan.FromMilliseconds(frame.DelayMs);
        }

        public void StopAnimation()
        {
            if (_gifTimer != null)
            {
                _gifTimer.Stop();
                _gifTimer.Tick -= OnGifTimerTick;
                _gifTimer = null;
            }
            _gifFrames = null;
            _currentGifIndex = 0;
        }

        public void SetBitmap(BitmapSource bitmap, bool stopAnimation = true)
        {
            if (stopAnimation && _gifFrames != null && !_gifFrames.Exists(f => f.Bitmap == bitmap))
            {
                StopAnimation();
            }

            _currentBitmap = bitmap;
            MainImage.Source = bitmap;
            _isFitting = true;
            FitToWindow();
        }

        public void FitToWindow()
        {
            if (_currentBitmap == null || ActualWidth <= 0 || ActualHeight <= 0) return;

            double viewW = Math.Max(100, ActualWidth - 20);
            double viewH = Math.Max(100, ActualHeight - 20);

            double scaleX = viewW / _currentBitmap.PixelWidth;
            double scaleY = viewH / _currentBitmap.PixelHeight;

            _fitScale = Math.Min(scaleX, scaleY);
            if (_fitScale > 1.0) _fitScale = 1.0; // No pixelar si la imagen es menor a la pantalla

            _zoomFactor = _fitScale;
            _isFitting = true;
            ApplyZoom();
        }

        public void SetActualSize()
        {
            _zoomFactor = 1.0;
            _isFitting = false;
            ApplyZoom();
        }

        public void ZoomIn()
        {
            SetZoom(_zoomFactor * 1.25);
        }

        public void ZoomOut()
        {
            SetZoom(_zoomFactor / 1.25);
        }

        public void SetZoom(double factor)
        {
            _zoomFactor = Math.Clamp(factor, 0.05, 30.0);
            _isFitting = false;
            ApplyZoom();
            ShowZoomPill();
        }

        private void ApplyZoom()
        {
            ImageScale.ScaleX = _zoomFactor;
            ImageScale.ScaleY = _zoomFactor;
            ZoomChanged?.Invoke(this, _zoomFactor);
        }

        private void ShowZoomPill()
        {
            TxtZoomLevel.Text = $"{(int)Math.Round(_zoomFactor * 100)}%";
            FadeZoomPill(true);
            _zoomPillTimer.Stop();
            _zoomPillTimer.Start();
        }

        private void FadeZoomPill(bool show)
        {
            var anim = new DoubleAnimation
            {
                To = show ? 1.0 : 0.0,
                Duration = TimeSpan.FromMilliseconds(250)
            };
            ZoomPill.BeginAnimation(OpacityProperty, anim);
        }

        private void FadeNavButtons(bool show)
        {
            var anim = new DoubleAnimation
            {
                To = show ? 1.0 : 0.0,
                Duration = TimeSpan.FromMilliseconds(200)
            };
            BtnPrev.BeginAnimation(OpacityProperty, anim);
            BtnNext.BeginAnimation(OpacityProperty, anim);
        }

        protected override void OnPreviewMouseWheel(MouseWheelEventArgs e)
        {
            base.OnPreviewMouseWheel(e);
            e.Handled = true;

            Point mousePos = e.GetPosition(ViewerScroll);
            double oldZoom = _zoomFactor;

            double delta = e.Delta > 0 ? 1.2 : (1.0 / 1.2);
            double newZoom = Math.Clamp(oldZoom * delta, 0.05, 30.0);

            _zoomFactor = newZoom;
            _isFitting = false;
            ApplyZoom();
            ShowZoomPill();

            // Desplazar para mantener el punto bajo el cursor
            double factor = newZoom / oldZoom;
            ViewerScroll.ScrollToHorizontalOffset((ViewerScroll.HorizontalOffset + mousePos.X) * factor - mousePos.X);
            ViewerScroll.ScrollToVerticalOffset((ViewerScroll.VerticalOffset + mousePos.Y) * factor - mousePos.Y);
        }

        protected override void OnMouseDown(MouseButtonEventArgs e)
        {
            base.OnMouseDown(e);
            if (e.ChangedButton == MouseButton.Left)
            {
                if (e.ClickCount == 2)
                {
                    // Doble clic: alternar entre Ajustar a pantalla y 100%
                    if (_isFitting || Math.Abs(_zoomFactor - _fitScale) < 0.05)
                    {
                        SetActualSize();
                    }
                    else
                    {
                        FitToWindow();
                    }
                    e.Handled = true;
                }
                else
                {
                    _isPanning = true;
                    _lastDragPoint = e.GetPosition(ViewerScroll);
                    ViewerScroll.CaptureMouse();
                    Cursor = Cursors.Hand;
                }
            }
        }

        protected override void OnMouseMove(MouseEventArgs e)
        {
            base.OnMouseMove(e);

            FadeNavButtons(true);
            _navFadeTimer.Stop();
            _navFadeTimer.Start();

            if (_isPanning && ViewerScroll.IsMouseCaptured)
            {
                Point current = e.GetPosition(ViewerScroll);
                double dx = current.X - _lastDragPoint.X;
                double dy = current.Y - _lastDragPoint.Y;

                ViewerScroll.ScrollToHorizontalOffset(ViewerScroll.HorizontalOffset - dx);
                ViewerScroll.ScrollToVerticalOffset(ViewerScroll.VerticalOffset - dy);

                _lastDragPoint = current;
            }
        }

        protected override void OnMouseUp(MouseButtonEventArgs e)
        {
            base.OnMouseUp(e);
            if (e.ChangedButton == MouseButton.Left && _isPanning)
            {
                _isPanning = false;
                ViewerScroll.ReleaseMouseCapture();
                Cursor = Cursors.Arrow;
            }
        }

        private void BtnPrev_Click(object sender, RoutedEventArgs e)
        {
            PrevRequested?.Invoke(this, EventArgs.Empty);
        }

        private void BtnNext_Click(object sender, RoutedEventArgs e)
        {
            NextRequested?.Invoke(this, EventArgs.Empty);
        }

        protected override void OnDragOver(DragEventArgs e)
        {
            base.OnDragOver(e);
            if (e.Data.GetDataPresent(DataFormats.FileDrop))
            {
                e.Effects = DragDropEffects.Copy;
                e.Handled = true;
            }
        }

        protected override void OnDrop(DragEventArgs e)
        {
            base.OnDrop(e);
            if (e.Data.GetDataPresent(DataFormats.FileDrop))
            {
                var files = (string[])e.Data.GetData(DataFormats.FileDrop);
                if (files.Length > 0)
                {
                    FileDropped?.Invoke(this, files[0]);
                }
            }
        }
    }
}
