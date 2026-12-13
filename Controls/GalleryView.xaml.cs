using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Shapes;
using FotosApp.Models;
using FotosApp.Services;
using Microsoft.Win32;

namespace FotosApp.Controls
{
    public partial class GalleryView : UserControl
    {
        private string _currentDirectory = string.Empty;
        private readonly List<ImageItem> _allImages = new();
        private readonly List<string> _subfolders = new();
        private readonly Dictionary<string, BitmapSource> _thumbCache = new();
        private readonly HashSet<string> _favoritePaths = new(StringComparer.OrdinalIgnoreCase);

        public event EventHandler<string>? PhotoOpened;
        public event EventHandler<string>? FolderChanged;

        public GalleryView()
        {
            InitializeComponent();

            App.ThemeChanged += (s, isDark) =>
            {
                Dispatcher.Invoke(RefreshDisplay);
            };
        }

        public string CurrentDirectory => _currentDirectory;
        public IReadOnlyList<ImageItem> AllImages => _allImages;
        public HashSet<string> FavoritePaths => _favoritePaths;

        public void LoadFolder(string folderPath)
        {
            if (string.IsNullOrEmpty(folderPath) || !Directory.Exists(folderPath))
            {
                folderPath = Environment.GetFolderPath(Environment.SpecialFolder.MyPictures);
            }

            _currentDirectory = folderPath;
            string folderName = System.IO.Path.GetFileName(folderPath);
            if (string.IsNullOrEmpty(folderName)) folderName = folderPath;
            TxtCurrentFolder.Text = folderName;
            TxtCurrentFolder.ToolTip = folderPath;

            _allImages.Clear();
            _subfolders.Clear();

            try
            {
                // Subcarpetas
                var dirs = Directory.GetDirectories(folderPath)
                    .Where(d => (File.GetAttributes(d) & (FileAttributes.Hidden | FileAttributes.System)) == 0);
                _subfolders.AddRange(dirs);

                // Archivos de imagen
                var files = Directory.GetFiles(folderPath)
                    .Where(ImageProcessingService.IsImageFile);

                foreach (var file in files)
                {
                    var fi = new FileInfo(file);
                    var item = new ImageItem
                    {
                        FilePath = file,
                        FileSize = fi.Length,
                        DateModified = fi.LastWriteTime,
                        IsFavorite = _favoritePaths.Contains(file)
                    };
                    _allImages.Add(item);
                }
            }
            catch { }

            BtnUpFolder.IsEnabled = Directory.GetParent(folderPath) != null;
            TxtCount.Text = $"{_allImages.Count} fotos";

            RefreshDisplay();
            FolderChanged?.Invoke(this, folderPath);
        }

        public void SetFavorite(string filePath, bool isFavorite)
        {
            if (isFavorite)
                _favoritePaths.Add(filePath);
            else
                _favoritePaths.Remove(filePath);

            var item = _allImages.FirstOrDefault(i => string.Equals(i.FilePath, filePath, StringComparison.OrdinalIgnoreCase));
            if (item != null) item.IsFavorite = isFavorite;
        }

        public void RefreshDisplay()
        {
            if (FoldersPanel == null || PhotosPanel == null || SearchBox == null)
                return;

            FoldersPanel.Children.Clear();
            PhotosPanel.Children.Clear();

            string query = SearchBox.Text?.Trim() ?? string.Empty;

            // 1. Mostrar Subcarpetas
            var filteredFolders = _subfolders
                .Where(f => string.IsNullOrEmpty(query) || System.IO.Path.GetFileName(f).Contains(query, StringComparison.OrdinalIgnoreCase))
                .ToList();

            if (filteredFolders.Count > 0)
            {
                HeaderFolders.Visibility = Visibility.Visible;
                FoldersPanel.Visibility = Visibility.Visible;

                foreach (var folder in filteredFolders)
                {
                    FoldersPanel.Children.Add(CreateFolderCard(folder));
                }
            }
            else
            {
                HeaderFolders.Visibility = Visibility.Collapsed;
                FoldersPanel.Visibility = Visibility.Collapsed;
            }

            // 2. Filtrar Fotos
            IEnumerable<ImageItem> queryItems = _allImages;
            if (!string.IsNullOrEmpty(query))
            {
                queryItems = queryItems.Where(i => i.FileName.Contains(query, StringComparison.OrdinalIgnoreCase));
            }

            // Ordenamiento (coincidente con opciones de Python)
            queryItems = SortCombo.SelectedIndex switch
            {
                1 => queryItems.OrderBy(i => i.DateModified),
                2 => queryItems.OrderBy(i => i.FileName, StringComparer.OrdinalIgnoreCase),
                3 => queryItems.OrderByDescending(i => i.FileName, StringComparer.OrdinalIgnoreCase),
                4 => queryItems.OrderByDescending(i => i.FileSize),
                _ => queryItems.OrderByDescending(i => i.DateModified) // 0: Más reciente
            };

            var finalPhotos = queryItems.ToList();
            TxtCount.Text = $"{finalPhotos.Count} fotos";

            if (finalPhotos.Count > 0)
            {
                HeaderPhotos.Visibility = Visibility.Visible;
                PhotosPanel.Visibility = Visibility.Visible;
                TxtEmptyState.Visibility = Visibility.Collapsed;

                foreach (var item in finalPhotos)
                {
                    PhotosPanel.Children.Add(CreatePhotoCard(item));
                }
            }
            else
            {
                HeaderPhotos.Visibility = Visibility.Collapsed;
                PhotosPanel.Visibility = Visibility.Collapsed;
                TxtEmptyState.Visibility = filteredFolders.Count == 0 ? Visibility.Visible : Visibility.Collapsed;
            }
        }

