"""Explicit local Windows OCR of owner-rendered page PNGs, never an upload."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import subprocess
from pathlib import Path

from pypdf import PdfReader

LIMIT = 20 * 1024**2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("page_directory", type=Path)
    args = parser.parse_args()
    if os.name != "nt":
        raise SystemExit("Windows local OCR helper only.")
    exe = Path("C:/Program Files/Tesseract-OCR/tesseract.exe")
    if not exe.is_file() or exe.is_symlink():
        raise SystemExit("Install and verify local Tesseract separately before using this helper.")
    if args.pdf.is_symlink() or not 0 < args.pdf.stat().st_size <= LIMIT:
        raise SystemExit("Use a regular PDF of at most 20 MiB.")
    digest = hashlib.sha256(args.pdf.read_bytes()).hexdigest()
    reader = PdfReader(args.pdf)
    if reader.is_encrypted or not 1 <= len(reader.pages) <= 50:
        raise SystemExit("Use an unencrypted PDF of 1–50 pages.")
    pages = []
    for number in range(1, len(reader.pages) + 1):
        image = args.page_directory / f"page-{number:03d}.png"
        if image.is_symlink() or not 0 < image.stat().st_size <= LIMIT:
            raise SystemExit("Use regular page PNG files of at most 20 MiB.")
        with image.open("rb") as stream:
            header = stream.read(24)
        if len(header) != 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
            raise SystemExit("Invalid PNG header.")
        width, height = struct.unpack(">II", header[16:24])
        if not 0 < width * height <= 20_000_000:
            raise SystemExit("Page exceeds the pixel budget.")
        result = subprocess.run(
            [str(exe), str(image.resolve(strict=True)), "stdout", "-l", "eng"],
            capture_output=True,
            timeout=30,
            check=True,
            shell=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        text = result.stdout.decode("utf-8").strip()
        if len(text) > 20000:
            raise SystemExit("Page transcript exceeds intake budget.")
        pages.append(text)
    if sum(map(len, pages)) > 200000 or not any(pages):
        raise SystemExit("Transcript outside intake budget.")
    if hashlib.sha256(args.pdf.read_bytes()).hexdigest() != digest:
        raise SystemExit("Source changed during OCR.")
    print(json.dumps({"content_hash": digest, "pages": pages}, ensure_ascii=True))


if __name__ == "__main__":
    main()
