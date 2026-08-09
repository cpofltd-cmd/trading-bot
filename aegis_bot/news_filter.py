import requests
from datetime import datetime, timezone, timedelta

FINNHUB_API_KEY = "YOUR_FINNHUB_API_KEY"  # Replace with your key from finnhub.io

def get_currencies_for_symbol(symbol: str) -> list:
    """Extracts base and quote currencies (e.g. XAUUSD -> USD, EURUSD -> EUR, USD)."""
    symbol = symbol.upper()
    if "XAU" in symbol or "XAG" in symbol:
        return ["USD"]
    if len(symbol) == 6:
        return [symbol[:3], symbol[3:]]
    return ["USD"]

def is_high_impact_news_near(symbol: str, buffer_minutes: int = 30) -> bool:
    """
    Checks if high-impact economic news is pending or recently released
    within buffer_minutes for the given currency pair.
    """
    if not FINNHUB_API_KEY or FINNHUB_API_KEY == "YOUR_FINNHUB_API_KEY":
        # Safe fallback if API key is not yet set
        return False

    currencies = get_currencies_for_symbol(symbol)
    now_utc = datetime.now(timezone.utc)
    from_date = (now_utc - timedelta(days=1)).strftime("%Y-%m-%d")
    to_date = (now_utc + timedelta(days=1)).strftime("%Y-%m-%d")

    url = f"https://finnhub.io/api/v1/calendar/economic?from={from_date}&to={to_date}&token={FINNHUB_API_KEY}"

    try:
        response = requests.get(url, timeout=5)
        if response.status_code != 200:
            return False

        data = response.json()
        events = data.get("economicCalendar", [])

        for event in events:
            event_currency = event.get("country", "").upper()
            impact = str(event.get("impact", "")).lower()

            # Filter for High Impact events matching our currencies
            if impact in ["high", "3"] and any(c in event_currency for c in currencies):
                time_str = event.get("time")  # Format: "YYYY-MM-DD HH:MM:SS"
                if time_str:
                    event_time = datetime.strptime(time_str, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
                    diff_minutes = abs((now_utc - event_time).total_seconds()) / 60.0

                    if diff_minutes <= buffer_minutes:
                        print(f"[News Filter Alert] High-impact event '{event.get('event')}' near for {symbol} ({diff_minutes:.0f} mins away). Trade blocked.")
                        return True

    except Exception as e:
        print(f"[News Filter Warning] Failed to fetch news: {e}")

    return False
