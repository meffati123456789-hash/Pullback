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
    tag = "chart_with_downwards_trend" if direction == "OVERBOUGHT" else "chart_with_upwards_trend"

    text = (
        f"RSI Extreme Alert (NEW)\n"
        f"{report.get('symbol')} {report.get('interval')}\n"
        f"زمان: {format_ts_utc(report.get('last_candle_time_utc', ''))}\n"
        f"جهت: {signal.get('direction', 'N/A')}\n"
        f"قیمت: {signal.get('entry', 'N/A')}\n"
        f"RSI(14): {signal.get('rsi', 'N/A')}\n"
        f"ADX(14): {signal.get('adx', 'N/A')}\n"
        f"واگرایی: {signal.get('divergence', 'ندارد')}\n"
        f"{signal.get('reason', '')}"
    )

    headers = {
        "Title": f"RSI NEW | {symbol} {direction}",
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

    def send_summary(self, new_signals: list, repeat_signals: list, divergences: list) -> bool:
        lines = [f"RSI Multi-TF Summary | New: {len(new_signals)} | Repeat: {len(repeat_signals)}\n"]

        if new_signals:
            lines.append("New Top Extremes:")
            for s in new_signals[:5]:
                div = f" | {s.divergence}" if s.divergence else ""
                lines.append(f"{s.symbol} [{s.timeframe}] | RSI:{s.rsi:.1f} | ADX:{s.adx:.1f} | {s.side}{div}")

        if repeat_signals:
            lines.append("\nRepeated (No new alert):")
            for s in repeat_signals[:10]:
                lines.append(f"{s.symbol} [{s.timeframe}] | RSI:{s.rsi:.1f} | {s.side}")
            if len(repeat_signals) > 10:
                lines.append(f"... +{len(repeat_signals) - 10} more repeat")

        if divergences:
            lines.append("\nWith Divergence:")
            for s in divergences[:5]:
                lines.append(f"{s.symbol} [{s.timeframe}] | RSI:{s.rsi:.1f} | {s.side} | {s.divergence}")

        text = "\n".join(lines)
        headers = {
            "Title": f"RSI Bot | New:{len(new_signals)} Rep:{len(repeat_signals)}",
            "Tags": "hourglass_flowing_sand",
            "Priority": "default" if not new_signals else "high",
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
