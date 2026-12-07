#!/usr/bin/env python3
"""Timed rotation: show playlist cards one by one, gated on Art Mode.

The state file advances ONLY after a card is successfully shown, so a
switched-off or in-use TV never causes skipped works. Run from cron, e.g.
every 20 minutes for a slow weekday rotation:

    5,25,45 * * * * python3 src/rotate.py

An optional date window (--start/--end, YYYY-MM-DD) limits the run to a
specific exhibition week.
"""
import argparse
import json
import logging
import os
import sys
from datetime import date, datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from src import frame_client as FC

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("rotate")


def load_next_idx(total):
    try:
        with open(config.STATE_FILE, encoding="utf-8") as f:
            nxt = int(json.load(f).get("next_idx", 1))
        return nxt if 1 <= nxt <= total else 1
    except Exception:
        return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", help="first date YYYY-MM-DD")
    ap.add_argument("--end", help="last date YYYY-MM-DD")
    args = ap.parse_args()
    today = date.today()
    if args.start and today < date.fromisoformat(args.start):
        log.info("SKIP before window start %s", args.start)
        return 0
    if args.end and today > date.fromisoformat(args.end):
        log.info("SKIP after window end %s", args.end)
        return 0
    with open(config.PLAYLIST_FILE, encoding="utf-8") as f:
        playlist = json.load(f)
    idx = load_next_idx(len(playlist))
    item = next((x for x in playlist if x.get("index") == idx), None)
    if not item or not os.path.exists(item.get("file", "")):
        log.error("playlist item %d missing or file not found", idx)
        return 0
    if not FC.tv_reachable():
        log.info("SKIP TV unreachable (idx=%d)", idx)
        return 0
    try:
        art = FC.get_art_client()
    except Exception as e:
        log.warning("SKIP cannot connect to TV Art API: %s", e)
        return 0
    if not FC.is_artmode(art):
        log.info("SKIP TV not in Art Mode (idx=%d) — someone may be watching", idx)
        return 0
    content_id, ok, attempts, note = FC.upload_and_select(art, item["file"])
    if ok:
        nxt = idx % len(playlist) + 1
        log.info("ROTATE idx=%d/%d %s (%s) content_id=%s next=%d",
                 idx, len(playlist), item.get("title"), item.get("artist"), content_id, nxt)
        with open(config.STATE_FILE, "w", encoding="utf-8") as f:
            json.dump({"idx": idx, "next_idx": nxt, "content_id": content_id,
                       "title": item.get("title"), "artist": item.get("artist"),
                       "at": datetime.now().isoformat(), "attempts": attempts, "note": note},
                      f, ensure_ascii=False, indent=2)
    else:
        log.error("ROTATE-FAILED idx=%d content_id=%s note=%s", idx, content_id, note)
    return 0


if __name__ == "__main__":
    sys.exit(main())
