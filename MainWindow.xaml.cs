using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using FotosApp.Dialogs;
using FotosApp.Services;
using Microsoft.Win32;

namespace FotosApp
{
    public partial class MainWindow : Window
    {
        private readonly List<string> _folderFiles = new();
        private int _currentIndex = -1;
        private string? _currentFile;
        private bool _isDarkTheme = true;
        private bool _isFullscreen = false;

        public MainWindow()
        {
            InitializeComponent();

            Loaded += OnWindowLoaded;

            // Enlazar eventos de controles hijos
            GalleryCtrl.PhotoOpened += (s, path) => OpenPhoto(path);
            GalleryCtrl.FolderChanged += (s, folder) => ScanFolder(folder);

            ViewerCtrl.NextRequested += (s, e) => NextPhoto();
            ViewerCtrl.PrevRequested += (s, e) => PrevPhoto();
            ViewerCtrl.FileDropped += (s, path) => OpenPath(path);
            ViewerCtrl.ZoomChanged += (s, factor) =>
            {
                TxtTopZoom.Text = $"{(int)Math.Round(factor * 100)}%";
            };

            InfoPanelCtrl.Closed += (s, e) => InfoPanelCtrl.Visibility = Visibility.Collapsed;

            EditorCtrl.Closed += (s, e) => ShowViewer();
            EditorCtrl.Saved += (s, savedPath) =>
            {
                ScanFolder(Path.GetDirectoryName(savedPath)!);
                OpenPhoto(savedPath);
            };
        }

        private void OnWindowLoaded(object sender, RoutedEventArgs e)
        {
            var hwnd = new WindowInteropHelper(this).Handle;
            NativeMethods.SetDarkTitleBar(hwnd, _isDarkTheme);

            string? initPath = App.InitialPath;
            if (!string.IsNullOrEmpty(initPath))
            {
                OpenPath(initPath);
            }
            else
            {
                string pics = Environment.GetFolderPath(Environment.SpecialFolder.MyPictures);
                GalleryCtrl.LoadFolder(pics);
                ShowGallery();
            }
        }

        public void OpenPath(string path)
        {
            if (File.Exists(path) && ImageProcessingService.IsImageFile(path))
            {
                string dir = Path.GetDirectoryName(path)!;
                ScanFolder(dir);
                OpenPhoto(path);
            }
            else if (Directory.Exists(path))
            {
                GalleryCtrl.LoadFolder(path);
                ShowGallery();
            }
        }

        private void ScanFolder(string folderPath)
        {
            _folderFiles.Clear();
            if (Directory.Exists(folderPath))
            {
                var files = Directory.GetFiles(folderPath)
                    .Where(ImageProcessingService.IsImageFile)
                    .OrderBy(f => f)
                    .ToList();
                _folderFiles.AddRange(files);
            }
        }

        public void OpenPhoto(string filePath)
        {
            if (!File.Exists(filePath)) return;

            _currentFile = filePath;
            _currentIndex = _folderFiles.IndexOf(filePath);

            Title = $"{Path.GetFileName(filePath)} - Fotos";

            ViewerCtrl.LoadImage(filePath);
            InfoPanelCtrl.LoadFile(filePath);

            UpdateFavoriteState();
            ShowViewer();
        }

        private void NextPhoto()
        {
            if (_folderFiles.Count == 0) return;
            _currentIndex = (_currentIndex + 1) % _folderFiles.Count;
            OpenPhoto(_folderFiles[_currentIndex]);
        }

        private void PrevPhoto()
        {
            if (_folderFiles.Count == 0) return;
            _currentIndex = (_currentIndex - 1 + _folderFiles.Count) % _folderFiles.Count;
            OpenPhoto(_folderFiles[_currentIndex]);
        }

