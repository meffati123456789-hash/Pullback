def generate_trading_signal(latest, structure, patterns, quality):
    close = latest.get("analysis_close")
    ema21 = latest.get("EMA_21")
    ema50 = latest.get("EMA_50")
    ema200 = latest.get("EMA_200")
    rsi = latest.get("RSI_14")
    adx = latest.get("ADX_14")
    atr = latest.get("ATR_14")
    vol = latest.get("Volume")
    vol_ma = latest.get("VOLUME_MA20")

    def _none(reason):
        return {
            "direction": "NONE",
            "score": 0.0,
            "entry": None,
            "stop_loss": None,
            "targets": [],
            "trend_strength": 0,
            "analysis_quality": 0 if (quality or {}).get("status") == "ERROR" else 70,
            "reasons": [reason],
        }

    if not all(v is not None and v == v for v in (close, ema21, ema50, ema200, atr)):
        return _none("Missing indicators")
    if float(atr) <= 0 or float(close) <= 0:
        return _none("Invalid ATR/Close")
    if (quality or {}).get("status") == "ERROR":
        return _none("Data quality ERROR")

    close = float(close)
    ema21 = float(ema21)
    ema50 = float(ema50)
    ema200 = float(ema200)
    atr = float(atr)
    rsi = float(rsi) if rsi is not None and rsi == rsi else 50.0
    adx = float(adx) if adx is not None and adx == adx else 0.0

    vol_ok = True
    if vol is not None and vol_ma is not None and vol_ma == vol_ma and float(vol_ma) > 0:
        vol_ok = float(vol) >= float(vol_ma) * 0.8

    overall = (structure or {}).get("overall", "")
    recent_patterns = {(p.get("pattern") or "") for p in (patterns or [])[-3:]}

    pullback_band = atr * 0.65
    near_ema21 = abs(close - ema21) <= pullback_band

    # LONG Pullback
    long_trend = (ema50 > ema200) and (close > ema200) and (adx >= 20)
    long_pullback = near_ema21 and (38 <= rsi <= 62)
    long_confirm = (
        ("Bullish Engulfing candidate" in recent_patterns)
        or ("Hammer candidate" in recent_patterns)
        or ("Rising swing structure" in overall)
    )

    # SHORT Pullback
    short_trend = (ema50 < ema200) and (close < ema200) and (adx >= 20)
    short_pullback = near_ema21 and (38 <= rsi <= 62)
    short_confirm = (
        ("Bearish Engulfing candidate" in recent_patterns)
        or ("Shooting Star candidate" in recent_patterns)
        or ("Falling swing structure" in overall)
    )

    reasons = []
    direction = "NONE"
    score = 0.0

    if long_trend and long_pullback and long_confirm and vol_ok:
        direction = "LONG"
        sl = close - atr * 1.2
        tp1 = close + atr * 1.8
        tp2 = close + atr * 2.6
        score = min(100.0, 60.0 + min(adx, 40.0) * 0.6 + (15.0 if "Bullish Engulfing candidate" in recent_patterns else 8.0))
        reasons = [
            f"EMA50>EMA200 & ADX={adx:.1f}",
            f"Pullback near EMA21 (RSI={rsi:.1f})",
            f"Structure: {overall}",
        ]
    elif short_trend and short_pullback and short_confirm and vol_ok:
        direction = "SHORT"
        sl = close + atr * 1.2
        tp1 = close - atr * 1.8
        tp2 = close - atr * 2.6
        score = min(100.0, 60.0 + min(adx, 40.0) * 0.6 + (15.0 if "Bearish Engulfing candidate" in recent_patterns else 8.0))
        reasons = [
            f"EMA50<EMA200 & ADX={adx:.1f}",
            f"Pullback near EMA21 (RSI={rsi:.1f})",
            f"Structure: {overall}",
        ]
    else:
        return _none("No valid pullback setup")

    trend_strength = int(min(100, max(0, round(adx * 2))))
    analysis_quality = 90 if (quality or {}).get("status") == "OK" else 75

    return {
        "direction": direction,
        "score": round(score, 2),
        "entry": round(close, 6),
        "stop_loss": round(sl, 6),
        "targets": [round(tp1, 6), round(tp2, 6)],
        "trend_strength": trend_strength,
        "analysis_quality": analysis_quality,
        "reasons": reasons,
    }
