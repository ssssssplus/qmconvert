from __future__ import annotations

import os
import struct
from dataclasses import asdict, dataclass
from pathlib import Path


MUSICEX_MAGIC = b"musicex\x00"
QTAG_MAGIC = b"QTag"
STAG_MAGIC = b"STag"

ENCRYPTED_EXTS = {".mflac", ".mgg", ".qmc0", ".qmc2", ".qmc3", ".qmcflac", ".qmcogg"}
PLAIN_AUDIO_EXTS = {".flac", ".wav", ".mp3", ".m4a", ".aac", ".ogg", ".opus", ".wma"}


@dataclass
class TailMetadata:
    format: str
    audio_size: int
    song_mid: str = ""
    filename: str = ""
    ekey: str | None = None
    tail_size: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


def parse_tail(filepath: Path) -> TailMetadata | None:
    fsize = filepath.stat().st_size
    with filepath.open("rb") as f:
        if fsize >= 16:
            f.seek(-8, os.SEEK_END)
            if f.read(8) == MUSICEX_MAGIC:
                return _parse_musicex(f, fsize)

        if fsize >= 8:
            f.seek(-4, os.SEEK_END)
            tag = f.read(4)
            if tag in (QTAG_MAGIC, STAG_MAGIC):
                return _parse_legacy(f, fsize, tag)
    return None


def _parse_musicex(f, fsize: int) -> TailMetadata | None:
    f.seek(-16, os.SEEK_END)
    tail_size = struct.unpack("<I", f.read(4))[0]
    if tail_size <= 0 or tail_size > 4096 or fsize < tail_size + 16:
        return None

    f.seek(-(16 + tail_size), os.SEEK_END)
    tail = f.read(tail_size)
    song_mid = tail[28:88].decode("utf-16-le", errors="ignore").rstrip("\x00")
    filename = tail[88:184].decode("utf-16-le", errors="ignore").rstrip("\x00")
    return TailMetadata(
        format="musicex",
        song_mid=song_mid,
        filename=filename,
        audio_size=fsize - 16 - tail_size,
        tail_size=tail_size + 16,
    )


def _parse_legacy(f, fsize: int, tag: bytes) -> TailMetadata | None:
    f.seek(-8, os.SEEK_END)
    ekey_len = struct.unpack("<I", f.read(4))[0]
    if ekey_len <= 0 or ekey_len > 4096 or fsize < ekey_len + 8:
        return None

    audio_size = fsize - 8 - ekey_len
    f.seek(audio_size)
    ekey_data = f.read(ekey_len)
    if tag == QTAG_MAGIC:
        parts = ekey_data.split(b",")
        song_mid = parts[0].decode("utf-8", errors="ignore") if parts else ""
        ekey = parts[1].decode("utf-8", errors="ignore") if len(parts) > 1 else ""
    else:
        song_mid = ""
        ekey = ekey_data.decode("utf-8", errors="ignore")

    return TailMetadata(
        format="legacy",
        song_mid=song_mid,
        audio_size=audio_size,
        ekey=ekey.strip() or None,
        tail_size=ekey_len + 8,
    )


def ensure_request_filename(meta: TailMetadata, source: Path) -> str:
    if meta.filename:
        return meta.filename
    if source.suffix.lower() == ".mgg":
        return source.stem + ".mgg"
    return source.stem + ".mflac"


def collect_inputs(target: Path, include_plain: bool = True) -> list[Path]:
    if target.is_file():
        suffix = target.suffix.lower()
        if suffix in ENCRYPTED_EXTS or (include_plain and suffix in PLAIN_AUDIO_EXTS):
            return [target]
        return []

    if not target.is_dir():
        return []

    exts = set(ENCRYPTED_EXTS)
    if include_plain:
        exts.update(PLAIN_AUDIO_EXTS)
    files: list[Path] = []
    for ext in sorted(exts):
        files.extend(target.glob(f"*{ext}"))
    return sorted(files)

