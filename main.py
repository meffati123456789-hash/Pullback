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
from bybit_api import fetch_klines

ADX_PERIOD = getattr(config, "ADX_PERIOD", 14)
ATR_PERIOD = getattr(config, "ATR_PERIOD", 14)
SL_ATR_MULT = getattr(config, "SL_ATR_MULT", 1.5)
TP1_ATR_MULT = getattr(config, "TP1_ATR_MULT", 2.0)
TP2_ATR_MULT = getattr(config, "TP2_ATR_MULT", 3.5)
MAX_RSI_ALERTS = getattr(config, "MAX_RSI_ALERTS", 2)
MAX_DIV_ALERTS = getattr(config, "MAX_DIV_ALERTS", 2)
MAX_TOTAL_MESSAGES = getattr(config, "MAX_TOTAL_MESSAGES_PER_RUN", 5)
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
    messages_sent = 0

    print("Exchange: Bybit | Active symbols:", len(SYMBOLS))
    print(f"Timeframes: {TIMEFRAMES} | RSI {RSI_OVERSOLD}/{RSI_OVERBOUGHT} | ADX >= {ADX_MIN}")

    for tf in TIMEFRAMES:
        for sym in SYMBOLS:
            try:
                ohlcv = fetch_klines(sym, interval=tf, limit=CANDLE_LIMIT)
                if not ohlcv or len(ohlcv) < 30:
                    continue

                closed_ts = int(ohlcv[-2][0])
                signal = detect_rsi_extreme(
                    sym,
                    ohlcv,
                    timeframe=tf,
                    rsi_period=RSI_PERIOD,
                    adx_period=ADX_PERIOD,
                    atr_period=ATR_PERIOD,
                    rsi_oversold=RSI_OVERSOLD,
                    rsi_overbought=RSI_OVERBOUGHT,
                    adx_min=ADX_MIN,
                    sl_atr_mult=SL_ATR_MULT,
                    tp1_atr_mult=TP1_ATR_MULT,
                    tp2_atr_mult=TP2_ATR_MULT,
                )

                if signal is not None:
                    cache_key = f"{sym}|{tf}|{signal.side}"
                    if sent_cache.get(cache_key) != closed_ts:
                        new_items.append((signal, closed_ts))
                    else:
                        repeat_count += 1
            except Exception as exc:
                print(f"[Error] {sym} [{tf}]: {exc}")

            time.sleep(0.04)

    new_items.sort(key=lambda item: item[0].strength_score, reverse=True)
    top_rsi_items = new_items[:MAX_RSI_ALERTS]
    top_div_items = [item for item in new_items if item[0].divergence][:MAX_DIV_ALERTS]

    # انتخاب یکتا با سقف سخت‌گیرانه
    selected: list[tuple[str, RsiSignal, int]] = []
    seen_keys: set[str] = set()
    for tag, items in [("TOP_RSI", top_rsi_items), ("TOP_DIV", top_div_items)]:
        for sig, ts in items:
            key = f"{sig.symbol}|{sig.timeframe}|{sig.side}"
            if key not in seen_keys:
                seen_keys.add(key)
                selected.append((tag, sig, ts))

    cache_updated = False
    for tag, sig, ts in selected:
        if messages_sent >= MAX_TOTAL_MESSAGES - 1:
            break
        if notifier.send_rsi_alert(sig, ts, label=tag):
            sent_cache[f"{sig.symbol}|{sig.timeframe}|{sig.side}"] = ts
            cache_updated = True
            messages_sent += 1

    if cache_updated:
        save_cache(sent_cache)

    top_rsi = [sig for _, sig, _ in top_rsi_items]
    top_div = [sig for _, sig, _ in top_div_items]

    if messages_sent < MAX_TOTAL_MESSAGES and (top_rsi or top_div or repeat_count > 0):
        notifier.send_summary(top_rsi, top_div, repeat_count)
        messages_sent += 1

    print(f"Done | Messages sent: {messages_sent}/{MAX_TOTAL_MESSAGES} | Repeat: {repeat_count}")


if __name__ == "__main__":
    run()
    
