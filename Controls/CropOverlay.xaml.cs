using System;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;

namespace FotosApp.Controls
{
    public partial class CropOverlay : UserControl
    {
        private Rect _normalizedCrop = new Rect(0.05, 0.05, 0.9, 0.9);
        private double? _aspectRatio = null; // null = libre

        private enum DragMode { None, Move, TopLeft, TopRight, BottomLeft, BottomRight, Top, Bottom, Left, Right }
        private DragMode _activeDrag = DragMode.None;
        private Point _dragStartPoint;
        private Rect _initialCrop;

        private const double HandleSize = 16.0;

        public event EventHandler<Rect>? CropChanged;

        public CropOverlay()
        {
            InitializeComponent();
        }

        public Rect NormalizedCrop => _normalizedCrop;

        public void SetAspectRatio(double? ratio)
        {
            _aspectRatio = ratio;
            if (ratio.HasValue && ratio.Value > 0)
            {
                // Ajustar al ratio especificado
                double w = _normalizedCrop.Width;
                double h = w / ratio.Value;
                if (h > 0.95)
                {
                    h = 0.95;
                    w = h * ratio.Value;
                }
                _normalizedCrop.Width = Math.Clamp(w, 0.1, 0.95);
                _normalizedCrop.Height = Math.Clamp(h, 0.1, 0.95);
            }
            InvalidateVisual();
            CropChanged?.Invoke(this, _normalizedCrop);
        }

        public void ResetCrop()
        {
            _normalizedCrop = new Rect(0.02, 0.02, 0.96, 0.96);
            _aspectRatio = null;
            InvalidateVisual();
            CropChanged?.Invoke(this, _normalizedCrop);
        }

        private Rect GetPixelRect()
        {
            double w = ActualWidth;
            double h = ActualHeight;
            if (w <= 0 || h <= 0) return new Rect(0, 0, 100, 100);

            return new Rect(
                _normalizedCrop.X * w,
                _normalizedCrop.Y * h,
                _normalizedCrop.Width * w,
                _normalizedCrop.Height * h
            );
        }

        protected override void OnRender(DrawingContext dc)
        {
            base.OnRender(dc);

            double w = ActualWidth;
            double h = ActualHeight;
            if (w <= 0 || h <= 0) return;

            Rect cropRect = GetPixelRect();

            // 1. Área atenuada exterior
            var fullGeom = new RectangleGeometry(new Rect(0, 0, w, h));
            var cropGeom = new RectangleGeometry(cropRect);
            var dimGeom = new CombinedGeometry(GeometryCombineMode.Exclude, fullGeom, cropGeom);

            var dimBrush = new SolidColorBrush(Color.FromArgb(160, 0, 0, 0));
            dc.DrawGeometry(dimBrush, null, dimGeom);

            // 2. Borde del recorte
            var borderPen = new Pen(new SolidColorBrush(Color.FromRgb(96, 205, 255)), 1.5);
            dc.DrawRectangle(null, borderPen, cropRect);

            // 3. Cuadrícula de tercios
            var gridPen = new Pen(new SolidColorBrush(Color.FromArgb(90, 255, 255, 255)), 1.0)
            {
                DashStyle = DashStyles.Dash
            };

            double stepX = cropRect.Width / 3.0;
            double stepY = cropRect.Height / 3.0;

            dc.DrawLine(gridPen, new Point(cropRect.Left + stepX, cropRect.Top), new Point(cropRect.Left + stepX, cropRect.Bottom));
            dc.DrawLine(gridPen, new Point(cropRect.Left + stepX * 2, cropRect.Top), new Point(cropRect.Left + stepX * 2, cropRect.Bottom));
            dc.DrawLine(gridPen, new Point(cropRect.Left, cropRect.Top + stepY), new Point(cropRect.Right, cropRect.Top + stepY));
            dc.DrawLine(gridPen, new Point(cropRect.Left, cropRect.Top + stepY * 2), new Point(cropRect.Right, cropRect.Top + stepY * 2));

            // 4. Esquinas resaltadas estilo Windows 11
            var cornerPen = new Pen(Brushes.White, 3.0);
            double cornerLen = 18.0;

            // TopLeft
            dc.DrawLine(cornerPen, new Point(cropRect.Left, cropRect.Top), new Point(cropRect.Left + cornerLen, cropRect.Top));
            dc.DrawLine(cornerPen, new Point(cropRect.Left, cropRect.Top), new Point(cropRect.Left, cropRect.Top + cornerLen));
            // TopRight
            dc.DrawLine(cornerPen, new Point(cropRect.Right, cropRect.Top), new Point(cropRect.Right - cornerLen, cropRect.Top));
            dc.DrawLine(cornerPen, new Point(cropRect.Right, cropRect.Top), new Point(cropRect.Right, cropRect.Top + cornerLen));
            // BottomLeft
            dc.DrawLine(cornerPen, new Point(cropRect.Left, cropRect.Bottom), new Point(cropRect.Left + cornerLen, cropRect.Bottom));
            dc.DrawLine(cornerPen, new Point(cropRect.Left, cropRect.Bottom), new Point(cropRect.Left, cropRect.Bottom - cornerLen));
            // BottomRight
            dc.DrawLine(cornerPen, new Point(cropRect.Right, cropRect.Bottom), new Point(cropRect.Right - cornerLen, cropRect.Bottom));
            dc.DrawLine(cornerPen, new Point(cropRect.Right, cropRect.Bottom), new Point(cropRect.Right, cropRect.Bottom - cornerLen));
        }

