# notifier.py
import requests
from analyzer import PullbackSignal


def send_notification(
    report: dict,
    topic: str = "Pullback",
    server: str = "https://ntfy.sh",
    token: str = "",
) -> str:
    report = report or {}
    signal = report.get("signal") or {}
    targets = signal.get("targets") or []
    targets_str = ", ".join(str(t) for t in targets) if targets else "N/A"
    reasons = "\n".join(f"- {r}" for r in (signal.get("reasons") or [])[:6])

    symbol = str(report.get("symbol") or "SIGNAL").replace("\r", " ").replace("\n", " ")
    direction = str(signal.get("direction") or "SIGNAL").replace("\r", " ").replace("\n", " ")

    text = (
        f"Pullback Alert\n"
        f"{report.get('symbol')} {report.get('interval')}\n"
        f"زمان: {report.get('last_candle_time_utc')}\n"
        f"جهت: {signal.get('direction', 'N/A')}\n"
        f"ورود: {signal.get('entry', 'N/A')}\n"
        f"استاپ: {signal.get('stop_loss', 'N/A')}\n"
        f"اهداف: {targets_str}\n"
        f"EMA20: {signal.get('ema20', 'N/A')} | EMA50: {signal.get('ema50', 'N/A')}\n"
        f"RSI(14): {signal.get('rsi', 'N/A')}\n"
        f"{reasons}"
    )

    headers = {
        "Title": f"Pullback | {symbol} {direction}",
        "Tags": "chart_with_upwards_trend",
        "Priority": "default",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    url = f"{server.rstrip('/')}/{topic.strip()}"

    try:
        response = requests.post(
            url,
            data=text.encode("utf-8"),
            headers=headers,
            timeout=20,
        )
        print(f"[ntfy] {url} -> {response.status_code} | {response.text[:200]}")
        if response.status_code >= 300:
            return f"Notify HTTP error: {response.status_code} - {response.text[:300]}"
        return "Notification sent."
    except Exception as error:
        return f"Notify failed: {type(error).__name__}: {error}"


class NtfyNotifier:
    def __init__(self, server: str = "https://ntfy.sh", topic: str = "Pullback", token: str = ""):
        self.server = server.rstrip("/")
        self.topic = topic.strip()
        self.token = token.strip()

    def send_pullback_alert(self, signal: PullbackSignal, candle_ts: int, interval: str = "4h") -> bool:
        report = {
            "symbol": signal.symbol,
            "interval": interval,
            "last_candle_time_utc": candle_ts,
            "signal": {
                "direction": signal.side,
                "entry": f"{signal.price:.6f}",
                "stop_loss": "N/A",
                "targets": [],
                "ema20": f"{signal.ema20:.6f}",
                "ema50": f"{signal.ema50:.6f}",
                "rsi": f"{signal.rsi:.2f}",
                "reasons": [signal.reason],
            },
        }
        status = send_notification(
            report=report,
            topic=self.topic,
            server=self.server,
            token=self.token,
        )
        if status != "Notification sent.":
            print(status)
            return False
        return True