        // --- Modos de Vista ---
        private void ShowGallery()
        {
            GalleryCtrl.Visibility = Visibility.Visible;
            ViewerContainer.Visibility = Visibility.Collapsed;
            EditorCtrl.Visibility = Visibility.Collapsed;

            ViewerCenterControls.Visibility = Visibility.Collapsed;
            BtnGalleryView.Visibility = Visibility.Collapsed;

            // En modo Galería ocultamos Información y Presentación
            BtnInfo.Visibility = Visibility.Collapsed;
            BtnSlideshow.Visibility = Visibility.Collapsed;
            InfoPanelCtrl.Visibility = Visibility.Collapsed;

            UpdateMenuOptionsState(false);
            ViewerCtrl.StopAnimation();
            Title = "Fotos";
        }

        private void ShowViewer()
        {
            GalleryCtrl.Visibility = Visibility.Collapsed;
            ViewerContainer.Visibility = Visibility.Visible;
            EditorCtrl.Visibility = Visibility.Collapsed;

            ViewerCenterControls.Visibility = Visibility.Visible;
            BtnGalleryView.Visibility = Visibility.Visible;

            // En modo Visor mostramos Información y Presentación
            BtnInfo.Visibility = Visibility.Visible;
            BtnSlideshow.Visibility = Visibility.Visible;

            UpdateMenuOptionsState(true);

            if (_currentFile != null)
            {
                Title = $"{Path.GetFileName(_currentFile)} - Fotos";
            }
        }

        private void ShowEditor()
        {
            if (string.IsNullOrEmpty(_currentFile)) return;

            GalleryCtrl.Visibility = Visibility.Collapsed;
            ViewerContainer.Visibility = Visibility.Collapsed;
            EditorCtrl.Visibility = Visibility.Visible;

            ViewerCenterControls.Visibility = Visibility.Collapsed;
            BtnGalleryView.Visibility = Visibility.Collapsed;

            BtnInfo.Visibility = Visibility.Collapsed;
            BtnSlideshow.Visibility = Visibility.Collapsed;

            UpdateMenuOptionsState(false);

            EditorCtrl.LoadPhoto(_currentFile);
            Title = $"Editando: {Path.GetFileName(_currentFile)} - Fotos";
        }

        private void UpdateMenuOptionsState(bool hasFile)
        {
            if (MenuSaveAs != null) MenuSaveAs.IsEnabled = hasFile;
            if (MenuResize != null) MenuResize.IsEnabled = hasFile;
            if (MenuPrint != null) MenuPrint.IsEnabled = hasFile;
            if (MenuCopy != null) MenuCopy.IsEnabled = hasFile;
            if (MenuCopyPath != null) MenuCopyPath.IsEnabled = hasFile;
            if (MenuWallpaper != null) MenuWallpaper.IsEnabled = hasFile;
            if (MenuExplorer != null) MenuExplorer.IsEnabled = hasFile;
        }

        // --- Top Bar Actions ---
        private void BtnGalleryView_Click(object sender, RoutedEventArgs e) => ShowGallery();

        private void BtnZoomOut_Click(object sender, RoutedEventArgs e) => ViewerCtrl.ZoomOut();
        private void BtnZoomIn_Click(object sender, RoutedEventArgs e) => ViewerCtrl.ZoomIn();
        private void BtnZoomFit_Click(object sender, RoutedEventArgs e) => ViewerCtrl.FitToWindow();
        private void BtnZoomActual_Click(object sender, RoutedEventArgs e) => ViewerCtrl.SetActualSize();

        private void BtnRotate_Click(object sender, RoutedEventArgs e)
        {
            if (ViewerCtrl.CurrentBitmap != null && !string.IsNullOrEmpty(_currentFile))
            {
                var rotated = ImageProcessingService.Rotate(ViewerCtrl.CurrentBitmap, 90);
                ViewerCtrl.SetBitmap(rotated);
            }
        }

