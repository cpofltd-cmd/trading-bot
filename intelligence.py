import urllib.request
import json

def get_symbol_news_sentiment(symbol: str) -> float:
    """
    Fetches real-time AI news sentiment scores.
    Returns a float between -1.0 (Very Bearish) and +1.0 (Very Bullish).
    """
    # Mapping for news search topics
    topic_map = {
        "XAUUSD": "financial_markets",
        "EURUSD": "financial_markets",
        "GBPUSD": "financial_markets",
        "USOUSD": "energy_transportation"
    }
    
    topic = topic_map.get(symbol, "financial_markets")
    url = f"https://www.alphavantage.co/query?function=NEWS_SENTIMENT&topics={topic}&apikey=demo"
    
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=5) as response:
            data = json.loads(response.read().decode())
            
            feed = data.get("feed", [])
            if not feed:
                return 0.0
                
            scores = [float(article.get("overall_sentiment_score", 0)) for article in feed[:5]]
            avg_score = sum(scores) / len(scores) if scores else 0.0
            return round(avg_score, 2)
            
    except Exception as e:
        print(f"   ⚠️ [Intelligence] Sentiment check skipped: {e}")
        return 0.0


def evaluate_trade_signal(symbol: str, proposed_direction: str) -> bool:
    """
    Master Filter: Evaluates trade signals against market sentiment.
    """
    print(f"   🧠 [Intelligence Engine] Checking market consensus for {symbol} ({proposed_direction})...")
    
    sentiment = get_symbol_news_sentiment(symbol)
    print(f"      --> Sentiment Score: {sentiment} (-1.0 to +1.0)")
    
    if proposed_direction == "BUY" and sentiment < -0.35:
        print(f"      🛑 [BLOCKED] Proposed BUY conflicts with strong Bearish news sentiment.")
        return False
    elif proposed_direction == "SELL" and sentiment > 0.35:
        print(f"      🛑 [BLOCKED] Proposed SELL conflicts with strong Bullish news sentiment.")
        return False

    print(f"      ✅ [CONFIRMED] Market sentiment supports {proposed_direction} signal.")
    return True
