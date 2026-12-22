import time
import ccxt

from analyzer import detect_4h_pullback
from config import (
    CANDLE_LIMIT,
    CHECK_INTERVAL_SECONDS,
    DEFAULT_MARKET_TYPE,
    EMA_FAST,
    EMA_TREND,
    EXCHANGE_ID,
    NTFY_SERVER,
    NTFY_TOKEN,
    NTFY_TOPIC,
    PULLBACK_TOLERANCE,
    RSI_BEAR_MAX,
    RSI_BEAR_MIN,
    RSI_BULL_MAX,
    RSI_BULL_MIN,
    RSI_PERIOD,
    SYMBOLS,
    TIMEFRAME,
)
from notifier import NtfyNotifier


def resolve_symbols(exchange: ccxt.Exchange, desired: list[str]) -> list[str]:
    markets = exchange.load_markets()
    resolved = []
    for sym in desired:
        if sym in markets:
            resolved.append(sym)
            continue
        base_quote = sym.split(":")[0]
        alt = f"{base_quote}:USDT"
        if alt in markets:
            resolved.append(alt)
            continue
        print(f"[Warn] Symbol not found on {EXCHANGE_ID}, skipped: {sym}")
    return resolved


def run() -> None:
    exchange_cls = getattr(ccxt, EXCHANGE_ID)
    exchange = exchange_cls(
        {
            "enableRateLimit": True,
            "options": {"defaultType": DEFAULT_MARKET_TYPE},
        }
    )

    notifier = NtfyNotifier(
        server=NTFY_SERVER,
        topic=NTFY_TOPIC,
        token=NTFY_TOKEN,
    )

    active_symbols = resolve_symbols(exchange, SYMBOLS)
    sent_cache: dict[tuple[str, str], int] = {}
    print(
        f"Started {EXCHANGE_ID} 4H Pullback scanner -> ntfy topic: '{NTFY_TOPIC}' | "
        f"symbols: {len(active_symbols)}"
    )

    while True:
        for symbol in active_symbols:
            try:
                ohlcv = exchange.fetch_ohlcv(symbol, timeframe=TIMEFRAME, limit=CANDLE_LIMIT)
                if not ohlcv or len(ohlcv) < 3:
                    continue

                closed_candle_ts = int(ohlcv[-2][0])

                signal = detect_4h_pullback(
                    symbol=symbol,
                    ohlcv=ohlcv,
                    timeframe=TIMEFRAME,
                    ema_fast=EMA_FAST,
                    ema_trend=EMA_TREND,
                    rsi_period=RSI_PERIOD,
                    rsi_bull_min=RSI_BULL_MIN,
                    rsi_bull_max=RSI_BULL_MAX,
                    rsi_bear_min=RSI_BEAR_MIN,
                    rsi_bear_max=RSI_BEAR_MAX,
                    tolerance=PULLBACK_TOLERANCE,
                )

                if signal is not None:
                    cache_key = (symbol, signal.side)
                    if sent_cache.get(cache_key) != closed_candle_ts:
                        if notifier.send_pullback_alert(signal, closed_candle_ts):
                            sent_cache[cache_key] = closed_candle_ts
                            print(f"[SENT] {symbol} {signal.side} @ {signal.price}")

            except Exception as exc:
                print(f"[Error] {symbol}: {exc}")

        time.sleep(CHECK_INTERVAL_SECONDS)


if __name__ == "__main__":
    run()
