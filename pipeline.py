import io
import shutil
import sys
import time
import zipfile
from pathlib import Path

from steps.pdf_extract import extract_pdf_to_images
from steps.upscale import upscale_images
from steps.vectorize import vectorize_images
from steps.svg_to_pdf import merge_svgs_to_pdf
from utils.file_utils import ensure_dir, temp_dir, find_files


SUPPORTED_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
BATCH_EXTS = {".cbz", ".pdf"}
BATCH_ALL_EXTS = {".cbz", ".pdf", ".png", ".jpg", ".jpeg", ".webp"}


def run_pipeline(input_path, output_path, *, model="digital-art-4x", scale=2,
                 dpi=300, preset=None, colormode="color",
                 skip_upscale=False, skip_vectorize=False,
                 compress_fmt="JPEG", compress_q=85,
                 output_format="pdf",
                 mode="normal",
                 keep_temp=False, log=None, progress_cb=None):
    """End-to-end pipeline. mode: 'normal' (auto-detect) or 'batch' (per-file)."""
    input_path = Path(input_path)
    output_path = Path(output_path)

    if input_path.is_dir():
        if mode == "batch":
            batch_files = sorted(
                [f for f in input_path.iterdir()
                 if f.is_file() and f.suffix.lower() in BATCH_ALL_EXTS],
                key=lambda f: f.stem.casefold(),
            )
        else:
            batch_files = sorted(
                [f for f in input_path.iterdir()
                 if f.is_file() and f.suffix.lower() in BATCH_EXTS],
                key=lambda f: f.stem.casefold(),
            )
        if batch_files:
            return _run_batch(batch_files, str(output_path),
                              model=model, scale=scale, dpi=dpi,
                              preset=preset, colormode=colormode,
                              skip_upscale=skip_upscale,
                              skip_vectorize=skip_vectorize,
                              compress_fmt=compress_fmt,
                              compress_q=compress_q,
                              output_format=output_format,
                              log=log, progress_cb=progress_cb)

    return _run_single(str(input_path), str(output_path),
                       model=model, scale=scale, dpi=dpi,
                       preset=preset, colormode=colormode,
                       skip_upscale=skip_upscale,
                       skip_vectorize=skip_vectorize,
                       compress_fmt=compress_fmt,
                       compress_q=compress_q,
                       output_format=output_format,
                       keep_temp=keep_temp,
                       log=log, progress_cb=progress_cb)


def _run_batch(files, output_dir, **kwargs):
    """Process each file in a directory individually."""
    def _log(msg):
        if kwargs.get("log"):
            kwargs["log"](msg)
        else:
            print(msg)

    ensure_dir(output_dir)
    results = []
    total_start = time.time()
    for f in files:
        stem = f.stem
        fmt = kwargs.get("output_format", "pdf")
        if fmt == "jpg":
            out = str(Path(output_dir) / f"{stem}_repair")
        elif fmt == "cbz":
            out = str(Path(output_dir) / f"{stem}_repair.cbz")
        else:
            out = str(Path(output_dir) / f"{stem}_repair.pdf")

        if Path(out).exists():
            _log(f"-- 跳过: {f.name} (输出已存在) --")
            continue

        _log(f"-- 处理: {f.name} --")
        start = time.time()
        result = _run_single(str(f), out, **kwargs)
        elapsed = time.time() - start
        if result:
            results.append(result)
            _log(f"  耗时: {elapsed:.1f}秒")
    total_elapsed = time.time() - total_start
    skipped = len(files) - len(results)
    _log(f"批量处理完成，共 {len(results)} 个文件。"
         + (f" 跳过 {skipped} 个已存在的文件。" if skipped else ""))
    _log(f"总耗时: {total_elapsed:.1f}秒")
    return results[0] if results else None


