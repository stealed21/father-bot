import os
from dotenv import load_dotenv

load_dotenv()

FATHER_BOT_TOKEN: str = os.getenv("FATHER_BOT_TOKEN", "")
SUPER_ADMIN_IDS: list[int] = [
    int(x.strip()) for x in os.getenv("SUPER_ADMIN_IDS", "").split(",") if x.strip()
]

PYROGRAM_API_ID: int = int(os.getenv("PYROGRAM_API_ID", "0"))
PYROGRAM_API_HASH: str = os.getenv("PYROGRAM_API_HASH", "")
PYROGRAM_SESSION: str = os.getenv("PYROGRAM_SESSION", "")

BASE_DIR: str = os.path.dirname(os.path.abspath(__file__))
DATA_DIR: str = os.getenv("DATA_DIR", os.path.join(BASE_DIR, "data"))
CLONES_DIR: str = os.path.join(DATA_DIR, "clones")
FATHER_DB_PATH: str = os.path.join(DATA_DIR, "father.db")

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(CLONES_DIR, exist_ok=True)

# Drip content delivery interval (hours)
DRIP_INTERVAL_HOURS: int = 3

# Abandoned-cart nudge window (minutes)
ABANDONED_CART_MINUTES: int = 30

# Demo-click nudge window (minutes)
DEMO_NUDGE_MINUTES: int = 10

# Daily digest hour (24h, server local time)
DAILY_DIGEST_HOUR: int = 9
