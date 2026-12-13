using System;
using System.Collections.Generic;
using System.IO;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using FotosApp.Services;

namespace FotosApp.Controls
{
    public partial class Filmstrip : UserControl
    {
        private readonly Dictionary<string, Border> _itemMap = new();
        private readonly Dictionary<string, BitmapSource> _thumbCache = new();
        private string? _currentPath;

        public event EventHandler<string>? PhotoSelected;

        public Filmstrip()
        {
            InitializeComponent();
        }

        public void SetFileList(IReadOnlyList<string> files, string currentFile)
        {
            ItemsPanel.Children.Clear();
            _itemMap.Clear();
            _currentPath = currentFile;

            foreach (var file in files)
            {
                var border = CreateThumbnailItem(file, file == currentFile);
                ItemsPanel.Children.Add(border);
                _itemMap[file] = border;

                // Cargar miniatura
                if (_thumbCache.TryGetValue(file, out var cached))
                {
                    SetItemThumbnail(border, cached);
                }
                else
                {
                    Task.Run(() =>
                    {
                        var thumb = ImageProcessingService.LoadThumbnail(file, 160);
                        if (thumb != null)
                        {
                            Dispatcher.Invoke(() =>
                            {
                                _thumbCache[file] = thumb;
                                if (_itemMap.TryGetValue(file, out var b))
                                {
                                    SetItemThumbnail(b, thumb);
                                }
                            });
                        }
                    });
                }
            }

            ScrollToCurrent();
        }

        public void SetCurrentFile(string filePath)
        {
            if (_currentPath == filePath) return;

            if (_currentPath != null && _itemMap.TryGetValue(_currentPath, out var oldBorder))
            {
                SetBorderActive(oldBorder, false);
            }

            _currentPath = filePath;

            if (filePath != null && _itemMap.TryGetValue(filePath, out var newBorder))
            {
                SetBorderActive(newBorder, true);
                ScrollToCurrent();
            }
        }

        private Border CreateThumbnailItem(string filePath, bool isActive)
        {
            var img = new Image
            {
                Stretch = Stretch.UniformToFill
            };
            RenderOptions.SetBitmapScalingMode(img, BitmapScalingMode.LowQuality);

            var border = new Border
            {
                Width = 72,
                Height = 52,
                Margin = new Thickness(4, 0, 4, 0),
                CornerRadius = new CornerRadius(5),
                ClipToBounds = true,
                Cursor = Cursors.Hand,
                Tag = filePath,
                Child = img
            };

            SetBorderActive(border, isActive);

            border.MouseEnter += (s, e) =>
            {
                if ((string)border.Tag != _currentPath)
                {
                    border.BorderBrush = new SolidColorBrush(Color.FromArgb(120, 255, 255, 255));
                }
            };
            border.MouseLeave += (s, e) =>
            {
                if ((string)border.Tag != _currentPath)
                {
                    border.BorderBrush = new SolidColorBrush(Color.FromArgb(30, 255, 255, 255));
                }
            };

            border.MouseDown += (s, e) =>
            {
                if (e.ChangedButton == MouseButton.Left)
                {
                    PhotoSelected?.Invoke(this, filePath);
                }
            };

            return border;
        }

        private void SetBorderActive(Border border, bool active)
        {
            if (active)
            {
                border.BorderBrush = new SolidColorBrush(Color.FromRgb(96, 205, 255));
                border.BorderThickness = new Thickness(2);
                border.Background = new SolidColorBrush(Color.FromArgb(60, 96, 205, 255));
            }
            else
            {
                border.BorderBrush = new SolidColorBrush(Color.FromArgb(30, 255, 255, 255));
                border.BorderThickness = new Thickness(1);
                border.Background = new SolidColorBrush(Color.FromRgb(40, 40, 40));
            }
        }

        private void SetItemThumbnail(Border border, BitmapSource thumb)
        {
            if (border.Child is Image img)
            {
                img.Source = thumb;
            }
        }

        public void ScrollToCurrent()
        {
            if (_currentPath != null && _itemMap.TryGetValue(_currentPath, out var border))
            {
                border.BringIntoView();
            }
        }
    }
}