        private Border CreateFolderCard(string folderPath)
        {
            var card = new Border
            {
                Width = 210,
                Height = 60,
                Margin = new Thickness(0, 0, 12, 12),
                BorderThickness = new Thickness(1),
                CornerRadius = new CornerRadius(8),
                Cursor = Cursors.Hand,
                Padding = new Thickness(12, 8, 12, 8)
            };
            card.SetResourceReference(Border.BackgroundProperty, "CardBgBrush");
            card.SetResourceReference(Border.BorderBrushProperty, "CardBorderBrush");

            // Subcarpetas items count
            int itemCount = 0;
            try
            {
                itemCount = Directory.GetFileSystemEntries(folderPath).Length;
            }
            catch { }

            var stack = new StackPanel { Orientation = Orientation.Horizontal, VerticalAlignment = VerticalAlignment.Center };
            var pathIcon = new System.Windows.Shapes.Path
            {
                Data = (Geometry)FindResource("IconFolder"),
                Width = 24,
                Height = 24,
                Stretch = Stretch.Uniform,
                Margin = new Thickness(0, 0, 10, 0)
            };
            pathIcon.SetResourceReference(System.Windows.Shapes.Path.FillProperty, "AccentBrush");

            var textLayout = new StackPanel { VerticalAlignment = VerticalAlignment.Center };

            var txt = new TextBlock
            {
                Text = System.IO.Path.GetFileName(folderPath),
                FontSize = 13,
                FontWeight = FontWeights.SemiBold,
                TextTrimming = TextTrimming.CharacterEllipsis,
                MaxWidth = 145
            };
            txt.SetResourceReference(TextBlock.ForegroundProperty, "TextPrimaryBrush");

            var countLbl = new TextBlock
            {
                Text = $"{itemCount} elementos",
                FontSize = 11,
                Margin = new Thickness(0, 2, 0, 0)
            };
            countLbl.SetResourceReference(TextBlock.ForegroundProperty, "TextSecondaryBrush");

            textLayout.Children.Add(txt);
            textLayout.Children.Add(countLbl);

            stack.Children.Add(pathIcon);
            stack.Children.Add(textLayout);
            card.Child = stack;

            card.MouseEnter += (s, e) => card.SetResourceReference(Border.BackgroundProperty, "CardHoverBrush");
            card.MouseLeave += (s, e) => card.SetResourceReference(Border.BackgroundProperty, "CardBgBrush");

            card.MouseDown += (s, e) =>
            {
                if (e.ChangedButton == MouseButton.Left)
                {
                    LoadFolder(folderPath);
                }
            };

            return card;
        }

