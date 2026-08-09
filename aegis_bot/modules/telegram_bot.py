import logging
from telegram.ext import Application

logger = logging.getLogger("AegisTelegram")

class AegisTelegram:
    def __init__(self, token: str, chat_id: str = None):
        self.token = token
        self.chat_id = chat_id
        self.application = Application.builder().token(self.token).build()

    async def initialize(self):
        """Explicitly initializes the application and updater for python-telegram-bot v20+."""
        await self.application.initialize()
        await self.application.start()
        await self.application.updater.start_polling()
        logger.info("AegisTelegram bot initialized and polling started.")

    async def send_message(self, text: str, chat_id: str = None):
        target_chat_id = chat_id or self.chat_id
        if not target_chat_id:
            logger.error("No chat_id provided to send_message.")
            return
        await self.application.bot.send_message(chat_id=target_chat_id, text=text)

    async def shutdown(self):
        """Gracefully shuts down the Telegram bot."""
        await self.application.updater.stop()
        await self.application.stop()
        await self.application.shutdown()
