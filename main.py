import json
import os
from pathlib import Path
import time

from analyzer import detect_rsi_extreme, RsiSignal
from config import (
    CANDLE_LIMIT,
    RSI_PERIOD,
    ADX_PERIOD,
    RSI_OVERSOLD,
    RSI_OVERBOUGHT,
    ADX_MIN,
    NTFY_SERVER,
    NTFY_TOPIC,
    SYMBOLS,
    TIMEFRAME,
)
from notifier import NtfyNotifier
from toobit_api import fetch_klines

CACHE_PATH = Path("sent_cache.json")


def load_cache() -> dict[str, int]:
    if not CACHE_PATH.exists():
        return {}
    try:
        data = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_cache(cache: dict[str, int]) -> None:
    CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")


def run() -> None:
    token = os.getenv("NTFY_TOKEN", "")
    topic = os.getenv("NTFY_TOPIC", NTFY_TOPIC)
    notifier = NtfyNotifier(NTFY_SERVER, topic, token)
    sent_cache = load_cache()

    all_signals: list[RsiSignal] = []

    print("Active symbols:", len(SYMBOLS))
    print(f"Timeframe: {TIMEFRAME} | RSI {RSI_OVERSOLD}/{RSI_OVERBOUGHT} | ADX >= {ADX_MIN}")

    for sym in SYMBOLS:
        try:
            ohlcv = fetch_klines(sym, interval=TIMEFRAME, limit=CANDLE_LIMIT)
            if not ohlcv or len(ohlcv) < 30:
                print(f"[Warn] Not enough candles for {sym}")
                continue

            closed_ts = int(ohlcv[-2][0])
            signal = detect_rsi_extreme(
                sym,
                ohlcv,
                timeframe=TIMEFRAME,
                rsi_period=RSI_PERIOD,
                adx_period=ADX_PERIOD,
                rsi_oversold=RSI_OVERSOLD,
                rsi_overbought=RSI_OVERBOUGHT,
                adx_min=ADX_MIN,
            )

            if signal is not None:
                all_signals.append(signal)
                cache_key = f"{sym}|{signal.side}"
                if sent_cache.get(cache_key) != closed_ts:
                    if notifier.send_rsi_alert(signal, closed_ts, interval=TIMEFRAME):
                        sent_cache[cache_key] = closed_ts
                        save_cache(sent_cache)
                        print(f"[SENT] {sym} {signal.side} RSI={signal.rsi:.1f} ADX={signal.adx:.1f}")
        except Exception as exc:
            print(f"[Error] {sym}: {exc}")

        time.sleep(0.15)

    if all_signals:
        all_signals.sort(key=lambda x: abs(x.rsi - 50), reverse=True)
        top5 = all_signals[:5]
        divs = [s for s in all_signals if s.divergence]
        notifier.send_summary(top5, divs)
        print(f"Summary sent | Total signals: {len(all_signals)} | Top5 + Divs")


if __name__ == "__main__":
    run()
    
