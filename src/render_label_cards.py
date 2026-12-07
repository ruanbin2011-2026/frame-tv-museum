#!/usr/bin/env python3
"""Render museum-label cards over plain 3840x2160 artwork images.

Layout (finalized after several on-TV iterations):
  - Top-left: two-line series mark, justified to a common width, no backdrop.
  - Bottom-right: vertical museum-label panel (~3% white tint, no blur,
    thin border kept), width adaptive to content (620-880 px).
  - Card A (basic): title ZH / title EN / date / gold rule / artist ZH+EN.
  - Card B (appreciation): short curatorial note + holding institution.
  - Text color adapts to the luminance under the panel, with a soft halo
    shadow so type stays readable over busy paint.

Input : PLAIN_DIR/work-XX.jpg (plain full-frame artwork, 3840x2160)
        + a works JSON (see examples/week1-impressionists.json)
Output: OUTPUT_DIR/work-XXa.jpg / work-XXb.jpg + playlist.json
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = config.CANVAS_W, config.CANVAS_H
SERIF_B = os.path.join(config.FONT_DIR, "NotoSerifCJK-Bold.ttc")
SANS_R = os.path.join(config.FONT_DIR, "NotoSansCJK-Regular.ttc")
SANS_B = os.path.join(config.FONT_DIR, "NotoSansCJK-Bold.ttc")

PAD = 44
MARGIN = 90
RADIUS = 20
TINT_ALPHA = 8  # ~3% tint, no blur
INK = (20, 30, 44)
WHITE = (255, 255, 255)
GOLD_L = (214, 182, 118)
GOLD_D = (128, 100, 40)
GREY_L = (226, 228, 232)
GREY_D = (84, 96, 110)
NO_BREAK_BEFORE = "。，、；：！？）」』…·"


def font(path, size):
    return ImageFont.truetype(path, size, index=config.FONT_INDEX_SC)


def text_w(d, s, f):
    bb = d.textbbox((0, 0), s, font=f)
    return bb[2] - bb[0]


def wrap(d, s, f, max_w):
    """Character wrap for CJK text with punctuation rules."""
    lines, cur = [], ""
    for ch in s:
        trial = cur + ch
        if text_w(d, trial, f) <= max_w or ch in NO_BREAK_BEFORE:
            cur = trial
        else:
            lines.append(cur)
            cur = ch
    if cur:
        lines.append(cur)
    return lines


def fit_font(d, s, path, size, max_w, min_size=34):
    f = font(path, size)
    while text_w(d, s, f) > max_w and size > min_size:
        size -= 2
        f = font(path, size)
    return f


def region_lum(base, x0, y0, w, h):
    small = base.crop((x0, y0, x0 + w, y0 + h)).convert("L").resize((24, 24))
    px = list(small.getdata())
    return sum(px) / len(px)


def palette(lum):
    if lum >= 138:
        return dict(main=INK + (255,), sub=GREY_D + (255,), gold=GOLD_D + (255,),
                    halo=(255, 255, 255, 150), rule=GOLD_D + (210,))
    return dict(main=WHITE + (255,), sub=GREY_L + (255,), gold=GOLD_L + (255,),
                halo=(0, 0, 0, 160), rule=GOLD_L + (210,))


def draw_justified(d, x, y, s, f, target_w, fill, halo):
    widths = [text_w(d, ch, f) for ch in s]
    extra = (target_w - sum(widths)) / max(1, len(s) - 1)
    cx = x
    for ch, cw in zip(s, widths):
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            d.text((cx + dx, y + dy), ch, font=f, fill=halo)
        d.text((cx, y), ch, font=f, fill=fill)
        cx += cw + extra


def soft_text(base, items, pal):
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    for x, y, s, f, _c in items:
        sd.text((x, y), s, font=f, fill=pal["halo"])
    shadow = shadow.filter(ImageFilter.GaussianBlur(7))
    out = Image.alpha_composite(base, shadow)
    d = ImageDraw.Draw(out)
    for x, y, s, f, c in items:
        d.text((x, y), s, font=f, fill=c)
    return out, d


def series_mark(base, meta, work):
    pal = palette(region_lum(base, 60, 50, 760, 190))
    out = base.copy()
    d = ImageDraw.Draw(out)
    f1, f2 = font(SANS_B, 38), font(SANS_R, 36)
    line1 = meta["series_line1"]
    line2 = f"{meta['series_line2']} ·{work['index']}/{meta['total']}"
    target = max(text_w(d, line1, f1), text_w(d, line2, f2))
    draw_justified(d, 90, 72, line1, f1, target, pal["main"], pal["halo"])
    draw_justified(d, 90, 128, line2, f2, target, pal["main"], pal["halo"])
    return out


def label_panel(base, x0, y0, w, h):
    pal = palette(region_lum(base, x0, y0, w, h))
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.rounded_rectangle([x0, y0, x0 + w - 1, y0 + h - 1], radius=RADIUS,
                         fill=(255, 255, 255, TINT_ALPHA),
                         outline=(255, 255, 255, 100), width=2)
    return Image.alpha_composite(base, overlay), pal


def render_pair(meta, work):
    idx = work["index"]
    base = Image.open(os.path.join(config.PLAIN_DIR, f"work-{idx:02d}.jpg")).convert("RGBA")
    assert base.size == (W, H), base.size
    d0 = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)

    # ---- Card A: title ZH/EN, date, gold rule, artist ZH+EN ----
    tf, ef = font(SERIF_B, 58), font(SANS_R, 29)
    af, ae, yf = font(SANS_R, 37), font(SANS_R, 28), font(SANS_R, 34)
    artist_w = text_w(d0, work["artist_zh"], af) + 16 + text_w(d0, work["artist_orig"], ae)
    need = max(text_w(d0, work["title_zh"], tf), text_w(d0, work["title_en"], ef), artist_w)
    label_w = int(min(880, max(620, need + PAD * 2)))
    inner = label_w - PAD * 2
    if text_w(d0, work["title_zh"], tf) > inner:
        tf = fit_font(d0, work["title_zh"], SERIF_B, 58, inner)
    title_lines = wrap(d0, work["title_zh"], tf, inner)
    if text_w(d0, work["title_en"], ef) > inner:
        ef = fit_font(d0, work["title_en"], SANS_R, 29, inner, min_size=21)
    en_lines = wrap(d0, work["title_en"], ef, inner)
    ha = 40 + len(title_lines) * 70 + 8 + len(en_lines) * 38 + 10 + 46 + 22 + 4 + 22 + 48 + 40
    x0, ya = W - MARGIN - label_w, H - MARGIN - ha
    ima, pal = label_panel(base, x0, ya, label_w, ha)
    items, rules = [], []
    x, y = x0 + PAD, ya + 40
    for ln in title_lines:
        items.append((x, y, ln, tf, pal["main"])); y += 70
    y += 8
    for ln in en_lines:
        items.append((x, y, ln, ef, pal["sub"])); y += 38
    y += 10
    items.append((x, y, work["date"], yf, pal["main"])); y += 46 + 22
    rules.append((x, y)); y += 26
    items.append((x, y, work["artist_zh"], af, pal["main"]))
    items.append((x + text_w(d0, work["artist_zh"], af) + 16, y + 7, work["artist_orig"], ae, pal["sub"]))
    ima, d = soft_text(ima, items, pal)
    for rx, ry in rules:
        d.line([(rx, ry), (rx + 120, ry)], fill=pal["rule"], width=3)
    ima = series_mark(ima, meta, work)
    out_a = os.path.join(config.OUTPUT_DIR, f"work-{idx:02d}a.jpg")
    ima.convert("RGB").save(out_a, quality=92)

    # ---- Card B: appreciation note + holding institution ----
    label_w = 620
    inner = label_w - PAD * 2
    hf, bf, mf = font(SANS_B, 33), font(SANS_R, 33), font(SANS_R, 30)
    lines = wrap(d0, work["appreciation_short"], bf, inner)
    hb = 40 + 48 + 18 + len(lines) * 50 + 24 + 4 + 20 + 42 + 40
    x0, yb = W - MARGIN - label_w, H - MARGIN - hb
    imb, pal = label_panel(base, x0, yb, label_w, hb)
    items, rules = [], []
    x, y = x0 + PAD, yb + 40
    items.append((x, y, "作品赏析", hf, pal["gold"])); y += 66
    for ln in lines:
        items.append((x, y, ln, bf, pal["main"])); y += 50
    y += 24
    rules.append((x, y)); y += 24
    museum = work.get("museum_zh", "")
    items.append((x0 + label_w - PAD - text_w(d0, museum, mf), y, museum, mf, pal["main"]))
    imb, d = soft_text(imb, items, pal)
    for rx, ry in rules:
        d.line([(rx, ry), (rx + 120, ry)], fill=pal["rule"], width=3)
    imb = series_mark(imb, meta, work)
    out_b = os.path.join(config.OUTPUT_DIR, f"work-{idx:02d}b.jpg")
    imb.convert("RGB").save(out_b, quality=92)
    return out_a, out_b


def main():
    with open(config.WORKS_JSON, encoding="utf-8") as f:
        data = json.load(f)
    meta, works = data["meta"], data["works"]
    playlist = []
    for work in works:
        oa, ob = render_pair(meta, work)
        print(f"{work['index']:02d} {oa} | {ob} | {work['artist_zh']}《{work['title_zh']}》")
        playlist.append({"index": work["index"] * 2 - 1, "work": work["index"],
                         "part": "basic", "title": work["title_zh"],
                         "artist": work["artist_zh"], "file": oa})
        playlist.append({"index": work["index"] * 2, "work": work["index"],
                         "part": "appreciation", "title": work["title_zh"],
                         "artist": work["artist_zh"], "file": ob})
    with open(config.PLAYLIST_FILE, "w", encoding="utf-8") as f:
        json.dump(playlist, f, ensure_ascii=False, indent=2)
    print("playlist:", len(playlist), "entries ->", config.PLAYLIST_FILE)


if __name__ == "__main__":
    main()
