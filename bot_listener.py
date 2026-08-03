import os
import json
import logging
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

load_dotenv()

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
STATE_FILE = "last_signal.json"

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 *Aegis Interactive Command Center Online*\n\n"
        "Available Commands:\n"
        "/status - View current market signal state\n"
        "/balance - Check account virtual balance\n"
        "/help - List commands",
        parse_mode="Markdown"
    )

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r") as f:
            state = json.load(f)
        
        status_msg = "📊 *Current Aegis Market State:*\n"
        for symbol, signal in state.items():
            status_msg += f"• `{symbol}`: *{signal}*\n"
    else:
        status_msg = "⚠️ No state data recorded yet."
        
    await update.message.reply_text(status_msg, parse_mode="Markdown")

async def balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Hardcoded test paper balance
    balance_msg = "💰 *Paper Trading Account Balance:*\n\n• Equity: `$50.00 USD`\n• Free Margin: `$50.00 USD`\n• Active Trades: `0`"
    await update.message.reply_text(balance_msg, parse_mode="Markdown")

if __name__ == "__main__":
    if not TOKEN:
        print("❌ Error: TELEGRAM_BOT_TOKEN missing from .env")
        exit(1)
        
    print("⚡ Starting Aegis Interactive Listener...")
    app = ApplicationBuilder().token(TOKEN).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("balance", balance))
    app.add_handler(CommandHandler("help", start))
    
    app.run_polling()