        private Border CreatePhotoCard(ImageItem item)
        {
            var card = new Border
            {
                Width = 160,
                Height = 175,
                Margin = new Thickness(0, 0, 14, 14),
                BorderThickness = new Thickness(1),
                CornerRadius = new CornerRadius(8),
                ClipToBounds = true,
                Cursor = Cursors.Hand
            };
            card.SetResourceReference(Border.BackgroundProperty, "CardBgBrush");
            card.SetResourceReference(Border.BorderBrushProperty, "CardBorderBrush");

            var grid = new Grid();
            grid.RowDefinitions.Add(new RowDefinition { Height = new GridLength(125) });
            grid.RowDefinitions.Add(new RowDefinition { Height = new GridLength(50) });

            // Contenedor de Imagen
            var imgContainer = new Grid();
            imgContainer.SetResourceReference(Grid.BackgroundProperty, "ControlBgBrush");

            var img = new Image
            {
                Stretch = Stretch.UniformToFill
            };
            RenderOptions.SetBitmapScalingMode(img, BitmapScalingMode.LowQuality);
            imgContainer.Children.Add(img);

            // Botón Favorito flotante en esquina superior derecha
            var favBtn = new Button
            {
                HorizontalAlignment = HorizontalAlignment.Right,
                VerticalAlignment = VerticalAlignment.Top,
                Margin = new Thickness(0, 6, 6, 0),
                Width = 28,
                Height = 28,
                Style = (Style)FindResource("FluentIconButton"),
                Background = new SolidColorBrush(Color.FromArgb(140, 0, 0, 0))
            };
            var favPath = new System.Windows.Shapes.Path
            {
                Data = (Geometry)FindResource(item.IsFavorite ? "IconHeartFilled" : "IconHeartOutline"),
                Fill = item.IsFavorite ? Brushes.Crimson : Brushes.White,
                Width = 14,
                Height = 14,
                Stretch = Stretch.Uniform
            };
            favBtn.Content = favPath;
            favBtn.Click += (s, e) =>
            {
                e.Handled = true;
                bool newFav = !item.IsFavorite;
                SetFavorite(item.FilePath, newFav);
                favPath.Data = (Geometry)FindResource(newFav ? "IconHeartFilled" : "IconHeartOutline");
                favPath.Fill = newFav ? Brushes.Crimson : Brushes.White;
            };
            imgContainer.Children.Add(favBtn);

            Grid.SetRow(imgContainer, 0);
            grid.Children.Add(imgContainer);

            // Textos abajo
            var infoStack = new StackPanel { Margin = new Thickness(8, 4, 8, 4), VerticalAlignment = VerticalAlignment.Center };
            var title = new TextBlock
            {
                Text = item.FileName,
                FontSize = 12,
                FontWeight = FontWeights.SemiBold,
                TextTrimming = TextTrimming.CharacterEllipsis
            };
            title.SetResourceReference(TextBlock.ForegroundProperty, "TextPrimaryBrush");

            var meta = new TextBlock
            {
                Text = item.FormattedSize,
                FontSize = 11,
                Margin = new Thickness(0, 2, 0, 0)
            };
            meta.SetResourceReference(TextBlock.ForegroundProperty, "TextSecondaryBrush");

            infoStack.Children.Add(title);
            infoStack.Children.Add(meta);

            Grid.SetRow(infoStack, 1);
            grid.Children.Add(infoStack);

            card.Child = grid;

            // Hover effects
            card.MouseEnter += (s, e) => card.SetResourceReference(Border.BorderBrushProperty, "AccentBrush");
            card.MouseLeave += (s, e) => card.SetResourceReference(Border.BorderBrushProperty, "CardBorderBrush");

            card.MouseDown += (s, e) =>
            {
                if (e.ChangedButton == MouseButton.Left)
                {
                    PhotoOpened?.Invoke(this, item.FilePath);
                }
            };

            // Cargar Thumbnail de caché o asíncronamente
            if (_thumbCache.TryGetValue(item.FilePath, out var cached))
            {
                img.Source = cached;
            }
            else
            {
                Task.Run(() =>
                {
                    var thumb = ImageProcessingService.LoadThumbnail(item.FilePath, 220);
                    if (thumb != null)
                    {
                        Dispatcher.Invoke(() =>
                        {
                            _thumbCache[item.FilePath] = thumb;
                            img.Source = thumb;
                        });
                    }
                });
            }

            return card;
        }

        private void BtnUpFolder_Click(object sender, RoutedEventArgs e)
        {
            var parent = Directory.GetParent(_currentDirectory);
            if (parent != null)
            {
                LoadFolder(parent.FullName);
            }
        }

        private void BtnBrowseFolder_Click(object sender, RoutedEventArgs e)
        {
            var dlg = new OpenFolderDialog();
            if (dlg.ShowDialog() == true)
            {
                LoadFolder(dlg.FolderName);
            }
        }

        private void SearchBox_TextChanged(object sender, TextChangedEventArgs e)
        {
            RefreshDisplay();
        }

        private void SortCombo_SelectionChanged(object sender, SelectionChangedEventArgs e)
        {
            if (IsLoaded) RefreshDisplay();
        }
    }
}