        private void BtnDelete_Click(object sender, RoutedEventArgs e)
        {
            if (string.IsNullOrEmpty(_currentFile)) return;

            var res = MessageBox.Show($"¿Deseas enviar \"{Path.GetFileName(_currentFile)}\" a la papelera de reciclaje?",
                "Eliminar archivo", MessageBoxButton.YesNo, MessageBoxImage.Question);

            if (res == MessageBoxResult.Yes)
            {
                string fileToDelete = _currentFile;
                int deletedIdx = _currentIndex;

                if (NativeMethods.SendToRecycleBin(fileToDelete))
                {
                    _folderFiles.Remove(fileToDelete);
                    if (_folderFiles.Count > 0)
                    {
                        int nextIdx = Math.Min(deletedIdx, _folderFiles.Count - 1);
                        OpenPhoto(_folderFiles[nextIdx]);
                    }
                    else
                    {
                        ShowGallery();
                    }
                }
            }
        }

        private void BtnFavorite_Click(object sender, RoutedEventArgs e)
        {
            if (string.IsNullOrEmpty(_currentFile)) return;

            bool isFav = GalleryCtrl.FavoritePaths.Contains(_currentFile);
            GalleryCtrl.SetFavorite(_currentFile, !isFav);
            UpdateFavoriteState();
        }

        private void UpdateFavoriteState()
        {
            if (_currentFile != null && GalleryCtrl.FavoritePaths.Contains(_currentFile))
            {
                PathFav.Data = (Geometry)FindResource("IconHeartFilled");
                PathFav.Fill = Brushes.Crimson;
            }
            else
            {
                PathFav.Data = (Geometry)FindResource("IconHeartOutline");
                PathFav.SetResourceReference(System.Windows.Shapes.Path.FillProperty, "TextPrimaryBrush");
            }
        }

        private void BtnEdit_Click(object sender, RoutedEventArgs e) => ShowEditor();

        private void BtnSlideshow_Click(object sender, RoutedEventArgs e)
        {
            if (_folderFiles.Count == 0) return;

            var slide = new SlideshowWindow(_folderFiles, Math.Max(0, _currentIndex)) { Owner = this };
            EventHandler<int> onIndexChanged = (s, idx) =>
            {
                if (idx >= 0 && idx < _folderFiles.Count)
                {
                    OpenPhoto(_folderFiles[idx]);
                }
            };

            slide.IndexChanged += onIndexChanged;
            slide.ShowDialog();
            slide.IndexChanged -= onIndexChanged;

            if (slide.CurrentIndex >= 0 && slide.CurrentIndex < _folderFiles.Count)
            {
                OpenPhoto(_folderFiles[slide.CurrentIndex]);
            }
        }

        private void BtnInfo_Click(object sender, RoutedEventArgs e)
        {
            InfoPanelCtrl.Visibility = InfoPanelCtrl.Visibility == Visibility.Visible ? Visibility.Collapsed : Visibility.Visible;
        }

        private void BtnTheme_Click(object sender, RoutedEventArgs e)
        {
            _isDarkTheme = !_isDarkTheme;

            // Alternar tema global dinámicamente
            App.SetTheme(_isDarkTheme);

            var hwnd = new WindowInteropHelper(this).Handle;
            NativeMethods.SetDarkTitleBar(hwnd, _isDarkTheme);

            BtnTheme.ToolTip = _isDarkTheme ? "Cambiar a tema claro (Ctrl + T)" : "Cambiar a tema oscuro (Ctrl + T)";
        }

        private void BtnMore_Click(object sender, RoutedEventArgs e)
        {
            MoreContextMenu.PlacementTarget = BtnMore;
            MoreContextMenu.IsOpen = true;
        }

        // --- Context Menu Actions ---
        private void MenuOpenFile_Click(object sender, RoutedEventArgs e)
        {
            var dlg = new OpenFileDialog
            {
                Filter = "Archivos de imagen (*.jpg;*.jpeg;*.png;*.webp;*.gif;*.bmp)|*.jpg;*.jpeg;*.png;*.webp;*.gif;*.bmp|Todos los archivos (*.*)|*.*"
            };
            if (dlg.ShowDialog() == true)
            {
                OpenPath(dlg.FileName);
            }
        }

