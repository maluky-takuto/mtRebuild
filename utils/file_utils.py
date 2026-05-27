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
