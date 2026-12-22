# toobit_api.py
import requests
from config import TOOBIT_BASE_URL, TOOBIT_KLINES_PATH


def symbol_candidates(sym: str) -> list[str]:
    base_quote = sym.split(":")[0]
    base, quote = base_quote.split("/")
    candidates = [
        f"{base}-SWAP-{quote}",
        f"{base}{quote}",
    ]
    if base.startswith("1000"):
        raw_base = base.replace("1000", "", 1)
        candidates.extend([
            f"1000{raw_base}-SWAP-{quote}",
            f"{raw_base}-SWAP-{quote}",
            f"{raw_base}{quote}",
        ])
    # حذف تکراری با حفظ ترتیب
    return list(dict.fromkeys(candidates))


def fetch_klines(sym: str, interval: str = "4h", limit: int = 120) -> list[list[float]]:
    last_error = None

    for candidate in symbol_candidates(sym):
        try:
            resp = requests.get(
                f"{TOOBIT_BASE_URL}{TOOBIT_KLINES_PATH}",
                params={"symbol": candidate, "interval": interval, "limit": limit},
                timeout=20,
            )
            resp.raise_for_status()
            payload = resp.json()

            if isinstance(payload, dict):
                if payload.get("code") not in (None, 0, "0", "200"):
                    last_error = RuntimeError(f"Toobit API error for {candidate}: {payload}")
                    continue
                rows = payload.get("data") or payload.get("result") or []
            elif isinstance(payload, list):
                rows = payload
            else:
                rows = []

            if not rows:
                continue

            candles: list[list[float]] = []
            for r in rows:
                candles.append([
                    int(r[0]),
                    float(r[1]),
                    float(r[2]),
                    float(r[3]),
                    float(r[4]),
                    float(r[5]),
                ])
            candles.sort(key=lambda x: x[0])
            return candles
        except Exception as exc:
            last_error = exc

    if last_error is not None:
        raise last_error
    return []
    
