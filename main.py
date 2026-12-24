import json
import os
from pathlib import Path
import time

from analyzer import detect_rsi_extreme, RsiSignal
import config
from config import (
    CANDLE_LIMIT,
    RSI_PERIOD,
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

ADX_PERIOD = getattr(config, "ADX_PERIOD", 14)
TIMEFRAMES = getattr(config, "TIMEFRAMES", [TIMEFRAME])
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

    new_signals: list[RsiSignal] = []
    repeat_signals: list[RsiSignal] = []

    print("Active symbols:", len(SYMBOLS))
    print(f"Timeframes: {TIMEFRAMES} | RSI {RSI_OVERSOLD}/{RSI_OVERBOUGHT} | ADX >= {ADX_MIN}")

    for tf in TIMEFRAMES:
        for sym in SYMBOLS:
            try:
                ohlcv = fetch_klines(sym, interval=tf, limit=CANDLE_LIMIT)
                if not ohlcv or len(ohlcv) < 30:
                    print(f"[Warn] Not enough candles for {sym} [{tf}]")
                    continue

                closed_ts = int(ohlcv[-2][0])
                signal = detect_rsi_extreme(
                    sym,
                    ohlcv,
                    timeframe=tf,
                    rsi_period=RSI_PERIOD,
                    adx_period=ADX_PERIOD,
                    rsi_oversold=RSI_OVERSOLD,
                    rsi_overbought=RSI_OVERBOUGHT,
                    adx_min=ADX_MIN,
                )

                if signal is not None:
                    cache_key = f"{sym}|{tf}|{signal.side}"
                    if sent_cache.get(cache_key) != closed_ts:
                        new_signals.append(signal)
                        if notifier.send_rsi_alert(signal, closed_ts, interval=tf):
                            sent_cache[cache_key] = closed_ts
                            save_cache(sent_cache)
                            print(
                                f"[NEW] {sym} [{tf}] {signal.side} "
                                f"Score={signal.strength_score:.1f} RSI={signal.rsi:.1f} ADX={signal.adx:.1f}"
                            )
                    else:
                        repeat_signals.append(signal)
                        print(f"[REPEAT] {sym} [{tf}] {signal.side} Score={signal.strength_score:.1f}")
            except Exception as exc:
                print(f"[Error] {sym} [{tf}]: {exc}")

            time.sleep(0.05)

    all_ranked = sorted(
        new_signals + repeat_signals,
        key=lambda x: x.strength_score,
        reverse=True,
    )

    if all_ranked:
        top5 = all_ranked[:5]
        divs = [s for s in all_ranked if s.divergence]
        notifier.send_summary(top5, len(repeat_signals), divs)
        print(f"Summary sent | Top5 shown | New: {len(new_signals)} | Repeat: {len(repeat_signals)}")


if __name__ == "__main__":
    run()
    
