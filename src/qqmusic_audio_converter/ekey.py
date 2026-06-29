from __future__ import annotations

import json
import urllib.error
import urllib.request


def fetch_ekey(song_mid: str, filename: str, cookie: str, uin: str) -> tuple[str | None, dict]:
    """Fetch the per-file QMC2 ekey from QQ Music.

    The filename is sent exactly as stored in the musicex footer. This matters
    for Premium Master files such as AIM*.mflac, which are not covered by the
    older F0M0 media-mid naming convention.
    """
    request_data = {
        "comm": {
            "cv": 4747474,
            "ct": 24,
            "format": "json",
            "inCharset": "utf-8",
            "outCharset": "utf-8",
            "notice": 0,
            "platform": "yqq.json",
            "needNewCode": 1,
            "uin": int(uin or 0),
            "g_tk_new_20200303": 5381,
            "g_tk": 5381,
        },
        "req_1": {
            "module": "vkey.GetVkeyServer",
            "method": "CgiGetVkey",
            "param": {
                "filename": [filename],
                "guid": "10000",
                "songmid": [song_mid],
                "songtype": [0],
                "uin": str(uin or "0"),
                "loginflag": 1,
                "platform": "20",
            },
        },
    }
    req = urllib.request.Request(
        "https://u.y.qq.com/cgi-bin/musicu.fcg",
        json.dumps(request_data, separators=(",", ":")).encode("utf-8"),
        method="POST",
    )
    req.add_header("Content-Type", "application/json")
    req.add_header("Cookie", cookie)
    req.add_header("User-Agent", "QQMusic/21")

    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            result = json.loads(resp.read().decode("utf-8", errors="replace"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        return None, {"error": type(exc).__name__}

    info = (result.get("req_1", {}).get("data", {}).get("midurlinfo") or [{}])[0]
    ekey = (info.get("ekey") or "").strip()
    detail = {
        "result": info.get("result"),
        "filename": info.get("filename") or filename,
        "ekey_len": len(ekey),
        "purl_len": len(info.get("purl") or ""),
        "vkey_len": len(info.get("vkey") or ""),
    }
    return (ekey or None), detail

