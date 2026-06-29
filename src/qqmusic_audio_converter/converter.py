from __future__ import annotations

import base64
import shutil
import subprocess
import time
from pathlib import Path

from .auth import extract_cookie_from_process
from .config import load_cached_ekey, save_cached_ekey, save_config
from .crypto import derive_key
from .ekey import fetch_ekey
from .map_cipher import MapCipher
from .rc4 import RC4Cipher
from .tail import PLAIN_AUDIO_EXTS, ensure_request_filename, parse_tail


TARGET_FORMATS = {"same", "flac", "mp3", "wav", "m4a", "ogg", "opus"}


def sniff_ext(data: bytes) -> str:
    if data.startswith(b"fLaC"):
        return ".flac"
    if data.startswith(b"OggS"):
        return ".ogg"
    if data.startswith(b"ID3") or (len(data) > 1 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0):
        return ".mp3"
    if data[4:8] == b"ftyp":
        return ".m4a"
    return ".bin"


def make_cipher(key: bytes):
    if len(key) > 300:
        return RC4Cipher(key)
    return MapCipher(key)


def decrypt_to_audio(source: Path, output_dir: Path, ekey_b64: str, audio_size: int) -> dict:
    try:
        raw_key = base64.b64decode(ekey_b64)
    except Exception:
        return {"ok": False, "error": "invalid ekey encoding", "file": str(source)}

    final_key = derive_key(raw_key)
    if final_key is None:
        return {"ok": False, "error": "key derivation failed", "file": str(source)}

    with source.open("rb") as fin:
        preview = bytearray(fin.read(min(32, audio_size)))
    preview_cipher = make_cipher(final_key)
    preview_cipher.decrypt(preview, 0)
    out_ext = sniff_ext(bytes(preview))

    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / f"{source.stem}{out_ext}"

    cipher = make_cipher(final_key)
    offset = 0
    chunk_size = 1024 * 1024
    with source.open("rb") as fin, out_path.open("wb") as fout:
        while offset < audio_size:
            read_size = min(chunk_size, audio_size - offset)
            buf = bytearray(fin.read(read_size))
            if not buf:
                break
            cipher.decrypt(buf, offset)
            fout.write(buf)
            offset += len(buf)

    with out_path.open("rb") as fout:
        head = fout.read(16)
    return {
        "ok": out_ext != ".bin",
        "output": str(out_path),
        "format": out_ext.lstrip("."),
        "bytes": out_path.stat().st_size,
        "head": head[:8].hex(),
        "warning": None if out_ext != ".bin" else "decrypted header was not recognized",
    }


def transcode_audio(source: Path, output_dir: Path, target_format: str, ffmpeg: str = "ffmpeg") -> dict:
    if target_format not in TARGET_FORMATS or target_format == "same":
        return {"ok": True, "output": str(source), "format": source.suffix.lstrip(".")}

    exe = shutil.which(ffmpeg)
    if not exe:
        return {
            "ok": False,
            "error": "ffmpeg not found",
            "hint": "Install ffmpeg or omit --to to keep the decoded source format.",
            "file": str(source),
        }

    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / f"{source.stem}.{target_format}"
    command = [exe, "-hide_banner", "-loglevel", "error", "-y", "-i", str(source), str(out_path)]
    proc = subprocess.run(command, capture_output=True, text=True)
    if proc.returncode != 0:
        return {"ok": False, "error": "ffmpeg failed", "stderr": proc.stderr.strip(), "file": str(source)}
    return {
        "ok": True,
        "output": str(out_path),
        "format": target_format,
        "bytes": out_path.stat().st_size,
    }


def convert_one(
    source: Path,
    output_dir: Path,
    config: dict,
    target_format: str = "same",
    auto_auth: bool = False,
    no_network: bool = False,
    ffmpeg: str = "ffmpeg",
) -> dict:
    source = source.expanduser().resolve()
    encrypted_meta = parse_tail(source)

    if encrypted_meta is None:
        if source.suffix.lower() in PLAIN_AUDIO_EXTS and target_format != "same":
            result = transcode_audio(source, output_dir, target_format, ffmpeg=ffmpeg)
            result.update({"file": str(source), "source": "plain"})
            return result
        return {"ok": False, "error": "unsupported file format", "file": str(source)}

    filename = ensure_request_filename(encrypted_meta, source)
    song_mid = encrypted_meta.song_mid
    ekey = encrypted_meta.ekey or load_cached_ekey(song_mid, filename)
    fetch_detail = None

    if not ekey and not no_network:
        cookie = config.get("cookie", "")
        uin = config.get("uin", "")
        if (not cookie or not uin) and auto_auth:
            auth = extract_cookie_from_process()
            if auth.get("ok"):
                config.update({"cookie": auth["cookie"], "uin": auth["uin"], "updated_at": int(time.time())})
                save_config(config)
                cookie, uin = auth["cookie"], auth["uin"]
        if not cookie or not uin:
            return {"ok": False, "error": "not authenticated. Run: qmac auth", "file": str(source)}
        ekey, fetch_detail = fetch_ekey(song_mid, filename, cookie, uin)
        if ekey:
            save_cached_ekey(song_mid, filename, ekey)

    if not ekey:
        return {
            "ok": False,
            "error": "empty ekey",
            "file": str(source),
            "song_mid": song_mid,
            "filename": filename,
            "fetch": fetch_detail,
        }

    decrypt_result = decrypt_to_audio(source, output_dir, ekey, encrypted_meta.audio_size)
    decrypt_result.update({
        "file": str(source),
        "source": "encrypted",
        "song_mid": song_mid,
        "filename": filename,
        "fetch": fetch_detail,
    })
    if not decrypt_result.get("ok"):
        return decrypt_result

    decoded_path = Path(decrypt_result["output"])
    if target_format != "same" and target_format != decrypt_result.get("format"):
        transcode_result = transcode_audio(decoded_path, output_dir, target_format, ffmpeg=ffmpeg)
        transcode_result.update({
            "file": str(source),
            "source": "encrypted",
            "decoded": decrypt_result,
            "song_mid": song_mid,
            "filename": filename,
        })
        return transcode_result

    return decrypt_result

