#!/usr/bin/env python3
"""Refresh context.json daily: date, weekday, weather, event countdowns.

Weather source: Open-Meteo free APIs (forecast + air quality), no key.
On failure the file is left untouched and the script exits 1, so the
pipeline keeps running on yesterday's context instead of breaking.
Run once a day from cron, e.g. 06:00.
"""
import json
import logging
import os
import sys
import time
import urllib.request
from datetime import date, datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("refresh_context")

FORECAST_URL = (
    "https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s"
    "&daily=temperature_2m_max,temperature_2m_min,sunrise,sunset,weathercode"
    "&hourly=temperature_2m&timezone=%s" % (config.LATITUDE, config.LONGITUDE, config.TIMEZONE)
)
AIR_URL = (
    "https://air-quality-api.open-meteo.com/v1/air-quality?latitude=%s&longitude=%s"
    "&hourly=pm2_5,us_aqi&timezone=%s" % (config.LATITUDE, config.LONGITUDE, config.TIMEZONE)
)
WEEKDAY_ZH = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
WEATHER_ZH = {
    0: "晴", 1: "晴间多云", 2: "多云", 3: "阴", 45: "雾", 48: "雾",
    51: "毛毛雨", 53: "毛毛雨", 55: "毛毛雨", 56: "冻毛毛雨", 57: "冻毛毛雨",
    61: "雨", 63: "雨", 65: "雨", 66: "冻雨", 67: "冻雨",
    71: "雪", 73: "雪", 75: "雪", 77: "雪粒",
    80: "阵雨", 81: "阵雨", 82: "阵雨", 85: "阵雪", 86: "阵雪",
    95: "雷阵雨", 96: "雷阵雨伴冰雹", 99: "雷阵雨伴冰雹",
}


def fetch_json(url, timeout=30, retries=3):
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "frame-tv-museum/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except Exception as e:
            last = e
            if i < retries - 1:
                time.sleep(10 * (i + 1))
    raise last


def aqi_note(us_aqi, pm25):
    if us_aqi is None:
        return ""
    level = ("空气优" if us_aqi <= 50 else "空气良" if us_aqi <= 100 else
             "敏感人群注意" if us_aqi <= 150 else "不健康" if us_aqi <= 200 else
             "非常不健康" if us_aqi <= 300 else "危害健康")
    pm = ("PM2.5 %.1fμg/m³，" % pm25) if pm25 is not None else ""
    return "%s%s（US AQI）" % (pm, level)


def main():
    today = date.today()
    try:
        fc = fetch_json(FORECAST_URL)
        aq = fetch_json(AIR_URL)
    except Exception as e:
        log.error("refresh failed: cannot fetch Open-Meteo: %s", e)
        return 1
    try:
        daily = fc["daily"]
        code = daily["weathercode"][0]
        high_c = round(daily["temperature_2m_max"][0])
        low_c = round(daily["temperature_2m_min"][0])
        sunrise, sunset = daily["sunrise"][0][-5:], daily["sunset"][0][-5:]
        today_s = today.isoformat()
        hmap = {t[11:13]: v for t, v in zip(fc["hourly"]["time"], fc["hourly"]["temperature_2m"])
                if t.startswith(today_s)}
        hourly = {k: (round(hmap[h]) if h in hmap else None)
                  for k, h in (("07:30", "07"), ("12:00", "12"), ("19:00", "19"))}
        us_aqi = pm25 = None
        for t, a, p in zip(aq["hourly"]["time"], aq["hourly"].get("us_aqi", []),
                           aq["hourly"].get("pm2_5", [])):
            if t.startswith(today_s) and t[11:13] == "12":
                us_aqi, pm25 = a, p
                break
        us_aqi = round(us_aqi) if us_aqi is not None else None
    except (KeyError, IndexError, TypeError, ValueError) as e:
        log.error("refresh failed: unexpected Open-Meteo response shape: %s", e)
        return 1

    with open(config.CONTEXT_FILE, encoding="utf-8") as f:
        ctx = json.load(f)
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")
    ctx["city"] = config.CITY_NAME
    ctx["date"] = today.isoformat()
    ctx["weekday"] = WEEKDAY_ZH[today.weekday()]
    ctx["weather"] = {
        "aqi": us_aqi, "aqi_note": aqi_note(us_aqi, pm25),
        "condition": WEATHER_ZH.get(code, "多云"), "high_c": high_c,
        "hourly": hourly, "low_c": low_c,
        "source": "Open-Meteo forecast + air quality, fetched %s" % now_s,
        "sunrise": sunrise, "sunset": sunset,
    }
    for ev in ctx.get("events", []):
        try:
            d = datetime.strptime(ev["date"], "%Y-%m-%d").date()
        except (KeyError, ValueError):
            continue
        if ev.get("kind") == "daily":
            ev["date"] = today.isoformat()
            d = today
        ev["days_away"] = (d - today).days
        ev["weekday"] = WEEKDAY_ZH[d.weekday()]
    tmp = config.CONTEXT_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(ctx, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, config.CONTEXT_FILE)
    log.info("refreshed context for %s: %s %d/%d°C aqi=%s",
             today.isoformat(), ctx["weather"]["condition"], low_c, high_c, us_aqi)
    return 0


if __name__ == "__main__":
    sys.exit(main())