def _run_single(input_path, output_path, *, model="digital-art-4x", scale=2,
                dpi=300, preset=None, colormode="color",
                skip_upscale=False, skip_vectorize=False,
                compress_fmt="JPEG", compress_q=85,
                output_format="pdf",
                keep_temp=False, log=None, progress_cb=None):
    """Process a single input (file or image directory) through the pipeline."""
    def _log(msg):
        if log:
            log(msg)
        else:
            print(msg)

    is_raster_out = (output_format in ("jpg", "cbz"))
    if is_raster_out:
        total = 1 + (not skip_upscale) + 1
    else:
        total = 1 + (not skip_upscale) + (2 if not skip_vectorize else 1)
    step = 0

    def _progress():
        pct = int(step / total * 100) if total > 0 else 0
        if progress_cb:
            progress_cb(pct)

    input_path = Path(input_path)
    output_path = Path(output_path)

    with temp_dir() as work_dir:
        # Step 1: Prepare input images
        step += 1
        _log(f"[{step}/{total}] 准备输入图片...")
        if input_path.suffix.lower() == ".pdf":
            source_dir = str(Path(work_dir) / "extracted")
            extract_pdf_to_images(str(input_path), source_dir, dpi=dpi)
            _log(f"      从PDF提取了页面")
        elif input_path.suffix.lower() == ".cbz":
            source_dir = str(Path(work_dir) / "extracted")
            ensure_dir(source_dir)
            _extract_cbz(str(input_path), source_dir)
            _log(f"      从CBZ提取了页面")
        elif input_path.is_dir():
            source_dir = str(input_path)
            _log(f"      使用目录中的图片")
        else:
            source_dir = str(Path(work_dir) / "extracted")
            ensure_dir(source_dir)
            shutil.copy2(str(input_path), str(Path(source_dir) / input_path.name))
            _log(f"      加载图片: {input_path.name}")

        images = find_files(source_dir, SUPPORTED_EXTS)
        if not images:
            _log("错误: 没有找到输入图片。")
            return None
        _progress()

        # Step 2: Upscale (optional)
        if skip_upscale:
            _log(f"      跳过放大")
            working_dir = source_dir
        else:
            step += 1
            _log(f"[{step}/{total}] 无损放大中 ({model}, x{scale})...")
            working_dir = str(Path(work_dir) / "upscaled")
            upscale_images(source_dir, working_dir, model_name=model, scale=scale)
            _log(f"      放大完成")
            _progress()

        # Compress (optional, independent)
        if compress_fmt and compress_fmt != "PNG":
            _log(f"      压缩为 {compress_fmt} (quality={compress_q})...")
            comp_dir = str(Path(work_dir) / "compressed")
            _compress_images(working_dir, comp_dir, compress_fmt, compress_q)
            working_dir = comp_dir
            _log(f"      压缩完成")

        # Step 3: Output
        if output_format == "cbz":
            step += 1
            _log(f"[{step}/{total}] 保存CBZ文件...")
            _save_images_as_cbz(working_dir, str(output_path))
            _log(f"      输出: {output_path}")
            _progress()
        elif is_raster_out:
            step += 1
            _log(f"[{step}/{total}] 保存JPG文件...")
            _save_images_as_jpg(working_dir, str(output_path))
            _log(f"      输出: {output_path}")
            _progress()
        elif skip_vectorize:
            step += 1
            _log(f"[{step}/{total}] 跳过矢量化，直接嵌入图片到PDF...")
            _embed_images_to_pdf(find_files(working_dir, SUPPORTED_EXTS), str(output_path))
            _log(f"      输出: {output_path}")
            _progress()
        else:
            step += 1
            _log(f"[{step}/{total}] 矢量化中 (colormode={colormode}, preset={preset or '默认'})...")
            svg_dir = str(Path(work_dir) / "svg")
            svg_paths = vectorize_images(working_dir, svg_dir, preset=preset, colormode=colormode)
            _log(f"      生成了 {len(svg_paths)} 个SVG")
            _progress()

            step += 1
            _log(f"[{step}/{total}] 合并为PDF...")
            merge_svgs_to_pdf(svg_paths, str(output_path))
            _log(f"      输出: {output_path}")
            _progress()

    if progress_cb:
        progress_cb(100)
    _log("完成。")
    return str(output_path)


def _compress_images(input_dir, output_dir, fmt, quality):
    from PIL import Image
    ensure_dir(output_dir)
    new_paths = []
    for p in sorted(Path(input_dir).iterdir()):
        if p.suffix.lower() not in SUPPORTED_EXTS:
            continue
        img = Image.open(p).convert("RGB")
        out = str(Path(output_dir) / f"{p.stem}.{fmt.lower()}")
        img.save(out, fmt, quality=quality, optimize=True)
        new_paths.append(out)
    return new_paths


def _embed_images_to_pdf(image_paths, output_pdf):
    from reportlab.pdfgen import canvas as rl_canvas
    from PIL import Image

    first = Image.open(image_paths[0])
    c = rl_canvas.Canvas(output_pdf, pagesize=first.size)
    for img_path in image_paths:
        img = Image.open(img_path)
        c.setPageSize(img.size)
        c.drawImage(img_path, 0, 0, width=img.width, height=img.height)
        c.showPage()
    c.save()


def _save_images_as_jpg(input_dir, output_dir):
    from PIL import Image
    ensure_dir(output_dir)
    saved = []
    for p in sorted(Path(input_dir).iterdir()):
        if p.suffix.lower() not in SUPPORTED_EXTS:
            continue
        img = Image.open(p).convert("RGB")
        out = str(Path(output_dir) / f"{p.stem}.jpg")
        img.save(out, "JPEG", quality=92, optimize=True)
        saved.append(out)
    return saved


def _extract_cbz(cbz_path, output_dir):
    with zipfile.ZipFile(cbz_path, "r") as zf:
        entries = sorted(
            [n for n in zf.namelist() if n.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))],
            key=lambda n: n.casefold(),
        )
        used_names = set()
        for name in entries:
            zf.extract(name, output_dir)
            extracted = Path(output_dir) / name
            stem, suffix = extracted.stem, extracted.suffix
            base = f"{stem}{suffix}"
            counter = 1
            while base.lower() in used_names:
                base = f"{stem}_{counter}{suffix}"
                counter += 1
            used_names.add(base.lower())
            target = Path(output_dir) / base
            if extracted != target:
                shutil.move(str(extracted), str(target))
            try:
                extracted.parent.rmdir()
            except OSError:
                pass
            try:
                extracted.parent.parent.rmdir()
            except OSError:
                pass


def _save_images_as_cbz(input_dir, output_cbz):
    from PIL import Image
    with zipfile.ZipFile(output_cbz, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(Path(input_dir).iterdir()):
            if p.suffix.lower() not in SUPPORTED_EXTS:
                continue
            img = Image.open(p).convert("RGB")
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=90, optimize=True)
            buf.seek(0)
            zf.writestr(f"{p.stem}.jpg", buf.read())
