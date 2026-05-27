from reportlab.graphics import renderPDF
from reportlab.graphics.shapes import Group, scale
from reportlab.pdfgen import canvas
from svglib.svglib import svg2rlg
from pathlib import Path

PAGE_W, PAGE_H = 595, 842  # A4 in points


def merge_svgs_to_pdf(svg_paths, output_pdf):
    """Merge multiple SVGs into a single multi-page PDF, scaled to fit A4."""
    c = canvas.Canvas(output_pdf, pagesize=(PAGE_W, PAGE_H))
    for svg_path in svg_paths:
        drawing = svg2rlg(svg_path)
        if drawing is None:
            print(f"Warning: could not parse {svg_path}, skipping")
            continue

        dw = drawing.width or PAGE_W
        dh = drawing.height or PAGE_H

        # Scale to fit within A4, maintaining aspect ratio
        sx = PAGE_W / dw
        sy = PAGE_H / dh
        s = min(sx, sy)
        new_w = dw * s
        new_h = dh * s

        # Center on page
        x = (PAGE_W - new_w) / 2
        y = (PAGE_H - new_h) / 2

        # Wrap in a group with scaling and translation
        g = Group(drawing)
        g.scale(s, s)
        g.translate(x / s, y / s)  # translate before scale to keep coordinates right

        c.saveState()
        c.translate(x, y)
        c.scale(s, s)
        renderPDF.draw(drawing, c, 0, 0)
        c.restoreState()

        c.showPage()
    c.save()
    return output_pdf