        private void MenuOpenFolder_Click(object sender, RoutedEventArgs e)
        {
            var dlg = new OpenFolderDialog();
            if (dlg.ShowDialog() == true)
            {
                GalleryCtrl.LoadFolder(dlg.FolderName);
                ShowGallery();
            }
        }

        private void MenuSaveAs_Click(object sender, RoutedEventArgs e)
        {
            if (string.IsNullOrEmpty(_currentFile) || ViewerCtrl.CurrentBitmap == null) return;

            string ext = Path.GetExtension(_currentFile);
            var dlg = new SaveFileDialog
            {
                FileName = $"{Path.GetFileNameWithoutExtension(_currentFile)}_copia{ext}",
                Filter = $"Formato actual (*{ext})|*{ext}|JPEG (*.jpg)|*.jpg|PNG (*.png)|*.png|Todos los archivos (*.*)|*.*"
            };
            if (dlg.ShowDialog() == true)
            {
                ImageProcessingService.SaveBitmap(ViewerCtrl.CurrentBitmap, dlg.FileName);
                ScanFolder(Path.GetDirectoryName(dlg.FileName)!);
            }
        }

        private void MenuResize_Click(object sender, RoutedEventArgs e)
        {
            if (string.IsNullOrEmpty(_currentFile)) return;

            var dlg = new ResizeDialog(_currentFile) { Owner = this };
            if (dlg.ShowDialog() == true && dlg.SavedPath != null)
            {
                ScanFolder(Path.GetDirectoryName(dlg.SavedPath)!);
                OpenPhoto(dlg.SavedPath);
            }
        }

        private void MenuPrint_Click(object sender, RoutedEventArgs e)
        {
            if (ViewerCtrl.CurrentBitmap == null) return;

            var printDlg = new PrintDialog();
            if (printDlg.ShowDialog() == true)
            {
                var bi = new Image { Source = ViewerCtrl.CurrentBitmap, Stretch = Stretch.Uniform };
                bi.Measure(new Size(printDlg.PrintableAreaWidth, printDlg.PrintableAreaHeight));
                bi.Arrange(new Rect(new Point(0, 0), bi.DesiredSize));
                printDlg.PrintVisual(bi, "Foto");
            }
        }

        private void MenuCopyImage_Click(object sender, RoutedEventArgs e)
        {
            if (ViewerCtrl.CurrentBitmap != null)
            {
                Clipboard.SetImage(ViewerCtrl.CurrentBitmap);
            }
        }

        private void MenuCopyPath_Click(object sender, RoutedEventArgs e)
        {
            if (!string.IsNullOrEmpty(_currentFile))
            {
                Clipboard.SetText(_currentFile);
            }
        }

        private void MenuWallpaper_Click(object sender, RoutedEventArgs e)
        {
            if (!string.IsNullOrEmpty(_currentFile))
            {
                if (NativeMethods.SetDesktopWallpaper(_currentFile))
                {
                    MessageBox.Show("Fondo de escritorio actualizado exitosamente.", "Fotos", MessageBoxButton.OK, MessageBoxImage.Information);
                }
            }
        }

        private void MenuExplorer_Click(object sender, RoutedEventArgs e)
        {
            if (!string.IsNullOrEmpty(_currentFile))
            {
                NativeMethods.OpenInExplorer(_currentFile);
            }
        }

        private void MenuFullscreen_Click(object sender, RoutedEventArgs e)
        {
            ToggleFullscreen();
        }

        private void MenuAbout_Click(object sender, RoutedEventArgs e)
        {
            var about = new AboutDialog { Owner = this };
            about.ShowDialog();
        }

