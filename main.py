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

    new_items: list[tuple[RsiSignal, int]] = []
    repeat_count = 0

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
                        new_items.append((signal, closed_ts))
                    else:
                        repeat_count += 1
            except Exception as exc:
                print(f"[Error] {sym} [{tf}]: {exc}")

            time.sleep(0.05)

    # انتخاب ۲ سیگنال RSI قدرتمند و ۲ واگرایی قدرتمند از بین سیگنال‌های جدید
    new_items.sort(key=lambda item: item[0].strength_score, reverse=True)
    top_rsi_items = new_items[:2]

    div_items = [item for item in new_items if item[0].divergence]
    top_div_items = div_items[:2]

    # یکتا کردن برای جلوگیری از ارسال تکراری در یک اجرا
    selected_map: dict[str, tuple[RsiSignal, int]] = {}
    for sig, ts in top_rsi_items + top_div_items:
        key = f"{sig.symbol}|{sig.timeframe}|{sig.side}"
        selected_map[key] = (sig, ts)

    sent_any = False
    for key, (sig, ts) in selected_map.items():
        if notifier.send_rsi_alert(sig, ts, interval=sig.timeframe):
            sent_cache[key] = ts
            sent_any = True
            print(
                f"[SENT] {sig.symbol} [{sig.timeframe}] {sig.side} "
                f"Score={sig.strength_score:.1f} RSI={sig.rsi:.1f} ADX={sig.adx:.1f} {sig.divergence}"
            )

    if sent_any:
        save_cache(sent_cache)

    top_rsi = [sig for sig, _ in top_rsi_items]
    top_div = [sig for sig, _ in top_div_items]

    if top_rsi or top_div or repeat_count > 0:
        notifier.send_summary(top_rsi, top_div, repeat_count)
        print(f"Summary sent | TopRSI:{len(top_rsi)} | TopDiv:{len(top_div)} | Repeat:{repeat_count}")


if __name__ == "__main__":
    run()
    
