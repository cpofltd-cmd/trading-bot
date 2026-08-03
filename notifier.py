import os
import requests
from dotenv import load_dotenv

load_dotenv()

def send_telegram_alert(message: str):
    """Sends trade execution alerts directly to your phone via Telegram Bot API."""
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    
    if not token or not chat_id:
        print("⚠️ Telegram credentials missing in .env file.")
        return False
    
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id, 
        "text": message, 
        "parse_mode": "Markdown"
    }
    
    try:
        response = requests.post(url, json=payload, timeout=5)
        if response.status_code == 200:
            print("📱 Telegram alert dispatched successfully!")
            return True
        else:
            print(f"⚠️ Telegram API error: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"⚠️ Failed to send Telegram notification: {e}")
        return False

if __name__ == "__main__":
    send_telegram_alert("🚀 *Aegis Engine Connected!*\nTelegram alert system is fully online.")
