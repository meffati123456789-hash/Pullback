import os

# تنظیمات ntfy (فقط تاپیک Pullback)
NTFY_SERVER = os.getenv("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
NTFY_TOPIC = os.getenv("NTFY_TOPIC", "Pullback")
NTFY_TOKEN = os.getenv("NTFY_TOKEN", "")

# تنظیمات صرافی و تایم‌فریم
EXCHANGE_ID = "toobit"
DEFAULT_MARKET_TYPE = "swap"
TIMEFRAME = "4h"
CANDLE_LIMIT = 150
CHECK_INTERVAL_SECONDS = 300

# جفت‌ارزهای فیوچرز کوپن[span_0](start_span)[span_0](end_span)
SYMBOLS = [
    "BTC/USDT:USDT",
    "ETH/USDT:USDT",
    "SOL/USDT:USDT",
    "DOGE/USDT:USDT",
    "XRP/USDT:USDT",
    "TON/USDT:USDT",
    "ADA/USDT:USDT",
    "SUI/USDT:USDT",
    "1000SHIB/USDT:USDT",
    "LTC/USDT:USDT",
]


# پارامترهای استراتژی پولبک
EMA_FAST = 20
EMA_TREND = 50
RSI_PERIOD = 14
RSI_BULL_MIN = 38.0
RSI_BULL_MAX = 52.0
RSI_BEAR_MIN = 48.0
RSI_BEAR_MAX = 62.0
PULLBACK_TOLERANCE = 0.012
