# aegis_bot/modules/news_sentinel.py
import urllib.request
import xml.etree.ElementTree as ET
import logging

logger = logging.getLogger("NewsSentinel")

class NewsSentinel:
    def __init__(self):
        self.rss_url = "https://www.investing.com/rss/news.rss"

    def check_market_news(self, symbol: str) -> bool:
        """Parses economic news feeds for high-impact volatility signals."""
        try:
            req = urllib.request.Request(self.rss_url, headers={'User-Agent': 'Mozilla/5.0'})
            xml_data = urllib.request.urlopen(req, timeout=5).read()
            root = ET.fromstring(xml_data)

            keywords = [symbol.lower(), "cpi", "fed", "inflation", "opec", "earnings", "rate decision"]
            for item in root.findall('.//item'):
                title = item.find('title').text.lower() if item.find('title') is not None else ""
                if any(kw in title for kw in keywords if len(kw) > 2):
                    logger.info(f"High-impact news detected for {symbol}: {title[:50]}...")
                    return True
        except Exception as e:
            logger.warning(f"Could not connect to news feed: {e}")
        return False
