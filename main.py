#!/usr/bin/env python3
"""mtRebuild - End-to-end image restoration: upscale → vectorize → PDF."""

import argparse
import sys
from pathlib import Path

from pipeline import run_pipeline


def main():
    parser = argparse.ArgumentParser(
        description="Restore scanned documents: upscale images, convert to SVG, merge to PDF."
    )
    parser.add_argument("input", help="Input PDF file, image file, or directory of images")
    parser.add_argument("-o", "--output", default=None,
                        help="Output PDF path (default: <input>_repair.pdf)")
    parser.add_argument("--model", default="digital-art-4x",
                        help="Upscayl model name (default: digital-art-4x)")
    parser.add_argument("--scale", type=int, default=2, choices=[2, 3, 4],
                        help="Upscale factor (default: 2)")
    parser.add_argument("--dpi", type=int, default=300,
                        help="DPI for PDF extraction (default: 300)")
    parser.add_argument("--preset", default=None, choices=["bw", "poster", "photo"],
                        help="vtracer preset (default: 无预设，使用vtracer默认参数)")
    parser.add_argument("--colormode", default="color", choices=["color", "bw"],
                        help="vtracer color mode: color=保留色彩, bw=黑白 (default: color)")
    parser.add_argument("--skip-upscale", action="store_true",
                        help="Skip the upscaling step")
    parser.add_argument("--skip-vectorize", action="store_true",
                        help="Skip vectorization, embed upscaled PNGs directly into PDF")
    parser.add_argument("--format", default="pdf", choices=["pdf", "jpg", "cbz"],
                        help="Output format: pdf, jpg, or cbz (default: pdf)")
    parser.add_argument("--mode", default="normal", choices=["normal", "batch"],
                        help="Processing mode: normal or batch (default: normal)")
    parser.add_argument("--compress-fmt", default="JPEG", choices=["JPEG", "WebP", "PNG"],
                        help="Compression format after upscale: JPEG, WebP, or PNG for no compression (default: JPEG)")
    parser.add_argument("--compress-q", type=int, default=85,
                        help="Compression quality 1-100 (default: 85)")
    parser.add_argument("--keep-temp", action="store_true",
                        help="Keep temporary intermediate files")

    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"Error: input path does not exist: {args.input}", file=sys.stderr)
        sys.exit(1)

    output = args.output
    if output is None:
        stem = input_path.stem
        if args.format == "jpg":
            output = str(input_path.parent / f"{stem}_repair")
        elif args.format == "cbz":
            output = str(input_path.parent / f"{stem}_repair.cbz")
        else:
            output = str(input_path.parent / f"{stem}_repair.pdf")

    result = run_pipeline(
        args.input,
        output,
        model=args.model,
        scale=args.scale,
        dpi=args.dpi,
        preset=args.preset,
        colormode=args.colormode,
        skip_upscale=args.skip_upscale,
        skip_vectorize=args.skip_vectorize or args.format in ("jpg", "cbz"),
        compress_fmt=None if args.compress_fmt == "PNG" else args.compress_fmt,
        compress_q=args.compress_q,
        output_format=args.format,
        mode=args.mode,
        keep_temp=args.keep_temp,
    )

    if result is None:
        sys.exit(1)


if __name__ == "__main__":
    main()
