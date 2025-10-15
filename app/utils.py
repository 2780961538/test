from pathlib import Path
from base64 import b64encode
from typing import BinaryIO


def encode(path: Path) -> str:
    """encode file to base64 string"""
    with open(path, "rb") as f:
        return b64encode(f.read()).decode("utf-8")


def validate_format(filename: str, supported: list[str]) -> bool:
    """validate file format against supported list"""
    ext = Path(filename).suffix.lower()
    return ext in supported


def get_file_size(file: BinaryIO) -> int:
    """get file size in bytes"""
    file.seek(0, 2)
    size = file.tell()
    file.seek(0)
    return size
