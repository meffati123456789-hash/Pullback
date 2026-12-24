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


class NtfyNotifier:
    def __init__(self, server: str = "https://ntfy.sh", topic: str = "rsi", token: str = ""):
        self.server = server.rstrip("/")
        self.topic = topic.strip()
        self.token = token.strip()
        self._session = requests.Session()

    def _post(self, title: str, text: str, tags: str, priority: str = "high") -> bool:
        headers = {
            "Title": title.replace("\r", " ").replace("\n", " "),
            "Tags": tags,
            "Priority": priority,
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        url = f"{self.server}/{self.topic}"
        try:
            resp = self._session.post(url, data=text.encode("utf-8"), headers=headers, timeout=20)
            print(f"[ntfy] {url} -> {resp.status_code}")
            return resp.status_code < 300
        except Exception as exc:
            print(f"[ntfy error] {exc}")
            return False

    def send_rsi_alert(self, signal: RsiSignal, candle_ts: int, label: str = "RSI") -> bool:
        tag = "chart_with_downwards_trend" if signal.side == "SHORT" else "chart_with_upwards_trend"
        text = (
            f"Toobit {signal.symbol} [{signal.timeframe}] ({label})\n"
            f"زمان: {format_ts_utc(candle_ts)}\n"
            f"جهت: {signal.side}\n"
            f"ورود: {format_price(signal.price)}\n"
            f"استاپ (SL): {format_price(signal.stop_loss)}\n"
            f"هدف ۱ (TP1): {format_price(signal.tp1)} (R:R {signal.rr_tp1})\n"
            f"هدف ۲ (TP2): {format_price(signal.tp2)}\n"
            f"RSI(14): {signal.rsi:.1f} | ADX(14): {signal.adx:.1f} ({signal.trend_strength})\n"
            f"امتیاز: {signal.strength_score:.1f} | واگرایی: {signal.divergence or 'ندارد'}"
        )
        return self._post(
            title=f"Toobit {signal.side} | {signal.symbol} [{signal.timeframe}]",
            text=text,
            tags=tag,
            priority="high",
        )

    def send_summary(
        self,
        top_rsi: list[RsiSignal],
        top_div: list[RsiSignal],
        repeat_count: int,
    ) -> bool:
        lines = [f"Toobit Top 2+2 | Repeat(no alert): {repeat_count}\n", "Top 2 RSI:"]
        if top_rsi:
            for i, s in enumerate(top_rsi[:2], start=1):
                lines.append(
                    f"{i}. {s.symbol} [{s.timeframe}] {s.side} | "
                    f"E:{format_price(s.price)} SL:{format_price(s.stop_loss)} TP1:{format_price(s.tp1)}"
                )
        else:
            lines.append("- None")

        lines.append("\nTop 2 Divergence:")
        if top_div:
            for i, s in enumerate(top_div[:2], start=1):
                lines.append(
                    f"{i}. {s.symbol} [{s.timeframe}] {s.side} ({s.divergence}) | "
                    f"E:{format_price(s.price)} TP2:{format_price(s.tp2)}"
                )
        else:
            lines.append("- None")

        return self._post(
            title=f"Toobit RSI Summary | Rep:{repeat_count}",
            text="\n".join(lines),
            tags="bar_chart",
            priority="default",
        )
        
