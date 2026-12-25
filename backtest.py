import csv
from dataclasses import dataclass
import time

import pandas as pd

from analyzer import compute_adx, compute_atr, compute_rsi, detect_divergence
import config
from config import (
    ADX_MIN,
    RSI_OVERBOUGHT,
    RSI_OVERSOLD,
    RSI_PERIOD,
    SYMBOLS,
    TIMEFRAME,
)
from toobit_api import fetch_klines

ADX_PERIOD = getattr(config, "ADX_PERIOD", 14)
ATR_PERIOD = getattr(config, "ATR_PERIOD", 14)
SL_ATR_MULT = getattr(config, "SL_ATR_MULT", 1.5)
TP1_ATR_MULT = getattr(config, "TP1_ATR_MULT", 2.0)
TP2_ATR_MULT = getattr(config, "TP2_ATR_MULT", 3.5)

FEE_RATE = 0.0006        # ~0.06% کارمزد تقریبی رفت و برگشت فیوچرز
HOLD_BARS_MAX = 20     # حداکثر عمر معامله بر حسب کندل


@dataclass
class Trade:
    symbol: str
    timeframe: str
    side: str
    entry_idx: int
    exit_idx: int
    entry: float
    exit: float
    sl: float
    tp1: float
    tp2: float
    pnl_pct: float
    outcome: str         # TP2, TP1, SL, TIMEOUT
    divergence: str


def simulate_symbol(
    symbol: str,
    timeframe: str = "4h",
    limit: int = 500,
    only_divergence: bool = False,
) -> list[Trade]:
    ohlcv = fetch_klines(symbol, interval=timeframe, limit=limit)
    if not ohlcv or len(ohlcv) < 60:
        return []

    df = pd.DataFrame(ohlcv, columns=["timestamp", "open", "high", "low", "close", "volume"])
    # کنار گذاشتن کندل باز احتمالی
    df = df.iloc[:-1].reset_index(drop=True)

    df["rsi"] = compute_rsi(df["close"], period=RSI_PERIOD)
    df["adx"] = compute_adx(df["high"], df["low"], df["close"], period=ADX_PERIOD)
    df["atr"] = compute_atr(df["high"], df["low"], df["close"], period=ATR_PERIOD)

    trades: list[Trade] = []
    start_i = max(RSI_PERIOD, ADX_PERIOD, ATR_PERIOD) + 10
    cooldown_until = -1

    for i in range(start_i, len(df) - 2):
        if i <= cooldown_until:
            continue

        price = float(df["close"].iloc[i])
        rsi = float(df["rsi"].iloc[i])
        adx = float(df["adx"].iloc[i])
        atr = float(df["atr"].iloc[i])

        if price <= 0 or atr <= 0 or adx < ADX_MIN:
            continue

        div = detect_divergence(df.iloc[: i + 1], lookback=5)
        if only_divergence and not div:
            continue

        if rsi <= RSI_OVERSOLD:
            side = "LONG"
            sl = max(price - atr * SL_ATR_MULT, 1e-9)
            tp1 = price + atr * TP1_ATR_MULT
            tp2 = price + atr * TP2_ATR_MULT
        elif rsi >= RSI_OVERBOUGHT:
            side = "SHORT"
            sl = price + atr * SL_ATR_MULT
            tp1 = max(price - atr * TP1_ATR_MULT, 1e-9)
            tp2 = max(price - atr * TP2_ATR_MULT, 1e-9)
        else:
            continue

        exit_price = price
        exit_idx = min(i + HOLD_BARS_MAX, len(df) - 1)
        outcome = "TIMEOUT"
        tp1_hit = False

        for j in range(i + 1, exit_idx + 1):
            high_j = float(df["high"].iloc[j])
            low_j = float(df["low"].iloc[j])

            if side == "LONG":
                if low_j <= sl:
                    exit_price = sl
                    exit_idx = j
                    outcome = "SL"
                    break
                if high_j >= tp2:
                    exit_price = tp2
                    exit_idx = j
                    outcome = "TP2"
                    break
                if high_j >= tp1:
                    tp1_hit = True
            else:
                if high_j >= sl:
                    exit_price = sl
                    exit_idx = j
                    outcome = "SL"
                    break
                if low_j <= tp2:
                    exit_price = tp2
                    exit_idx = j
                    outcome = "TP2"
                    break
                if low_j <= tp1:
                    tp1_hit = True

        if outcome == "TIMEOUT":
            if tp1_hit:
                exit_price = tp1
                outcome = "TP1"
            else:
                exit_price = float(df["close"].iloc[exit_idx])

        raw_pnl = (exit_price - price) / price if side == "LONG" else (price - exit_price) / price
        net_pnl_pct = (raw_pnl - FEE_RATE) * 100.0

        trades.append(
            Trade(
                symbol=symbol,
                timeframe=timeframe,
                side=side,
                entry_idx=i,
                exit_idx=exit_idx,
                entry=price,
                exit=exit_price,
                sl=sl,
                tp1=tp1,
                tp2=tp2,
                pnl_pct=net_pnl_pct,
                outcome=outcome,
                divergence=div,
            )
        )
        cooldown_until = exit_idx

    return trades


def print_report(title: str, trades: list[Trade]) -> None:
    print(f"\n=== {title} ===")
    if not trades:
        print("No trades.")
        return

    wins = [t for t in trades if t.pnl_pct > 0]
    losses = [t for t in trades if t.pnl_pct <= 0]
    gross_profit = sum(t.pnl_pct for t in wins)
    gross_loss = abs(sum(t.pnl_pct for t in losses))
    profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else float("inf")
    total_pnl = sum(t.pnl_pct for t in trades)
    win_rate = (len(wins) / len(trades)) * 100.0

    equity = 0.0
    peak = 0.0
    max_dd = 0.0
    for t in trades:
        equity += t.pnl_pct
        peak = max(peak, equity)
        max_dd = max(max_dd, peak - equity)

    print(f"Trades: {len(trades)} | WinRate: {win_rate:.1f}% | PF: {profit_factor:.2f}")
    print(f"Total PnL (sum %): {total_pnl:+.2f}% | MaxDD: -{max_dd:.2f}%")


def save_trades_csv(trades: list[Trade], path: str = "backtest_trades.csv") -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "symbol", "tf", "side", "entry", "exit",
            "sl", "tp1", "tp2", "pnl_pct", "outcome", "div",
        ])
        for t in trades:
            writer.writerow([
                t.symbol, t.timeframe, t.side, t.entry, t.exit,
                t.sl, t.tp1, t.tp2, round(t.pnl_pct, 2), t.outcome, t.divergence,
            ])


def run_backtest(timeframe: str = TIMEFRAME, limit: int = 500, max_symbols: int = 25) -> None:
    syms = SYMBOLS[:max_symbols]
    all_trades: list[Trade] = []

    for sym in syms:
        try:
            all_trades.extend(simulate_symbol(sym, timeframe=timeframe, limit=limit, only_divergence=False))
        except Exception as exc:
            print(f"[Error] {sym}: {exc}")
        time.sleep(0.05)

    print_report(f"All RSI+ADX Signals ({timeframe}, {len(syms)} syms)", all_trades)
    div_trades = [t for t in all_trades if t.divergence]
    print_report(f"Only Divergence Signals ({timeframe}, {len(syms)} syms)", div_trades)

    save_trades_csv(all_trades, "backtest_trades.csv")
    print(f"\nSaved {len(all_trades)} trades to backtest_trades.csv")


if __name__ == "__main__":
    run_backtest(timeframe="4h", limit=500, max_symbols=25)
    