        protected override void OnMouseDown(MouseButtonEventArgs e)
        {
            base.OnMouseDown(e);
            if (e.LeftButton == MouseButtonState.Pressed)
            {
                Point pos = e.GetPosition(this);
                _dragStartPoint = pos;
                _initialCrop = GetPixelRect();

                _activeDrag = HitTest(pos, _initialCrop);
                if (_activeDrag != DragMode.None)
                {
                    CaptureMouse();
                    e.Handled = true;
                }
            }
        }

        protected override void OnMouseMove(MouseEventArgs e)
        {
            base.OnMouseMove(e);
            Point pos = e.GetPosition(this);

            if (_activeDrag != DragMode.None && IsMouseCaptured)
            {
                double dx = pos.X - _dragStartPoint.X;
                double dy = pos.Y - _dragStartPoint.Y;

                Rect newRect = _initialCrop;

                switch (_activeDrag)
                {
                    case DragMode.Move:
                        newRect.X = Math.Clamp(_initialCrop.X + dx, 0, ActualWidth - newRect.Width);
                        newRect.Y = Math.Clamp(_initialCrop.Y + dy, 0, ActualHeight - newRect.Height);
                        break;
                    case DragMode.TopLeft:
                        newRect.X = Math.Min(_initialCrop.X + dx, _initialCrop.Right - 40);
                        newRect.Y = Math.Min(_initialCrop.Y + dy, _initialCrop.Bottom - 40);
                        newRect.Width = _initialCrop.Right - newRect.X;
                        newRect.Height = _initialCrop.Bottom - newRect.Y;
                        break;
                    case DragMode.BottomRight:
                        newRect.Width = Math.Max(40, _initialCrop.Width + dx);
                        newRect.Height = Math.Max(40, _initialCrop.Height + dy);
                        break;
                    case DragMode.TopRight:
                        newRect.Y = Math.Min(_initialCrop.Y + dy, _initialCrop.Bottom - 40);
                        newRect.Width = Math.Max(40, _initialCrop.Width + dx);
                        newRect.Height = _initialCrop.Bottom - newRect.Y;
                        break;
                    case DragMode.BottomLeft:
                        newRect.X = Math.Min(_initialCrop.X + dx, _initialCrop.Right - 40);
                        newRect.Width = _initialCrop.Right - newRect.X;
                        newRect.Height = Math.Max(40, _initialCrop.Height + dy);
                        break;
                }

                if (_aspectRatio.HasValue && _aspectRatio.Value > 0 && _activeDrag != DragMode.Move)
                {
                    newRect.Height = newRect.Width / _aspectRatio.Value;
                }

                // Normalizar a 0..1
                _normalizedCrop = new Rect(
                    Math.Clamp(newRect.X / ActualWidth, 0.0, 0.95),
                    Math.Clamp(newRect.Y / ActualHeight, 0.0, 0.95),
                    Math.Clamp(newRect.Width / ActualWidth, 0.05, 1.0),
                    Math.Clamp(newRect.Height / ActualHeight, 0.05, 1.0)
                );

                InvalidateVisual();
                CropChanged?.Invoke(this, _normalizedCrop);
            }
            else
            {
                // Actualizar cursor según posición
                Rect current = GetPixelRect();
                DragMode hit = HitTest(pos, current);
                Cursor = hit switch
                {
                    DragMode.Move => Cursors.SizeAll,
                    DragMode.TopLeft or DragMode.BottomRight => Cursors.SizeNWSE,
                    DragMode.TopRight or DragMode.BottomLeft => Cursors.SizeNESW,
                    _ => Cursors.Arrow
                };
            }
        }

        protected override void OnMouseUp(MouseButtonEventArgs e)
        {
            base.OnMouseUp(e);
            if (IsMouseCaptured)
            {
                ReleaseMouseCapture();
                _activeDrag = DragMode.None;
            }
        }

        private DragMode HitTest(Point p, Rect r)
        {
            if (Math.Abs(p.X - r.Left) < HandleSize && Math.Abs(p.Y - r.Top) < HandleSize) return DragMode.TopLeft;
            if (Math.Abs(p.X - r.Right) < HandleSize && Math.Abs(p.Y - r.Top) < HandleSize) return DragMode.TopRight;
            if (Math.Abs(p.X - r.Left) < HandleSize && Math.Abs(p.Y - r.Bottom) < HandleSize) return DragMode.BottomLeft;
            if (Math.Abs(p.X - r.Right) < HandleSize && Math.Abs(p.Y - r.Bottom) < HandleSize) return DragMode.BottomRight;

            if (r.Contains(p)) return DragMode.Move;

            return DragMode.None;
        }
    }
}
