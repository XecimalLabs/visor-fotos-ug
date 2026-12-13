using System;
using System.IO;
using System.Windows;
using System.Windows.Threading;

namespace FotosApp
{
    public partial class App : Application
    {
        public static string? InitialPath { get; private set; }
        public static bool IsDarkTheme { get; private set; } = true;

        public static event EventHandler<bool>? ThemeChanged;

        public App()
        {
            AppDomain.CurrentDomain.UnhandledException += CurrentDomain_UnhandledException;
            DispatcherUnhandledException += App_DispatcherUnhandledException;
        }

        private void App_DispatcherUnhandledException(object sender, DispatcherUnhandledExceptionEventArgs e)
        {
            LogCrash("DispatcherUnhandledException", e.Exception);
            MessageBox.Show($"Error al iniciar Fotos:\n\n{e.Exception.Message}\n\nDetalles:\n{e.Exception}", "Fotos - Error", MessageBoxButton.OK, MessageBoxImage.Error);
        }

        private void CurrentDomain_UnhandledException(object sender, UnhandledExceptionEventArgs e)
        {
            if (e.ExceptionObject is Exception ex)
            {
                LogCrash("AppDomain.UnhandledException", ex);
                MessageBox.Show($"Error crítico:\n\n{ex.Message}\n\nDetalles:\n{ex}", "Fotos - Error Crítico", MessageBoxButton.OK, MessageBoxImage.Error);
            }
        }

        private static void LogCrash(string source, Exception ex)
        {
            try
            {
                string log = $"[{DateTime.Now:yyyy-MM-dd HH:mm:ss}] [{source}]\n{ex}\n\n";
                File.AppendAllText("crash_error.txt", log);
                string baseDir = AppDomain.CurrentDomain.BaseDirectory;
                File.AppendAllText(Path.Combine(baseDir, "crash_error.txt"), log);
            }
            catch { }
        }

        protected override void OnStartup(StartupEventArgs e)
        {
            try
            {
                base.OnStartup(e);

                if (e.Args.Length > 0)
                {
                    string arg = e.Args[0];
                    if (File.Exists(arg) || Directory.Exists(arg))
                    {
                        InitialPath = arg;
                    }
                }
            }
            catch (Exception ex)
            {
                LogCrash("OnStartup", ex);
                throw;
            }
        }

        public static void SetTheme(bool dark)
        {
            IsDarkTheme = dark;
            var themeUri = new Uri(dark ? "Themes/DarkTheme.xaml" : "Themes/LightTheme.xaml", UriKind.Relative);
            var dict = new ResourceDictionary { Source = themeUri };

            var merged = Current.Resources.MergedDictionaries;
            if (merged.Count > 0)
            {
                merged[0] = dict;
            }
            else
            {
                merged.Add(dict);
            }

            ThemeChanged?.Invoke(null, dark);
        }
    }
}
