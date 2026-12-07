# Copy to config.py and fill in your own values. Never commit config.py.
import os

# --- Samsung Frame TV (LAN) ---
TV_HOST = os.environ.get("FRAME_TV_HOST", "192.168.1.100")  # your TV's LAN IP
TV_PORT = 8001
TOKEN_FILE = "token.txt"  # pairing token, created by `frame_client.py pair`

# --- Rendering ---
CANVAS_W, CANVAS_H = 3840, 2160          # 4K Frame TV
FONT_DIR = os.environ.get("FRAME_FONT_DIR", "/usr/share/fonts/opentype/noto")
FONT_INDEX_SC = 2                        # Noto CJK TTC index for Simplified Chinese

# --- Weather / info band (Open-Meteo, no API key needed) ---
CITY_NAME = "Beijing"                    # display name (example)
LATITUDE, LONGITUDE = 39.90, 116.40      # example coordinates — set your city
TIMEZONE = "Asia/Shanghai"

# --- Paths (relative to this repo / your deployment dir) ---
WORKS_JSON = "examples/week1-impressionists.json"
PLAIN_DIR = "plain"        # input: plain 3840x2160 artwork images (work-XX.jpg)
OUTPUT_DIR = "rendered"    # output: label cards
PLAYLIST_FILE = "playlist.json"
STATE_FILE = "state-rotation.json"
CONTEXT_FILE = "context.json"
