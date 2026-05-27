import subprocess
import sys
from pathlib import Path
from utils import file_utils as fu


_TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools" / "upscayl"
UPSCAYL_BIN = str(_TOOLS_DIR / "upscayl-bin.exe")
UPSCAYL_MODELS = str(_TOOLS_DIR / "models")


def upscale_images(input_dir, output_dir, model_name="upscayl-standard-4x", scale=4):
    """Upscale all images in a directory using upscayl-bin. Returns list of output paths."""
    fu.ensure_dir(output_dir)
    # Collect input files
    input_files = fu.find_files(input_dir, {".png", ".jpg", ".jpeg", ".webp"})
    if not input_files:
        return []

    # upscayl-bin supports directory input
    cmd = [
        UPSCAYL_BIN,
        "-i", input_dir,
        "-o", output_dir,
        "-m", UPSCAYL_MODELS,
        "-n", model_name,
        "-s", str(scale),
        "-f", "png",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"Upscayl error: {result.stderr}", file=sys.stderr)
        raise RuntimeError(f"Upscayl failed with code {result.returncode}")

    return fu.find_files(output_dir, {".png"})
