using System;
using System.Collections.Generic;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Animation;
using System.Windows.Threading;
using FotosApp.Services;

namespace FotosApp.Dialogs
{
    public partial class SlideshowWindow : Window
    {
        private readonly List<string> _files;
        private int _currentIndex;
        private bool _isPlaying = true;
        private int _intervalMs = 4000;

        private readonly DispatcherTimer _slideTimer;
        private readonly DispatcherTimer _hideControlsTimer;

        public event EventHandler<int>? IndexChanged;

        public SlideshowWindow(List<string> files, int startIndex = 0)
        {
            InitializeComponent();
            _files = files;
            _currentIndex = Math.Clamp(startIndex, 0, Math.Max(0, files.Count - 1));

            _slideTimer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(_intervalMs) };
            _slideTimer.Tick += (s, e) => NextPhoto();

            _hideControlsTimer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(3) };
            _hideControlsTimer.Tick += (s, e) => FadeControls(false);

            Loaded += (s, e) =>
            {
                DisplayCurrentPhoto();
                _slideTimer.Start();
                _hideControlsTimer.Start();
            };
        }

        protected override void OnClosed(EventArgs e)
        {
            base.OnClosed(e);
            _slideTimer.Stop();
            _hideControlsTimer.Stop();
            IndexChanged = null;
        }

        public int CurrentIndex => _currentIndex;

        private void DisplayCurrentPhoto()
        {
            if (_files.Count == 0) return;

            string path = _files[_currentIndex];
            var bmp = ImageProcessingService.LoadBitmap(path);
            if (bmp != null)
            {
                SlideImage.Source = bmp;
            }

            IndexChanged?.Invoke(this, _currentIndex);
        }

        private void NextPhoto()
        {
            if (_files.Count == 0) return;
            _currentIndex = (_currentIndex + 1) % _files.Count;
            DisplayCurrentPhoto();
        }

        private void PrevPhoto()
        {
            if (_files.Count == 0) return;
            _currentIndex = (_currentIndex - 1 + _files.Count) % _files.Count;
            DisplayCurrentPhoto();
        }

        private void TogglePlay()
        {
            _isPlaying = !_isPlaying;
            if (_isPlaying)
            {
                PathPlay.Data = (Geometry)FindResource("IconPause");
                _slideTimer.Start();
            }
            else
            {
                PathPlay.Data = (Geometry)FindResource("IconPlay");
                _slideTimer.Stop();
            }
        }

        private void FadeControls(bool show)
        {
            var anim = new DoubleAnimation
            {
                To = show ? 1.0 : 0.0,
                Duration = TimeSpan.FromMilliseconds(250)
            };
            ControlPill.BeginAnimation(OpacityProperty, anim);
        }

        private void Window_MouseMove(object sender, MouseEventArgs e)
        {
            FadeControls(true);
            _hideControlsTimer.Stop();
            _hideControlsTimer.Start();
        }

        protected override void OnKeyDown(KeyEventArgs e)
        {
            base.OnKeyDown(e);
            switch (e.Key)
            {
                case Key.Escape:
                case Key.F11:
                    Close();
                    break;
                case Key.Right:
                case Key.Down:
                case Key.PageDown:
                    NextPhoto();
                    break;
                case Key.Left:
                case Key.Up:
                case Key.PageUp:
                    PrevPhoto();
                    break;
                case Key.Space:
                    TogglePlay();
                    break;
            }
        }

        private void BtnPrev_Click(object sender, RoutedEventArgs e) => PrevPhoto();
        private void BtnNext_Click(object sender, RoutedEventArgs e) => NextPhoto();
        private void BtnPlay_Click(object sender, RoutedEventArgs e) => TogglePlay();
        private void BtnExit_Click(object sender, RoutedEventArgs e) => Close();

        private void ComboSpeed_SelectionChanged(object sender, SelectionChangedEventArgs e)
        {
            int[] speeds = { 2000, 4000, 6000, 10000 };
            int idx = ComboSpeed?.SelectedIndex ?? 1;
            if (idx >= 0 && idx < speeds.Length)
            {
                _intervalMs = speeds[idx];
                if (_slideTimer != null)
                {
                    _slideTimer.Interval = TimeSpan.FromMilliseconds(_intervalMs);
                }
            }
        }
    }
}
