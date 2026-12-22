import os

# تنظیمات ntfy (فقط تاپیک Pullback - بدون تلگرام)
NTFY_SERVER = os.getenv("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
NTFY_TOPIC = os.getenv("NTFY_TOPIC", "Pullback")
NTFY_TOKEN = os.getenv("NTFY_TOKEN", "")  # در صورت خصوصی بودن تاپیک

# تنظیمات تحلیل ۴ ساعته
TIMEFRAME = "4h"
CANDLE_LIMIT = 150
CHECK_INTERVAL_SECONDS = 300  # هر ۵ دقیقه

SYMBOLS = [
    "BTC/USDT",
    "ETH/USDT",
    "SOL/USDT",
    "DOGE/USDT",
    "XRP/USDT",
    "GRAM/USDT",
    "ADA/USDT",
    "SUI/USDT",
    "1000SHIB/USDT",
    "LTC/USDT",
]


EMA_FAST = 20
EMA_TREND = 50
RSI_PERIOD = 14
RSI_BULL_MIN = 38.0
RSI_BULL_MAX = 52.0
RSI_BEAR_MIN = 48.0
RSI_BEAR_MAX = 62.0
PULLBACK_TOLERANCE = 0.012
