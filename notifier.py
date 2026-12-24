from datetime import datetime, timezone
import requests
from analyzer import RsiSignal


def format_ts_utc(ts_ms: int | str) -> str:
    try:
        val = float(ts_ms)
        sec = val / 1000 if val > 1e12 else val
        return datetime.fromtimestamp(sec, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    except Exception:
        return str(ts_ms)


def format_price(price: float) -> str:
    if price >= 100:
        return f"{price:.2f}"
    if price >= 1:
        return f"{price:.4f}"
    return f"{price:.6f}"


def send_notification(
    report: dict,
    topic: str = "rsi",
    server: str = "https://ntfy.sh",
    token: str = "",
) -> str:
    report = report or {}
    signal = report.get("signal") or {}

    symbol = str(report.get("symbol") or "SIGNAL").replace("\r", " ").replace("\n", " ")
    direction = str(signal.get("direction") or "SIGNAL").replace("\r", " ").replace("\n", " ")
    tag = "chart_with_downwards_trend" if direction == "SHORT" else "chart_with_upwards_trend"

    text = (
        f"RSI Signal (NEW)\n"
        f"{report.get('symbol')} {report.get('interval')}\n"
        f"زمان: {format_ts_utc(report.get('last_candle_time_utc', ''))}\n"
        f"سیگنال: {signal.get('direction', 'N/A')}\n"
        f"قیمت: {signal.get('entry', 'N/A')}\n"
        f"RSI(14): {signal.get('rsi', 'N/A')}\n"
        f"ADX(14): {signal.get('adx', 'N/A')} ({signal.get('trend_strength', '')})\n"
        f"امتیاز قدرت: {signal.get('score', 'N/A')}\n"
        f"واگرایی: {signal.get('divergence', 'ندارد')}\n"
        f"{signal.get('reason', '')}"
    )

    headers = {
        "Title": f"RSI {direction} | {symbol}",
        "Tags": tag,
        "Priority": "high",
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
    def __init__(self, server: str = "https://ntfy.sh", topic: str = "rsi", token: str = ""):
        self.server = server.rstrip("/")
        self.topic = topic.strip()
        self.token = token.strip()

    def send_rsi_alert(self, signal: RsiSignal, candle_ts: int, interval: str = "4h") -> bool:
        report = {
            "symbol": signal.symbol,
            "interval": interval,
            "last_candle_time_utc": candle_ts,
            "signal": {
                "direction": signal.side,
                "entry": format_price(signal.price),
                "rsi": f"{signal.rsi:.2f}",
                "adx": f"{signal.adx:.2f}",
                "trend_strength": signal.trend_strength,
                "score": f"{signal.strength_score:.1f}",
                "divergence": signal.divergence or "ندارد",
                "reason": signal.reason,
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

    def send_summary(
        self,
        top_rsi: list[RsiSignal],
        top_div: list[RsiSignal],
        repeat_count: int,
    ) -> bool:
        lines = [f"RSI Focus Summary | Repeat(no alert): {repeat_count}\n"]

        lines.append("Top 2 RSI:")
        if top_rsi:
            for i, s in enumerate(top_rsi[:2], start=1):
                lines.append(
                    f"{i}. {s.symbol} [{s.timeframe}] {s.side} | "
                    f"RSI:{s.rsi:.1f} | ADX:{s.adx:.1f} | Score:{s.strength_score:.1f}"
                )
        else:
            lines.append("- None")

        lines.append("\nTop 2 Divergence:")
        if top_div:
            for i, s in enumerate(top_div[:2], start=1):
                lines.append(
                    f"{i}. {s.symbol} [{s.timeframe}] {s.side} | "
                    f"{s.divergence} | RSI:{s.rsi:.1f} | Score:{s.strength_score:.1f}"
                )
        else:
            lines.append("- None")

        text = "\n".join(lines)
        headers = {
            "Title": f"RSI 2+2 | Rep:{repeat_count}",
            "Tags": "chart_with_upwards_trend",
            "Priority": "high" if (top_rsi or top_div) else "default",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        url = f"{self.server}/{self.topic}"
        try:
            response = requests.post(url, data=text.encode("utf-8"), headers=headers, timeout=20)
            print(f"[ntfy summary] {response.status_code}")
            return response.status_code < 300
        except Exception as e:
            print(f"Summary notify failed: {e}")
            return False
            
