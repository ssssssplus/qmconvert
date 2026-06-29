from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

from . import __version__
from .auth import extract_cookie_from_process
from .config import config_file, ekey_dir, load_config, load_cached_ekey, save_config
from .converter import TARGET_FORMATS, convert_one
from .tail import collect_inputs, ensure_request_filename, parse_tail


def emit(obj: dict) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def cmd_auth(_: argparse.Namespace) -> int:
    result = extract_cookie_from_process()
    if not result.get("ok"):
        emit(result)
        return 1
    config = {"cookie": result["cookie"], "uin": result["uin"], "updated_at": int(time.time())}
    save_config(config)
    emit({
        "ok": True,
        "uin": result["uin"],
        "cookie_len": len(result["cookie"]),
        "config": str(config_file()),
    })
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    target = Path(args.input).expanduser()
    files = collect_inputs(target, include_plain=args.include_plain)
    results = []
    for path in files:
        meta = parse_tail(path)
        if meta:
            item = meta.to_dict()
            item["file"] = str(path)
            filename = ensure_request_filename(meta, path)
            item["request_filename"] = filename
            item["has_cached_ekey"] = bool(load_cached_ekey(meta.song_mid, filename))
        else:
            item = {"file": str(path), "format": "plain", "suffix": path.suffix.lower()}
        results.append(item)
    emit({"ok": bool(results), "count": len(results), "results": results})
    return 0 if results else 1


def cmd_convert(args: argparse.Namespace) -> int:
    target = Path(args.input).expanduser()
    output_dir = Path(args.output).expanduser() if args.output else Path.cwd() / "converted"
    files = collect_inputs(target, include_plain=True)
    if not files:
        emit({"ok": False, "error": f"no supported audio files found: {target}"})
        return 1

    config = load_config()
    results = [
        convert_one(
            path,
            output_dir,
            config,
            target_format=args.to,
            auto_auth=args.auto_auth,
            no_network=args.no_network,
            ffmpeg=args.ffmpeg,
        )
        for path in files
    ]
    ok = all(item.get("ok") for item in results)
    emit({"ok": ok, "count": len(results), "results": results})
    return 0 if ok else 1


def cmd_doctor(_: argparse.Namespace) -> int:
    config = load_config()
    emit({
        "ok": True,
        "version": __version__,
        "config": str(config_file()),
        "has_cookie": bool(config.get("cookie") and config.get("uin")),
        "uin": config.get("uin", ""),
        "ekey_cache": str(ekey_dir()),
        "ffmpeg": shutil.which("ffmpeg") or "",
    })
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="qmac", description="QQ Music encrypted audio converter")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_auth = sub.add_parser("auth", help="extract QQMusic session cookie from running QQMusic.exe")
    p_auth.set_defaults(func=cmd_auth)

    p_inspect = sub.add_parser("inspect", help="inspect encrypted-file footer metadata")
    p_inspect.add_argument("input", help="file or directory")
    p_inspect.add_argument("--include-plain", action="store_true", help="also list regular audio files")
    p_inspect.set_defaults(func=cmd_inspect)

    p_convert = sub.add_parser("convert", help="decode encrypted files or transcode regular audio")
    p_convert.add_argument("input", help="file or directory")
    p_convert.add_argument("-o", "--output", help="output directory; defaults to ./converted")
    p_convert.add_argument("--to", choices=sorted(TARGET_FORMATS), default="same", help="optional target audio format")
    p_convert.add_argument("--auto-auth", action="store_true", help="run auth automatically if no saved cookie exists")
    p_convert.add_argument("--no-network", action="store_true", help="use only embedded/cached ekeys")
    p_convert.add_argument("--ffmpeg", default="ffmpeg", help="ffmpeg executable for regular transcoding")
    p_convert.set_defaults(func=cmd_convert)

    p_doctor = sub.add_parser("doctor", help="show local configuration status")
    p_doctor.set_defaults(func=cmd_doctor)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

