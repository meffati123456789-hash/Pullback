from dataclasses import dataclass
import numpy as np
import pandas as pd


@dataclass
class PullbackSignal:
    symbol: str
    timeframe: str
    side: str          # "LONG" یا "SHORT"
    price: float
    ema20: float
    ema50: float
    rsi: float
    reason: str


def compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return rsi.fillna(50.0)


def detect_4h_pullback(
    symbol: str,
    ohlcv: list,
    timeframe: str = "4h",
    ema_fast: int = 20,
    ema_trend: int = 50,
    rsi_period: int = 14,
    rsi_bull_min: float = 38.0,
    rsi_bull_max: float = 52.0,
    rsi_bear_min: float = 48.0,
    rsi_bear_max: float = 62.0,
    tolerance: float = 0.012,
) -> PullbackSignal | None:
    if not ohlcv or len(ohlcv) < ema_trend + 5:
        return None

    df = pd.DataFrame(
        ohlcv, columns=["timestamp", "open", "high", "low", "close", "volume"]
    )
    # فقط کندل‌های تثبیت‌شده
    df = df.iloc[:-1].copy()
    if len(df) < ema_trend + 3:
        return None

    df["ema_fast"] = df["close"].ewm(span=ema_fast, adjust=False).mean()
    df["ema_trend"] = df["close"].ewm(span=ema_trend, adjust=False).mean()
    df["rsi"] = compute_rsi(df["close"], period=rsi_period)

    prev = df.iloc[-2]
    curr = df.iloc[-1]

    price = float(curr["close"])
    ema20 = float(curr["ema_fast"])
    ema50 = float(curr["ema_trend"])
    rsi = float(curr["rsi"])

    # پولبک صعودی (LONG)
    uptrend = ema20 > ema50 and price > ema50
    touched_zone_bull = (
        float(curr["low"]) <= ema20 * (1 + tolerance)
        and float(curr["low"]) >= ema50 * (1 - tolerance)
    )
    bull_rejection = float(curr["close"]) > float(curr["open"]) and price >= ema20 * 0.995
    rsi_bull_ok = rsi_bull_min <= rsi <= rsi_bull_max

    if uptrend and touched_zone_bull and bull_rejection and rsi_bull_ok:
        return PullbackSignal(
            symbol=symbol,
            timeframe=timeframe,
            side="LONG",
            price=price,
            ema20=ema20,
            ema50=ema50,
            rsi=rsi,
            reason="روند صعودی + اصلاح به محدوده EMA20/50 + کندل تایید برگشت",
        )

    # پولبک نزولی (SHORT)
    downtrend = ema20 < ema50 and price < ema50
    touched_zone_bear = (
        float(curr["high"]) >= ema20 * (1 - tolerance)
        and float(curr["high"]) <= ema50 * (1 + tolerance)
    )
    bear_rejection = float(curr["close"]) < float(curr["open"]) and price <= ema20 * 1.005
    rsi_bear_ok = rsi_bear_min <= rsi <= rsi_bear_max

    if downtrend and touched_zone_bear and bear_rejection and rsi_bear_ok:
        return PullbackSignal(
            symbol=symbol,
            timeframe=timeframe,
            side="SHORT",
            price=price,
            ema20=ema20,
            ema50=ema50,
            rsi=rsi,
            reason="روند نزولی + اصلاح به محدوده EMA20/50 + کندل تایید برگشت",
        )

    # تایید خروج در کندل بعد از پولبک
    if (
        float(prev["low"]) <= float(prev["ema_fast"]) * (1 + tolerance)
        and uptrend
        and bull_rejection
        and rsi_bull_ok
    ):
        return PullbackSignal(
            symbol=symbol,
            timeframe=timeframe,
            side="LONG",
            price=price,
            ema20=ema20,
            ema50=ema50,
            rsi=rsi,
            reason="تایید خروج از پولبک صعودی روی 4H",
        )

    if (
        float(prev["high"]) >= float(prev["ema_fast"]) * (1 - tolerance)
        and downtrend
        and bear_rejection
        and rsi_bear_ok
    ):
        return PullbackSignal(
            symbol=symbol,
            timeframe=timeframe,
            side="SHORT",
            price=price,
            ema20=ema20,
            ema50=ema50,
            rsi=rsi,
            reason="تایید خروج از پولبک نزولی روی 4H",
        )

    return None
    
