# main.py
import os
import time

from analyzer import detect_4h_pullback
from config import (
    CANDLE_LIMIT,
    EMA_FAST,
    EMA_TREND,
    NTFY_SERVER,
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
from toobit_api import fetch_klines


def run() -> None:
    token = os.getenv("NTFY_TOKEN", "")
    topic = os.getenv("NTFY_TOPIC", NTFY_TOPIC)
    notifier = NtfyNotifier(NTFY_SERVER, topic, token)
    sent_cache: dict[tuple[str, str], int] = {}

    print("Active symbols:", SYMBOLS)

    for sym in SYMBOLS:
        try:
            ohlcv = fetch_klines(sym, interval=TIMEFRAME, limit=CANDLE_LIMIT)
            if not ohlcv or len(ohlcv) < 3:
                print(f"[Warn] Not enough candles for {sym}")
                continue

            closed_ts = int(ohlcv[-2][0])
            signal = detect_4h_pullback(
                sym,
                ohlcv,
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

            if signal is not None and sent_cache.get((sym, signal.side)) != closed_ts:
                if notifier.send_pullback_alert(signal, closed_ts, interval=TIMEFRAME):
                    sent_cache[(sym, signal.side)] = closed_ts
                    print(f"[SENT] {sym} {signal.side} @ {signal.price}")
        except Exception as exc:
            print(f"[Error] {sym}: {exc}")

        time.sleep(0.15)


if __name__ == "__main__":
    run()
    
