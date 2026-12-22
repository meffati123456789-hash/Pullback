import time

from analyzer import calculate_indicators
from candlesticks import detect_candlestick_patterns
from data_fetcher import fetch_klines
from data_quality import check_data_quality
from market_structure import detect_market_structure
from notify import send_notification
from signal_generator import generate_trading_signal

COUPON_SYMBOLS = [
    "BTC-SWAP-USDT",
    "ETH-SWAP-USDT",
    "SOL-SWAP-USDT",
    "DOGE-SWAP-USDT",
    "XRP-SWAP-USDT",
    "GRAM-SWAP-USDT",
    "ADA-SWAP-USDT",
    "SUI-SWAP-USDT",
    "1000SHIB-SWAP-USDT",
    "LTC-SWAP-USDT",
]

MIN_SCORE = 75.0
MAX_ALERTS = 3


def analyze_symbol(symbol: str, interval: str = "1h", limit: int = 300):
    df = fetch_klines(symbol=symbol, interval=interval, limit=limit)
    quality = check_data_quality(df)
    if quality["status"] == "ERROR":
        return None, f"{symbol}: data quality ERROR"

    analyzed, latest = calculate_indicators(df)
    valid = analyzed.dropna(subset=["analysis_close"])
    if len(valid) < 50:
        return None, f"{symbol}: not enough valid rows"

    structure = detect_market_structure(valid.tail(200).reset_index(drop=True))
    patterns = detect_candlestick_patterns(valid.tail(200).reset_index(drop=True))
    signal = generate_trading_signal(
        latest=latest.to_dict(),
        structure=structure,
        patterns=patterns,
        quality=quality,
    )

    return {
        "symbol": symbol,
        "interval": interval,
        "data_source": "Toobit",
        "last_candle_time_utc": str(latest["timestamp"]),
        "signal": signal,
    }, None


def main():
    interval = "1h"
    limit = 300
    candidates = []
    errors = []

    for symbol in COUPON_SYMBOLS:
        try:
            report, err = analyze_symbol(symbol=symbol, interval=interval, limit=limit)
            if err:
                errors.append(err)
                continue

            signal = report["signal"]
            direction = signal.get("direction")
            score = float(signal.get("score") or 0.0)
            print(f"{symbol} | {direction} | score={score}")

            if direction in ("LONG", "SHORT") and score >= MIN_SCORE:
                candidates.append(report)
        except Exception as exc:
            errors.append(f"{symbol}: {type(exc).__name__}: {exc}")
        time.sleep(0.15)

    candidates.sort(key=lambda r: float(r["signal"].get("score") or 0.0), reverse=True)

    sent_count = 0
    for report in candidates[:MAX_ALERTS]:
        status = send_notification(report)
        print(f"NOTIFY ({report['symbol']}): {status}")
        sent_count += 1

    if errors:
        print(f"Errors ({len(errors)}): " + " ; ".join(errors))
    print(f"Done. Alerts sent: {sent_count}/{len(candidates)}")


if __name__ == "__main__":
    main()
    
