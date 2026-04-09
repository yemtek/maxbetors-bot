import logging
import os
import time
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
from bot.database import get_client  # eager global init

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

ADMIN_ID = int(os.environ["ADMIN_ID"])


# ──────────────────────────────────────────────
# Admin Heartbeat callbacks
# ──────────────────────────────────────────────

async def on_startup(app: Application) -> None:
    """Notify admin every time the bot comes online."""
    try:
        await app.bot.send_message(
            chat_id=ADMIN_ID,
            text="🚀 Maxbetors Bot is now ONLINE and monitoring users.",
        )
        logger.info("Admin startup notification sent.")
    except Exception as e:
        logger.warning(f"Could not send startup notification: {e}")


async def on_shutdown(app: Application) -> None:
    """Notify admin when the bot goes offline (clean stop or crash)."""
    try:
        await app.bot.send_message(
            chat_id=ADMIN_ID,
            text="⚠️ Bot is going OFFLINE. Please check PythonAnywhere dashboard.",
        )
        logger.info("Admin shutdown notification sent.")
    except Exception as e:
        logger.warning(f"Could not send shutdown notification: {e}")


# ──────────────────────────────────────────────
# Application builder
# ──────────────────────────────────────────────

def build_app() -> Application:
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    app = (
        Application.builder()
        .token(token)
        .post_init(on_startup)
        .post_shutdown(on_shutdown)
        .build()
    )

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


# ──────────────────────────────────────────────
# Error handler
# ──────────────────────────────────────────────

async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    if isinstance(context.error, Conflict):
        logger.warning("Conflict: another bot instance was running. This instance is now active.")
    else:
        logger.error(f"Unhandled error: {context.error}", exc_info=context.error)


# ──────────────────────────────────────────────
# Entry point — persistent reconnect loop
# ──────────────────────────────────────────────

def main() -> None:
    # ── Eager Supabase init so the client is ready before any user hits ──
    logger.info("Initialising Supabase connection...")
    try:
        get_client()
        logger.info("Supabase connected.")
    except Exception as e:
        logger.warning(f"Supabase init warning: {e}")

    # ── Seed default settings ──
    logger.info("Seeding default settings...")
    try:
        seed_defaults()
        logger.info("Default settings seeded.")
    except Exception as e:
        logger.warning(f"Could not seed defaults: {e}")

    logger.info("Starting Telegram bot...")

    while True:
        try:
            app = build_app()
            app.add_error_handler(error_handler)
            app.run_polling(
                allowed_updates=Update.ALL_TYPES,
                drop_pending_updates=True,
                timeout=30,          # 30-second long-poll for PythonAnywhere
            )
            # run_polling() returned cleanly (SIGTERM / SIGINT) — exit the loop
            logger.info("Bot stopped cleanly.")
            break
        except (KeyboardInterrupt, SystemExit):
            logger.info("Bot received stop signal. Exiting.")
            break
        except Exception as e:
            logger.error(
                f"Bot crashed unexpectedly: {e}. "
                "Waiting 10 seconds before reconnecting...",
                exc_info=True,
            )
            time.sleep(10)


if __name__ == "__main__":
    main()
