#!/usr/bin/env python3
"""Info-band cards: artwork + bottom band (date, weather, sunrise, events).

Used between museum weeks: the TV shows a favorite artwork with a live
info band. Rendering always happens fresh for the current time slot
(morning/noon/evening grading), never from a stale pre-render.
Weather comes from context.json (see refresh_context.py, Open-Meteo).
"""
import hashlib
import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

W, H = config.CANVAS_W, config.CANVAS_H
BAND_H = 320
GOLD = (201, 168, 106)
WHITE = (255, 255, 255)
SOFT = (235, 232, 225)
SERIF_B = os.path.join(config.FONT_DIR, "NotoSerifCJK-Bold.ttc")
SANS_R = os.path.join(config.FONT_DIR, "NotoSansCJK-Regular.ttc")
SANS_B = os.path.join(config.FONT_DIR, "NotoSansCJK-Bold.ttc")
SLOT_BOUNDS = [("morning", 5, 11), ("noon", 11, 17), ("evening", 17, 29)]
SLOT_LABEL = {"morning": "早晨", "noon": "中午", "evening": "晚上"}


def font(path, size):
    return ImageFont.truetype(path, size, index=config.FONT_INDEX_SC)


def grade(im, preset):
    """Light per-slot color grading."""
    if preset == "morning":
        im = ImageEnhance.Brightness(im).enhance(1.03)
        im = ImageEnhance.Color(im).enhance(1.02)
        im = Image.blend(im, Image.new("RGB", im.size, (111, 135, 184)), 0.05)
    elif preset == "evening":
        im = ImageEnhance.Brightness(im).enhance(0.93)
        im = ImageEnhance.Color(im).enhance(1.05)
        im = ImageEnhance.Contrast(im).enhance(1.02)
        im = Image.blend(im, Image.new("RGB", im.size, (201, 138, 61)), 0.07)
    return im


def overlay_band(im, lines_left, lines_right, accent=None):
    band = Image.new("RGBA", (W, BAND_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(band)
    d.rectangle([0, 0, W, BAND_H], fill=(10, 10, 12, 165))
    d.rectangle([0, 0, W, 4], fill=GOLD + (255,))
    if accent:
        d.rectangle([120, 56, 132, BAND_H - 56], fill=GOLD + (255,))
    im = im.convert("RGBA")
    im.alpha_composite(band, (0, H - BAND_H))
    d = ImageDraw.Draw(im)
    x = 200 if accent else 120
    d.text((x, H - BAND_H + 58), lines_left[0], font=font(SERIF_B, 88), fill=WHITE + (255,))
    d.text((x, H - BAND_H + 178), lines_left[1], font=font(SANS_R, 48), fill=SOFT + (255,))
    for i, line in enumerate(lines_right):
        f = font(SANS_B, 56) if i == 0 else font(SANS_R, 48)
        bb = d.textbbox((0, 0), line, font=f)
        d.text((W - 120 - (bb[2] - bb[0]), H - BAND_H + (62 if i == 0 else 150)),
               line, font=f, fill=WHITE + (255,))
    return im.convert("RGB")


def current_slot(now):
    h = now.hour
    for name, start, end in SLOT_BOUNDS:
        if start <= h < end % 24 or (end > 24 and h < end - 24):
            return name
    return "evening"


def upcoming_event(ctx, now, within_days=3):
    best = None
    for ev in ctx.get("events", []):
        if ev.get("kind") == "daily":
            continue
        try:
            d = datetime.strptime(ev["date"], "%Y-%m-%d").date()
        except (KeyError, ValueError):
            continue
        days = (d - now.date()).days
        if 0 <= days <= within_days and (best is None or days < best["days_away"]):
            ev = dict(ev, days_away=days)
            best = ev
    return best


def band_lines(ctx, slot, now, event):
    title = ctx["artwork"]["title"]
    w = ctx["weather"]
    date_line = "%s年%s月%s日 %s" % (now.year, now.month, now.day, ctx.get("weekday", ""))
    if event:
        left = (title, "重要日期提示 · 距 %s月%s日还有 %d 天"
                % (int(event["date"][5:7]), int(event["date"][8:10]), event["days_away"]))
        right = (date_line, "%s %s %s %s" % (event["date"][5:].replace("-", "月") + "日",
                                             event.get("weekday", ""), event.get("time", ""),
                                             event["text"]))
        return left, right, "event"
    slot_temp_key = {"morning": "07:30", "noon": "12:00", "evening": "19:00"}[slot]
    weather_line = "%s %s %s°C · 日出 %s · 空气质量 %s" % (
        ctx.get("city", config.CITY_NAME), w.get("condition", ""),
        w.get("hourly", {}).get(slot_temp_key, ""), w.get("sunrise", ""), w.get("aqi", ""))
    left = (title, "%s %s" % (SLOT_LABEL[slot], now.strftime("%H:%M")))
    return left, (date_line, weather_line), None


def render_one(base_image, slot, ctx, now, out_path):
    base = Image.open(base_image).convert("RGB")
    if base.size != (W, H):
        base = base.resize((W, H), Image.LANCZOS)
    left, right, accent = band_lines(ctx, slot, now, upcoming_event(ctx, now))
    im = overlay_band(grade(base.copy(), slot), left, right, accent=accent)
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    im.save(out_path, quality=92)
    return out_path, hashlib.sha256(open(out_path, "rb").read()).hexdigest()


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="base artwork image (3840x2160)")
    ap.add_argument("--out", default="rendered/current.jpg")
    args = ap.parse_args()
    with open(config.CONTEXT_FILE, encoding="utf-8") as f:
        ctx = json.load(f)
    now = datetime.now()
    p, h = render_one(args.src, current_slot(now), ctx, now, args.out)
    print("rendered", p, "sha256=" + h[:16])
