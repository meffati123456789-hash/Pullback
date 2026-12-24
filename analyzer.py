from dataclasses import dataclass
import numpy as np
import pandas as pd


@dataclass
class RsiSignal:
    symbol: str
    timeframe: str
    side: str
    price: float
    rsi: float
    adx: float
    divergence: str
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


def compute_adx(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    plus_dm = high.diff()
    minus_dm = low.diff() * -1
    plus_dm = plus_dm.where((plus_dm > minus_dm) & (plus_dm > 0), 0.0)
    minus_dm = minus_dm.where((minus_dm > plus_dm) & (minus_dm > 0), 0.0)

    tr1 = high - low
    tr2 = (high - close.shift()).abs()
    tr3 = (low - close.shift()).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    atr = tr.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    safe_atr = atr.replace(0, np.nan)
    plus_di = 100 * (plus_dm.ewm(alpha=1 / period, min_periods=period, adjust=False).mean() / safe_atr)
    minus_di = 100 * (minus_dm.ewm(alpha=1 / period, min_periods=period, adjust=False).mean() / safe_atr)
    dx = (abs(plus_di - minus_di) / (plus_di + minus_di).replace(0, np.nan)) * 100
    adx = dx.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    return adx.fillna(0.0)


def detect_divergence(df: pd.DataFrame, lookback: int = 3) -> str:
    if len(df) < lookback + 2:
        return ""
    price_now = df["close"].iloc[-1]
    price_prev = df["close"].iloc[-1 - lookback]
    rsi_now = df["rsi"].iloc[-1]
    rsi_prev = df["rsi"].iloc[-1 - lookback]

    if price_now < price_prev and rsi_now > rsi_prev:
        return "Bullish Div"
    if price_now > price_prev and rsi_now < rsi_prev:
        return "Bearish Div"
    return ""


def detect_rsi_extreme(
    symbol: str,
    ohlcv: list,
    timeframe: str = "4h",
    rsi_period: int = 14,
    adx_period: int = 14,
    rsi_oversold: float = 30.0,
    rsi_overbought: float = 70.0,
    adx_min: float = 25.0,
) -> RsiSignal | None:
    if not ohlcv or len(ohlcv) < max(rsi_period, adx_period) + 10:
        return None

    df = pd.DataFrame(ohlcv, columns=["timestamp", "open", "high", "low", "close", "volume"])
    df = df.iloc[:-1].copy()
    if len(df) < max(rsi_period, adx_period) + 5:
        return None

    df["rsi"] = compute_rsi(df["close"], period=rsi_period)
    df["adx"] = compute_adx(df["high"], df["low"], df["close"], period=adx_period)

    curr = df.iloc[-1]
    price = float(curr["close"])
    rsi = float(curr["rsi"])
    adx = float(curr["adx"])

    if adx < adx_min:
        return None

    divergence = detect_divergence(df, lookback=3)

    if rsi <= rsi_oversold:
        return RsiSignal(
            symbol=symbol,
            timeframe=timeframe,
            side="OVERSOLD",
            price=price,
            rsi=rsi,
            adx=adx,
            divergence=divergence,
            reason=f"RSI={rsi:.1f} <= {rsi_oversold} + ADX={adx:.1f}" + (f" + {divergence}" if divergence else ""),
        )

    if rsi >= rsi_overbought:
        return RsiSignal(
            symbol=symbol,
            timeframe=timeframe,
            side="OVERBOUGHT",
            price=price,
            rsi=rsi,
            adx=adx,
            divergence=divergence,
            reason=f"RSI={rsi:.1f} >= {rsi_overbought} + ADX={adx:.1f}" + (f" + {divergence}" if divergence else ""),
        )

    return None
    
