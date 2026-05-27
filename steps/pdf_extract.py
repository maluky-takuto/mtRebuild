import fitz
from pathlib import Path
from utils import file_utils as fu


def extract_pdf_to_images(pdf_path, output_dir, dpi=300):
    """Extract PDF pages as PNG images. Returns list of image paths."""
    fu.ensure_dir(output_dir)
    doc = fitz.open(pdf_path)
    image_paths = []
    for i, page in enumerate(doc):
        pix = page.get_pixmap(dpi=dpi)
        out_path = str(Path(output_dir) / f"page_{i + 1:04d}.png")
        pix.save(out_path)
        image_paths.append(out_path)
    doc.close()
    return image_paths
