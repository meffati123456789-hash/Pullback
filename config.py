import os

# نام تاپیک هدف و شناسه thread آن در گروه Forum
TOPIC_NAME = "pullback"
TOPIC_THREAD_ID = int(os.getenv("PULLBACK_THREAD_ID", "0"))  # مقدار واقعی thread_id تاپیک pullback

# تنظیمات تحلیل ۴ ساعته
TIMEFRAME = "4h"
CANDLE_LIMIT = 150
CHECK_INTERVAL_SECONDS = 300  # هر ۵ دقیقه بررسی کند

# لیست نمادها (قابل تغییر)
SYMBOLS = [
    "BTC/USDT",
    "ETH/USDT",
    "SOL/USDT",
    "BNB/USDT",
    "XRP/USDT",
    "LTC/USDT",
]

# پارامترهای پولبک
EMA_FAST = 20
EMA_TREND = 50
RSI_PERIOD = 14
RSI_BULL_MIN = 38.0
RSI_BULL_MAX = 52.0
RSI_BEAR_MIN = 48.0
RSI_BEAR_MAX = 62.0
PULLBACK_TOLERANCE = 0.012  # 1.2% نزدیکی به EMA20/50
