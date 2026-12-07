# Frame TV Museum Series 🖼️

A weekly rotating art exhibition on a Samsung Frame TV, built from museum
open data — with museum-label cards, a silent art-mode-gated upload
pipeline, and a Saturday special screening.

把三星画壁电视变成每周一展的家庭美术馆：从博物馆开放数据取图，渲染美术馆展签式双卡（基本信息卡 + 赏析卡），静默轮换上墙；只在电视处于艺术模式时才传图，绝不打扰看电视的人。

![Sample card A](assets/sample-01a.jpg)
*Monet, Spring (Fruit Trees in Bloom), 1873 — Card A (basic info). Image: The Met Open Access (CC0).*

![Sample card B](assets/sample-05b.jpg)
*Degas, Sulking, c.1870 — Card B (appreciation). Image: The Met Open Access (CC0).*

## How it works / 工作原理

```
Museum open APIs (Met / AIC / Cleveland / Rijksmuseum)
        │  download public-domain images + verified metadata
        ▼
plain/  full-frame 3840×2160 artwork images
        │  src/render_label_cards.py  (Pillow)
        ▼
rendered/  30 label cards (15 works × A/B) + playlist.json
        │  src/rotate.py  (cron, art-mode gated)
        ▼
Samsung Frame TV  ←  src/frame_client.py (samsungframetv Art API)
```

- **Silent by design**: before every upload the pipeline checks Art Mode.
  TV in use or off → skip silently; never wake, never switch. The
  rotation index advances only after a card is actually shown, so no
  work is ever skipped.
- **Museum-label layout**: top-left two-line series mark; bottom-right
  vertical label panel (~3% tint, no blur) whose text color adapts to
  the luminance beneath it, with a soft halo for readability over paint.
- **Rhythm**: weekdays one card per 20 minutes (40 min per work, 3 works
  a day); Saturday 14:00 a one-card-per-minute special screening of the
  whole week.
- **Between weeks**: `src/info_band.py` renders a favorite artwork with a
  live bottom band (date, weather, sunrise, upcoming events) from
  Open-Meteo data refreshed daily by `src/refresh_context.py`.

## Quick start / 快速开始

```bash
pip install -r requirements.txt
cp config.example.py config.py      # set TV_HOST, city, font dir
python3 src/frame_client.py pair    # one-time: press Allow on the TV
# put plain 3840x2160 images in plain/ as work-01.jpg ... work-15.jpg
python3 src/render_label_cards.py   # renders cards + playlist.json
python3 src/rotate.py               # one gated rotation step
# cron: 5,25,45 * * * * python3 src/rotate.py
```

## Layout notes / 版式说明

- Card A: title (ZH) / title (EN) / date / gold rule / artist (ZH + EN on one line)
- Card B: 「作品赏析」 + short curatorial note + holding institution, right-aligned
- Panel width adapts to content (620–880 px); long titles shrink to fit
- Series mark lines are justified to a common width, no backdrop

## Data & licensing / 数据与授权

Artwork images come from museum open-access programs (The Met Open
Access CC0, Art Institute of Chicago, Cleveland Museum of Art,
Rijksmuseum; occasional Wikimedia Commons public-domain files). Metadata
(titles, dates, media) is verified against each museum's API record.
Sample cards in `assets/` show Met CC0 images. This repository's code is
MIT-licensed; artwork images remain under their respective open licenses.

## Repository layout

```
src/render_label_cards.py   label-card renderer (Pillow)
src/frame_client.py         TV art-channel client (art-mode gate, -7 retry)
src/rotate.py               timed rotation with state file
src/info_band.py            info-band renderer (weather/date band)
src/refresh_context.py      daily Open-Meteo context refresh
config.example.py           all parameters (TV IP, city, paths)
examples/                   Week 1 works JSON (15 Impressionist works)
assets/                     sample cards
```

## Credits

Built by [Bin Ruan](https://github.com/ruanbin2011-2026) as part of a
personal research system on generative AI, visual culture, and cultural
memory. Week 1: "Impressionists Revisited" (Met). Week 2: "Baroque —
Caravaggio and His Age" in production.
