import requests
from analyzer import PullbackSignal


class TelegramTopicNotifier:
    def __init__(self, bot_token: str, chat_id: int, topic_name: str, thread_id: int):
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.topic_name = topic_name
        self.thread_id = thread_id
        self.base_url = f"https://api.telegram.org/bot{self.bot_token}"

    def send_pullback_alert(self, signal: PullbackSignal, candle_ts: int) -> bool:
        direction_fa = "خرید / LONG 🟢" if signal.side == "LONG" else "فروش / SHORT 🔴"
        text = (
            f"📌 تاپیک: #{self.topic_name}\n"
            f"📊 سیگنال پولبک ({signal.timeframe})\n"
            f"💠 نماد: {signal.symbol}\n"
            f"🧭 جهت: {direction_fa}\n"
            f"💰 قیمت: {signal.price:.6f}\n"
            f"📈 EMA20: {signal.ema20:.6f} | EMA50: {signal.ema50:.6f}\n"
            f"📉 RSI(14): {signal.rsi:.2f}\n"
            f"📝 علت: {signal.reason}\n"
            f"🕒 Candle TS: {candle_ts}"
        )

        payload = {
            "chat_id": self.chat_id,
            "text": text,
            "disable_web_page_preview": True,
        }
        if self.thread_id > 0:
            payload["message_thread_id"] = self.thread_id

        resp = requests.post(f"{self.base_url}/sendMessage", json=payload, timeout=15)
        data = resp.json()
        if not data.get("ok"):
            print(f"[Telegram Error] {data}")
            return False
        return True
      
