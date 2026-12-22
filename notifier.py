import requests
from analyzer import PullbackSignal


class NtfyNotifier:
    def __init__(self, server: str, topic: str, token: str = ""):
        self.url = f"{server.rstrip('/')}/{topic.strip()}"
        self.token = token.strip()

    def send_pullback_alert(self, signal: PullbackSignal, candle_ts: int) -> bool:
        side_label = "LONG" if signal.side == "LONG" else "SHORT"
        title = f"Pullback {side_label} | {signal.symbol} ({signal.timeframe})"

        body = (
            f"Price: {signal.price:.6f}\n"
            f"EMA20: {signal.ema20:.6f} | EMA50: {signal.ema50:.6f}\n"
            f"RSI(14): {signal.rsi:.2f}\n"
            f"Reason: {signal.reason}\n"
            f"Candle TS: {candle_ts}"
        )

        headers = {
            "Title": title.encode("utf-8"),
            "Priority": "high" if signal.side == "LONG" else "default",
            "Tags": f"chart_with_upwards_trend,{signal.side.lower()},4h",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        resp = requests.post(self.url, data=body.encode("utf-8"), headers=headers, timeout=15)
        if resp.status_code not in (200, 204):
            print(f"[ntfy Error] {resp.status_code}: {resp.text}")
            return False
        return True
