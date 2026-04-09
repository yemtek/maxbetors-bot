import logging
import os
from telegram import Update
from telegram.error import Conflict
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    CallbackQueryHandler,
    ConversationHandler,
    filters,
)
from bot.handlers_user import (
    start, section_callback, get_name, get_phone, get_email, get_q1, get_q2,
    tasks_done_callback, terms_callback, unlock_betslip, cancel,
)
from bot.handlers_admin import (
    admin_start, admin_callback, admin_receive_edit_value,
    admin_receive_ticket, admin_cancel, admin_clear_ticket,
    ADMIN_MAIN, ADMIN_EDIT_VALUE, ADMIN_ADD_TICKET,
)
from bot.states import NAME, PHONE, EMAIL, Q1, Q2
from bot.defaults import seed_defaults

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


def build_app() -> Application:
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    app = Application.builder().token(token).build()

    # ── Registration ConversationHandler ──
    reg_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(section_callback, pattern="^section:"),
        ],
        states={
            NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_name)],
            PHONE: [
                MessageHandler(filters.CONTACT, get_phone),
                MessageHandler(filters.TEXT & ~filters.COMMAND, get_phone),
            ],
            EMAIL: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_email)],
            Q1: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_q1)],
            Q2: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, get_q2),
                CallbackQueryHandler(tasks_done_callback, pattern="^tasks:done$"),
                CallbackQueryHandler(terms_callback, pattern="^terms:"),
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        allow_reentry=True,
        per_message=False,
    )

    # ── Admin ConversationHandler ──
    admin_conv = ConversationHandler(
        entry_points=[CommandHandler("admin", admin_start)],
        states={
            ADMIN_MAIN: [
                CallbackQueryHandler(admin_callback, pattern="^admin:"),
            ],
            ADMIN_EDIT_VALUE: [
                MessageHandler(filters.PHOTO, admin_receive_edit_value),
                MessageHandler(filters.TEXT & ~filters.COMMAND, admin_receive_edit_value),
                CallbackQueryHandler(admin_callback, pattern="^admin:"),
            ],
            ADMIN_ADD_TICKET: [
                MessageHandler(filters.PHOTO, admin_receive_ticket),
                MessageHandler(filters.TEXT & ~filters.COMMAND, admin_receive_ticket),
                CallbackQueryHandler(admin_callback, pattern="^admin:"),
            ],
        },
        fallbacks=[CommandHandler("cancel", admin_cancel)],
        allow_reentry=True,
        per_message=False,
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(reg_conv)
    app.add_handler(admin_conv)
    app.add_handler(CallbackQueryHandler(unlock_betslip, pattern="^unlock:betslip$"))
    app.add_handler(CommandHandler("cleartick", admin_clear_ticket))

    return app


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    if isinstance(context.error, Conflict):
        logger.warning("Conflict: another bot instance was running. This instance is now active.")
    else:
        logger.error(f"Unhandled error: {context.error}", exc_info=context.error)


def main() -> None:
    logger.info("Seeding default settings...")
    try:
        seed_defaults()
        logger.info("Default settings seeded.")
    except Exception as e:
        logger.warning(f"Could not seed defaults (Supabase may not be ready): {e}")

    logger.info("Starting Telegram bot...")
    app = build_app()
    app.add_error_handler(error_handler)
    app.run_polling(
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=True,
    )


if __name__ == "__main__":
    main()
