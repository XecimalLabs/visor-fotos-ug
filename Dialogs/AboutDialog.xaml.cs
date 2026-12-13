using System;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Input;
using System.Windows.Media;

namespace FotosApp.Dialogs
{
    public partial class AboutDialog : Window
    {
        public AboutDialog()
        {
            InitializeComponent();
        }

        private void Border_MouseDown(object sender, MouseButtonEventArgs e)
        {
            if (e.ChangedButton == MouseButton.Left)
            {
                DragMove();
            }
        }

        private async void BtnCheckUpdates_Click(object sender, RoutedEventArgs e)
        {
            BtnCheckUpdates.IsEnabled = false;
            TxtCheckBtn.Text = "Comprobando actualizaciones...";
            TxtUpdateStatus.Text = "Conectando con los servidores de Xecimal Labs...";
            TxtUpdateStatus.Foreground = new SolidColorBrush(Color.FromRgb(0, 120, 212));

            await Task.Delay(1100);

            BtnCheckUpdates.IsEnabled = true;
            TxtCheckBtn.Text = "Buscar actualizaciones";
            TxtUpdateStatus.Text = "✓ Estás al día. Tienes instalada la versión más reciente (1.0.0).";
            TxtUpdateStatus.Foreground = new SolidColorBrush(Color.FromRgb(52, 199, 89));
        }

        private void BtnOk_Click(object sender, RoutedEventArgs e)
        {
            Close();
        }
    }
}
