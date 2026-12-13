namespace FotosApp.Models
{
    public class ExifMetadata
    {
        public string FileName { get; set; } = "Desconocido";
        public string FilePath { get; set; } = string.Empty;
        public long FileSize { get; set; }
        public string FormattedSize => ImageItem.FormatBytes(FileSize);
        public string FileType { get; set; } = "Imagen";
        public string Dimensions { get; set; } = "No disponible";
        public string Megapixels { get; set; } = string.Empty;
        public string DateTaken { get; set; } = "No disponible";
        public string DateModified { get; set; } = "No disponible";

        // Camera info
        public string CameraMake { get; set; } = "No disponible";
        public string CameraModel { get; set; } = "No disponible";
        public string Lens { get; set; } = "No disponible";

        // Exposure info
        public string ExposureTime { get; set; } = "No disponible";
        public string FNumber { get; set; } = "No disponible";
        public string Iso { get; set; } = "No disponible";
        public string FocalLength { get; set; } = "No disponible";

        public bool HasCameraInfo => CameraMake != "No disponible" || CameraModel != "No disponible" || Lens != "No disponible";
        public bool HasExposureInfo => ExposureTime != "No disponible" || FNumber != "No disponible" || Iso != "No disponible" || FocalLength != "No disponible";
    }
}
