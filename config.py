import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")

# Admin Telegram IDlari — vergul bilan ajratilgan
_admin_ids_raw = os.getenv("ADMIN_IDS", "")
ADMIN_IDS: list[int] = [
    int(x.strip()) for x in _admin_ids_raw.split(",") if x.strip().isdigit()
]

DB_PATH: str = os.getenv("DB_PATH", "rubin.db")

SHOP_NAME: str = "RUBIN AUTO PARTS"

# Buyurtma statuslari
ORDER_STATUSES: dict[str, str] = {
    "new":              "🆕 Yangi",
    "processing":       "⚙️ Ishlanmoqda",
    "waiting_customer": "⏳ Mijoz kutilmoqda",
    "reserved":         "📦 Zahirada",
    "completed":        "✅ Bajarildi",
    "cancelled":        "❌ Bekor qilindi",
}

# Broadcast — har xabар orasidagi kutish (soniya)
BROADCAST_DELAY: float = 0.05  # 20 msg/sec