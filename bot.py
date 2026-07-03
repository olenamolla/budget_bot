import os
import logging
from datetime import time as dtime
from dotenv import load_dotenv
from telegram.ext import Application, CommandHandler, MessageHandler, filters

load_dotenv()

from sheets import setup_sheets
from handlers import (
    cmd_start, cmd_today, cmd_month, cmd_year,
    cmd_budget, cmd_set_budget, cmd_del_budget,
    cmd_payments, cmd_add_payment, cmd_del_payment,
    cmd_savings, cmd_save, cmd_use_savings,
    cmd_cards, cmd_add_card,
    handle_message, daily_reminder,
)

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)


def main():
    setup_sheets()

    app = Application.builder().token(os.environ["TELEGRAM_TOKEN"]).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_start))
    app.add_handler(CommandHandler("today", cmd_today))
    app.add_handler(CommandHandler("month", cmd_month))
    app.add_handler(CommandHandler("year", cmd_year))
    app.add_handler(CommandHandler("budget", cmd_budget))
    app.add_handler(CommandHandler("set_budget", cmd_set_budget))
    app.add_handler(CommandHandler("del_budget", cmd_del_budget))
    app.add_handler(CommandHandler("payments", cmd_payments))
    app.add_handler(CommandHandler("add_payment", cmd_add_payment))
    app.add_handler(CommandHandler("del_payment", cmd_del_payment))
    app.add_handler(CommandHandler("savings", cmd_savings))
    app.add_handler(CommandHandler("save", cmd_save))
    app.add_handler(CommandHandler("use_savings", cmd_use_savings))
    app.add_handler(CommandHandler("cards", cmd_cards))
    app.add_handler(CommandHandler("add_card", cmd_add_card))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    app.job_queue.run_daily(daily_reminder, time=dtime(hour=9, minute=0))

    app.run_polling()


if __name__ == "__main__":
    main()
