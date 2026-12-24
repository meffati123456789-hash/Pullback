import requests
from config import BYBIT_BASE_URL, BYBIT_CATEGORY, BYBIT_KLINE_PATH

_SESSION = requests.Session()

_TF_MAP = {
    "1m": "1",
    "3m": "3",
    "5m": "5",
    "15m": "15",
    "30m": "30",
    "1h": "60",
    "2h": "120",
    "4h": "240",
    "6h": "360",
    "12h": "720",
    "1d": "D",
}


def to_bybit_symbol(sym: str) -> str:
    base_quote = sym.split(":")[0]
    base, quote = base_quote.split("/")
    return f"{base}{quote}".upper()


def to_bybit_interval(interval: str) -> str:
    return _TF_MAP.get(interval.lower(), interval)


def fetch_klines(sym: str, interval: str = "4h", limit: int = 120) -> list[list[float]]:
    symbol = to_bybit_symbol(sym)
    bybit_tf = to_bybit_interval(interval)

    resp = _SESSION.get(
        f"{BYBIT_BASE_URL}{BYBIT_KLINE_PATH}",
        params={
            "category": BYBIT_CATEGORY,
            "symbol": symbol,
            "interval": bybit_tf,
            "limit": min(max(limit, 1), 1000),
        },
        timeout=20,
    )
    resp.raise_for_status()
    payload = resp.json()

    if payload.get("retCode") != 0:
        raise RuntimeError(f"Bybit API error for {symbol}: {payload.get('retMsg')}")

    rows = (payload.get("result") or {}).get("list") or []
    if not rows:
        return []

    candles: list[list[float]] = []
    for r in rows:
        # Bybit v5 format: [startTime, openPrice, highPrice, lowPrice, closePrice, volume, turnover]
        candles.append([
            int(r[0]),
            float(r[1]),
            float(r[2]),
            float(r[3]),
            float(r[4]),
            float(r[5]),
        ])

    candles.sort(key=lambda x: x[0])
    return candles
