import time
import ccxt

from analyzer import detect_4h_pullback
from config import (
    BOT_TOKEN,
    CANDLE_LIMIT,
    CHAT_ID,
    CHECK_INTERVAL_SECONDS,
    EMA_FAST,
    EMA_TREND,
    PULLBACK_TOLERANCE,
    RSI_BEAR_MAX,
    RSI_BEAR_MIN,
    RSI_BULL_MAX,
    RSI_BULL_MIN,
    RSI_PERIOD,
    SYMBOLS,
    TIMEFRAME,
    TOPIC_NAME,
    TOPIC_THREAD_ID,
)
from notifier import TelegramTopicNotifier


def run() -> None:
    exchange = ccxt.binance({"enableRateLimit": True})
    notifier = TelegramTopicNotifier(
        bot_token=BOT_TOKEN,
        chat_id=CHAT_ID,
        topic_name=TOPIC_NAME,
        thread_id=TOPIC_THREAD_ID,
    )

    # کلید: (symbol, side) -> آخرین timestamp کندل ارسال‌شده
    sent_cache: dict[tuple[str, str], int] = {}

    print(f"Started 4H Pullback scanner -> Topic: {TOPIC_NAME} (thread_id={TOPIC_THREAD_ID})")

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
                        ok = notifier.send_pullback_alert(signal, closed_candle_ts)
                        if ok:
                            sent_cache[cache_key] = closed_candle_ts
                            print(f"[SENT] {symbol} {signal.side} @ {signal.price}")

            except Exception as exc:
                print(f"[Error] {symbol}: {exc}")

        time.sleep(CHECK_INTERVAL_SECONDS)


if __name__ == "__main__":
    run()
    
