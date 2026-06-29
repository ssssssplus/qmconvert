from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path


APP_NAME = "qqmusic-audio-converter"


def config_dir() -> Path:
    override = os.environ.get("QMAC_CONFIG_DIR")
    if override:
        return Path(override).expanduser()
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / APP_NAME
    return Path.home() / ".config" / APP_NAME


def config_file() -> Path:
    return config_dir() / "config.json"


def ekey_dir() -> Path:
    return config_dir() / "ekeys"


def load_config() -> dict:
    path = config_file()
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def save_config(config: dict) -> None:
    path = config_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")


def ekey_cache_name(song_mid: str, filename: str) -> str:
    raw = f"{song_mid}|{filename}".encode("utf-8", errors="ignore")
    return hashlib.sha1(raw).hexdigest() + ".json"


def load_cached_ekey(song_mid: str, filename: str) -> str | None:
    path = ekey_dir() / ekey_cache_name(song_mid, filename)
    if not path.exists():
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8")).get("ekey", "").strip()
    except (OSError, json.JSONDecodeError):
        return None
    return value or None


def save_cached_ekey(song_mid: str, filename: str, ekey: str) -> None:
    ekey_dir().mkdir(parents=True, exist_ok=True)
    payload = {
        "song_mid": song_mid,
        "filename": filename,
        "ekey": ekey,
        "cached_at": int(time.time()),
    }
    (ekey_dir() / ekey_cache_name(song_mid, filename)).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

