using System;
using System.Windows;
using System.Windows.Controls;
using FotosApp.Services;

namespace FotosApp.Controls
{
    public partial class InfoPanel : UserControl
    {
        private string? _currentFilePath;

        public event EventHandler? Closed;

        public InfoPanel()
        {
            InitializeComponent();
        }

        public void LoadFile(string filePath)
        {
            _currentFilePath = filePath;
            var meta = ExifService.GetMetadata(filePath);

            TxtFileName.Text = meta.FileName;
            TxtDimensions.Text = string.IsNullOrEmpty(meta.Megapixels) ? meta.Dimensions : $"{meta.Dimensions} ({meta.Megapixels})";
            TxtFileSize.Text = meta.FormattedSize;
            TxtFileType.Text = meta.FileType;
            TxtDateTaken.Text = meta.DateTaken;
            TxtDateModified.Text = meta.DateModified;

            // Dispositivo
            if (meta.HasCameraInfo)
            {
                SectionCamera.Visibility = Visibility.Visible;
                TxtMake.Text = meta.CameraMake;
                TxtModel.Text = meta.CameraModel;
                TxtLens.Text = meta.Lens;
            }
            else
            {
                SectionCamera.Visibility = Visibility.Collapsed;
            }

            // Exposición
            if (meta.HasExposureInfo)
            {
                SectionExposure.Visibility = Visibility.Visible;
                TxtExpTime.Text = meta.ExposureTime;
                TxtFNumber.Text = meta.FNumber;
                TxtIso.Text = meta.Iso;
                TxtFocal.Text = meta.FocalLength;
            }
            else
            {
                SectionExposure.Visibility = Visibility.Collapsed;
            }

            TxtFilePath.Text = meta.FilePath;
        }

        private void BtnClose_Click(object sender, RoutedEventArgs e)
        {
            Closed?.Invoke(this, EventArgs.Empty);
        }

        private void BtnOpenExplorer_Click(object sender, RoutedEventArgs e)
        {
            if (!string.IsNullOrEmpty(_currentFilePath))
            {
                NativeMethods.OpenInExplorer(_currentFilePath);
            }
        }

        private void BtnCopyPath_Click(object sender, RoutedEventArgs e)
        {
            if (!string.IsNullOrEmpty(_currentFilePath))
            {
                Clipboard.SetText(_currentFilePath);
            }
        }
    }
}
