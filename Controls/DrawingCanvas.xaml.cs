using System;
using System.Collections.Generic;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Ink;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace FotosApp.Controls
{
    public partial class DrawingCanvas : UserControl
    {
        private Color _currentColor = Colors.Crimson;
        private double _brushSize = 6;
        private string _currentTool = "pen";

        private readonly Stack<Stroke> _undoStack = new();
        private readonly Stack<Stroke> _redoStack = new();

        public event EventHandler? CanvasChanged;

        public DrawingCanvas()
        {
            InitializeComponent();

            InkCanvasCtrl.StrokeCollected += OnStrokeCollected;
            InkCanvasCtrl.StrokeErasing += OnStrokeErasing;
            InkCanvasCtrl.StrokeErased += OnStrokeErased;

            UpdateDrawingAttributes();
        }

        private void OnStrokeCollected(object sender, InkCanvasStrokeCollectedEventArgs e)
        {
            _undoStack.Push(e.Stroke);
            _redoStack.Clear();
            CanvasChanged?.Invoke(this, EventArgs.Empty);
        }

        private void OnStrokeErasing(object sender, InkCanvasStrokeErasingEventArgs e)
        {
            _redoStack.Clear();
        }

        private void OnStrokeErased(object sender, RoutedEventArgs e)
        {
            CanvasChanged?.Invoke(this, EventArgs.Empty);
        }

        public void SetTool(string tool)
        {
            _currentTool = tool.ToLowerInvariant();
            switch (_currentTool)
            {
                case "eraser":
                    InkCanvasCtrl.EditingMode = InkCanvasEditingMode.EraseByPoint;
                    InkCanvasCtrl.EraserShape = new EllipseStylusShape(_brushSize * 2, _brushSize * 2);
                    break;
                case "highlighter":
                    InkCanvasCtrl.EditingMode = InkCanvasEditingMode.Ink;
                    UpdateDrawingAttributes();
                    break;
                default: // pen
                    InkCanvasCtrl.EditingMode = InkCanvasEditingMode.Ink;
                    UpdateDrawingAttributes();
                    break;
            }
        }

        public void SetColor(Color color)
        {
            _currentColor = color;
            UpdateDrawingAttributes();
        }

        public void SetBrushSize(double size)
        {
            _brushSize = Math.Max(1, size);
            if (_currentTool == "eraser")
            {
                InkCanvasCtrl.EraserShape = new EllipseStylusShape(_brushSize * 2, _brushSize * 2);
            }
            else
            {
                UpdateDrawingAttributes();
            }
        }

        private void UpdateDrawingAttributes()
        {
            var da = new DrawingAttributes
            {
                Color = _currentColor,
                Width = _currentTool == "highlighter" ? _brushSize * 2.5 : _brushSize,
                Height = _currentTool == "highlighter" ? _brushSize * 2.5 : _brushSize,
                IsHighlighter = _currentTool == "highlighter",
                FitToCurve = true,
                StylusTip = StylusTip.Ellipse
            };

            InkCanvasCtrl.DefaultDrawingAttributes = da;
        }

        public void Undo()
        {
            if (InkCanvasCtrl.Strokes.Count > 0)
            {
                var last = InkCanvasCtrl.Strokes[^1];
                InkCanvasCtrl.Strokes.Remove(last);
                _redoStack.Push(last);
                CanvasChanged?.Invoke(this, EventArgs.Empty);
            }
        }

        public void Redo()
        {
            if (_redoStack.Count > 0)
            {
                var stroke = _redoStack.Pop();
                InkCanvasCtrl.Strokes.Add(stroke);
                CanvasChanged?.Invoke(this, EventArgs.Empty);
            }
        }

        public void Clear()
        {
            if (InkCanvasCtrl.Strokes.Count > 0)
            {
                InkCanvasCtrl.Strokes.Clear();
                _undoStack.Clear();
                _redoStack.Clear();
                CanvasChanged?.Invoke(this, EventArgs.Empty);
            }
        }

        public bool HasDrawings => InkCanvasCtrl.Strokes.Count > 0;

        public RenderTargetBitmap? RenderToBitmap(int width, int height)
        {
            if (width <= 0 || height <= 0 || !HasDrawings) return null;

            var rtb = new RenderTargetBitmap(width, height, 96, 96, PixelFormats.Pbgra32);
            var dv = new DrawingVisual();
            using (var dc = dv.RenderOpen())
            {
                var vb = new VisualBrush(InkCanvasCtrl);
                dc.DrawRectangle(vb, null, new Rect(0, 0, width, height));
            }
            rtb.Render(dv);
            rtb.Freeze();
            return rtb;
        }
    }
}
