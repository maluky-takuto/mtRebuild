import subprocess
import sys
import tempfile
from pathlib import Path
from PIL import Image
from utils import file_utils as fu


VTRACER_BIN = str(Path(__file__).resolve().parent.parent / "tools" / "vtracer.exe")
MAX_PX = 1200  # vtracer color accuracy degrades above ~1500px


def vectorize_images(input_dir, output_dir, preset=None, colormode="color"):
    """Convert all PNGs in input_dir to SVG using vtracer. Returns list of SVG paths."""
    fu.ensure_dir(output_dir)
    image_paths = fu.find_files(input_dir, {".png", ".jpg", ".jpeg"})
    svg_paths = []

    for img_path in image_paths:
        stem = Path(img_path).stem
        svg_path = str(Path(output_dir) / f"{stem}.svg")

        # vtracer color mode has a quantization bug on images > ~1500px.
        # bw mode works fine at any resolution.
        img = Image.open(img_path)
        w, h = img.size
        tmp_path = None
        need_resize = (colormode == "color" and max(w, h) > MAX_PX)
        if need_resize:
            ratio = MAX_PX / max(w, h)
            img = img.resize((int(w * ratio), int(h * ratio)), Image.LANCZOS)
            tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
            tmp_path = tmp.name
            img.save(tmp_path, "PNG")
            img.close()
            tmp.close()
            input_for_vtracer = tmp_path
        else:
            img.close()
            input_for_vtracer = img_path

        cmd = [
            VTRACER_BIN,
            "--input", input_for_vtracer,
            "--output", svg_path,
            "--colormode", colormode,
        ]
        if preset:
            cmd += ["--preset", preset]

        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            print(f"vtracer error on {img_path}: {result.stderr}", file=sys.stderr)
            raise RuntimeError(f"vtracer failed with code {result.returncode}")

        if tmp_path:
            try:
                Path(tmp_path).unlink()
            except OSError:
                pass

        svg_paths.append(svg_path)

    return svg_paths