        private void ToggleFullscreen()
        {
            _isFullscreen = !_isFullscreen;
            if (_isFullscreen)
            {
                WindowStyle = WindowStyle.None;
                WindowState = WindowState.Maximized;
            }
            else
            {
                WindowStyle = WindowStyle.SingleBorderWindow;
                WindowState = WindowState.Normal;
            }
        }

        // --- Global Keyboard Shortcuts ---
        protected override void OnKeyDown(KeyEventArgs e)
        {
            base.OnKeyDown(e);

            bool ctrl = (Keyboard.Modifiers & ModifierKeys.Control) == ModifierKeys.Control;

            if (e.Key == Key.Escape)
            {
                if (_isFullscreen)
                {
                    ToggleFullscreen();
                }
                else if (EditorCtrl.Visibility == Visibility.Visible)
                {
                    ShowViewer();
                }
                else if (ViewerContainer.Visibility == Visibility.Visible)
                {
                    ShowGallery();
                }
            }
            else if (e.Key == Key.F11)
            {
                ToggleFullscreen();
            }
            else if (e.Key == Key.F5 && ViewerContainer.Visibility == Visibility.Visible)
            {
                BtnSlideshow_Click(this, new RoutedEventArgs());
            }
            else if (e.Key == Key.Right && ViewerContainer.Visibility == Visibility.Visible)
            {
                NextPhoto();
            }
            else if (e.Key == Key.Left && ViewerContainer.Visibility == Visibility.Visible)
            {
                PrevPhoto();
            }
            else if (e.Key == Key.Delete && ViewerContainer.Visibility == Visibility.Visible)
            {
                BtnDelete_Click(this, new RoutedEventArgs());
            }
            else if (e.Key == Key.L && ViewerContainer.Visibility == Visibility.Visible)
            {
                BtnFavorite_Click(this, new RoutedEventArgs());
            }
            else if (e.Key == Key.I && ViewerContainer.Visibility == Visibility.Visible)
            {
                BtnInfo_Click(this, new RoutedEventArgs());
            }
            else if (ctrl && e.Key == Key.E && ViewerContainer.Visibility == Visibility.Visible)
            {
                ShowEditor();
            }
            else if (ctrl && e.Key == Key.R && ViewerContainer.Visibility == Visibility.Visible)
            {
                BtnRotate_Click(this, new RoutedEventArgs());
            }
            else if (ctrl && e.Key == Key.T)
            {
                BtnTheme_Click(this, new RoutedEventArgs());
            }
            else if (ctrl && e.Key == Key.O)
            {
                MenuOpenFile_Click(this, new RoutedEventArgs());
            }
            else if (ctrl && e.Key == Key.S && ViewerContainer.Visibility == Visibility.Visible)
            {
                MenuSaveAs_Click(this, new RoutedEventArgs());
            }
            else if (ctrl && e.Key == Key.C && ViewerContainer.Visibility == Visibility.Visible)
            {
                MenuCopyImage_Click(this, new RoutedEventArgs());
            }
            else if (ctrl && e.Key == Key.P && ViewerContainer.Visibility == Visibility.Visible)
            {
                MenuPrint_Click(this, new RoutedEventArgs());
            }
            else if (ctrl && (e.Key == Key.D0 || e.Key == Key.NumPad0) && ViewerContainer.Visibility == Visibility.Visible)
            {
                ViewerCtrl.FitToWindow();
            }
            else if (ctrl && (e.Key == Key.D1 || e.Key == Key.NumPad1) && ViewerContainer.Visibility == Visibility.Visible)
            {
                ViewerCtrl.SetActualSize();
            }
            else if (ctrl && (e.Key == Key.OemPlus || e.Key == Key.Add) && ViewerContainer.Visibility == Visibility.Visible)
            {
                ViewerCtrl.ZoomIn();
            }
            else if (ctrl && (e.Key == Key.OemMinus || e.Key == Key.Subtract) && ViewerContainer.Visibility == Visibility.Visible)
            {
                ViewerCtrl.ZoomOut();
            }
        }
    }
}
