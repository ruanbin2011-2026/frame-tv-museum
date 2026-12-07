#!/usr/bin/env python3
"""Samsung Frame TV art-channel client helpers.

Core rule of this project: uploads are gated on Art Mode. If someone is
watching TV, or the TV is off/unreachable, do nothing — never upload,
never select, never wake the TV.

API notes (verified against samsungframetv 4.2.0, art.py):
  - get_artmode() returns the string "on"/"off"; _try_get_artmode() is the
    library's safe variant (returns None instead of raising).
  - select_image() returns None on success; error -7 is raised as a
    ResponseError whose message contains "error number -7".
  - upload() defaults to file_type="png"; JPEGs must pass file_type="JPEG".
  - get_current() may return a string content_id or a dict with one.
"""
import json
import logging
import os
import socket
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    import config
    TV_HOST = config.TV_HOST
    TOKEN_FILE = config.TOKEN_FILE
except ImportError:  # fall back to environment / placeholder
    TV_HOST = os.environ.get("FRAME_TV_HOST", "192.168.1.100")
    TOKEN_FILE = os.environ.get("FRAME_TOKEN_FILE", "token.txt")

log = logging.getLogger("frame-client")
MAX_SELECT_RETRIES = 3
RETRY_DELAY = 2
CONNECT_TIMEOUT = 5


def tv_reachable(host=TV_HOST, port=8001, timeout=CONNECT_TIMEOUT):
    """TCP reachability probe only — sends no control commands, wakes nothing."""
    try:
        s = socket.create_connection((host, port), timeout=timeout)
        s.close()
        return True
    except OSError:
        return False


def get_art_client(host=TV_HOST, token_file=TOKEN_FILE):
    from samsungframetv import SamsungTVWS
    return SamsungTVWS(host, token_file=token_file).art()


def extract_content_id(cur):
    if isinstance(cur, str):
        return cur
    if isinstance(cur, dict):
        for k in ("content_id", "current_content_id", "id", "contentId"):
            if cur.get(k):
                return cur[k]
    return None


def is_artmode(art):
    """True only when the TV is positively in Art Mode.
    Any error / no-answer counts as 'not art mode' (silence first)."""
    for name in ("_try_get_artmode", "get_artmode", "is_artmode"):
        fn = getattr(art, name, None)
        if not callable(fn):
            continue
        try:
            r = fn()
        except Exception as e:
            log.warning("artmode check %s() failed: %s", name, e)
            return False
        if r is None:
            return False
        if isinstance(r, bool):
            return r
        if isinstance(r, str):
            return r.lower() in ("on", "true", "1")
        if isinstance(r, dict):
            v = r.get("value", r.get("artmode"))
            if isinstance(v, bool):
                return v
            if isinstance(v, str):
                return v.lower() in ("on", "true", "1")
        return bool(r)
    log.error("no artmode check method found in art client")
    return False


def _is_minus7(obj):
    if obj is None:
        return False
    if isinstance(obj, dict):
        err = obj.get("error") or obj.get("Error") or {}
        if isinstance(err, dict) and err.get("code") in (-7, "-7"):
            return True
        return "-7" in json.dumps(obj, ensure_ascii=False)
    return "-7" in str(obj)


def select_with_retry(art, content_id):
    """Select an image, handling the notorious -7 error.

    -7 is often a false alarm (the picture actually changed). Strategy:
    on -7, wait 2s, read get_current(); if it matches, treat as success;
    otherwise retry, up to 3 attempts. Returns (ok, attempts, note).
    """
    for attempt in range(1, MAX_SELECT_RETRIES + 1):
        try:
            result = art.select_image(content_id)
            minus7 = _is_minus7(result)
        except Exception as e:
            minus7 = _is_minus7(e)
            log.warning("select_image attempt %d raised: %s", attempt, e)
        if not minus7:
            return True, attempt, "ok"
        log.warning("select_image -7 attempt=%d, checking current after %ds",
                    attempt, RETRY_DELAY)
        time.sleep(RETRY_DELAY)
        try:
            cur_id = extract_content_id(art.get_current())
        except Exception as e:
            log.warning("get_current failed after -7: %s", e)
            cur_id = None
        if cur_id == content_id:
            return True, attempt, "-7 false alarm, current matches"
    return False, MAX_SELECT_RETRIES, "-7 persists, image did not change"


def upload_and_select(art, image_path):
    """Upload one image (matte none, full frame) and select it."""
    ext = os.path.splitext(image_path)[1].lower()
    file_type = "JPEG" if ext in (".jpg", ".jpeg") else "PNG"
    content_id = art.upload(image_path, file_type=file_type)
    if not content_id:
        return None, False, 0, "upload returned no content_id"
    ok, attempts, note = select_with_retry(art, content_id)
    return content_id, ok, attempts, note


def pair(host=TV_HOST, token_file=TOKEN_FILE):
    """One-time pairing (manual): watch the TV and press Allow."""
    print(f"Pairing with TV {host} — press Allow on the TV when prompted...")
    art = get_art_client(host, token_file)
    cur = art.get_current()
    print("Pair OK. Current art:", cur, "| token saved to", token_file)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    if len(sys.argv) > 1 and sys.argv[1] == "pair":
        pair()
    else:
        print("reachable:", tv_reachable())
