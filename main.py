import time
import ccxt

from analyzer import detect_4h_pullback
from config import (
    CANDLE_LIMIT,
    CHECK_INTERVAL_SECONDS,
    EMA_FAST,
    EMA_TREND,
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


def run() -> None:
    exchange = ccxt.binance({"enableRateLimit": True})
    notifier = NtfyNotifier(
        server=NTFY_SERVER,
        topic=NTFY_TOPIC,
        token=NTFY_TOKEN,
    )

    sent_cache: dict[tuple[str, str], int] = {}
    print(f"Started 4H Pullback scanner -> ntfy topic: '{NTFY_TOPIC}'")

    while True:
        for symbol in SYMBOLS:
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
    
