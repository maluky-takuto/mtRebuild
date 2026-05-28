import os
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path


def ensure_dir(path):
    Path(path).mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def temp_dir(prefix="mtRebuild_"):
    path = tempfile.mkdtemp(prefix=prefix)
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


def find_files(directory, extensions):
    files = []
    for f in sorted(Path(directory).iterdir()):
        if f.suffix.lower() in extensions:
            files.append(str(f))
    return files


def find_files_recursive(directory, extensions):
    """Return list of (absolute_path, relative_parent_dir) for images in directory tree."""
    results = []
    base = Path(directory)
    for f in sorted(base.rglob("*")):
        if f.is_file() and f.suffix.lower() in extensions:
            rel_parent = f.parent.relative_to(base)
            results.append((str(f), str(rel_parent) if str(rel_parent) != "." else ""))
    return results
