import asyncio
import logging
import os
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove,
)
from telegram.ext import (
    ContextTypes, ConversationHandler,
)
from bot.database import (
    get_setting, save_registration, get_random_ticket, update_ticket_shown,
    get_registration_by_user, get_recent_user_ticket, save_user_ticket,
)
from bot.states import NAME, PHONE, EMAIL, Q1, Q2

logger = logging.getLogger(__name__)
ADMIN_ID = int(os.environ["ADMIN_ID"])


# ──────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────

def _load_existing_reg(context: ContextTypes.DEFAULT_TYPE, user_id: str) -> dict | None:
    """Look up and cache the user's existing registration in user_data."""
    if "existing_reg" not in context.user_data:
        try:
            context.user_data["existing_reg"] = get_registration_by_user(str(user_id))
        except Exception as e:
            logger.warning(f"Could not fetch registration for {user_id}: {e}")
            context.user_data["existing_reg"] = None
    return context.user_data["existing_reg"]


def _seed_user_data_from_reg(context: ContextTypes.DEFAULT_TYPE, reg: dict) -> None:
    """Populate user_data from an existing registration record."""
    context.user_data["name"] = reg.get("name", "")
    context.user_data["phone"] = reg.get("phone", "")
    context.user_data["email"] = reg.get("email", "")
    context.user_data["reg_id"] = reg.get("id")


# ──────────────────────────────────────────────
# Start / Main Menu
# ──────────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    # Reset per-session state but preserve existing_reg so we re-check DB only once
    context.user_data.pop("section", None)
    context.user_data.pop("existing_reg", None)   # force fresh DB check on /start

    # Pre-fetch the registration so section_callback can act immediately
    user_id = str(update.effective_user.id)
    _load_existing_reg(context, user_id)

    welcome = get_setting("welcome_text", "Welcome!")
    await update.message.reply_text(welcome, parse_mode="Markdown")
    await send_fixed_section(update, context)
    await send_free_section(update, context)


async def send_fixed_section(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = get_setting("fixed_ticket_text", "Fixed Ticket section.")
    image_url = get_setting("fixed_ticket_teaser_image", "")
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔒 Unlock 100% Fixed Ticket", callback_data="section:fixed")]
    ])
    if image_url:
        await update.message.reply_photo(
            photo=image_url,
            caption=text,
            parse_mode="Markdown",
            reply_markup=keyboard,
        )
    else:
        await update.message.reply_text(text, parse_mode="Markdown", reply_markup=keyboard)


async def send_free_section(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = get_setting("free_trial_text", "Free Trial section.")
    image_url = get_setting("free_trial_teaser_image", "")
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("🎁 Get Free Trial Now", callback_data="section:free")]
    ])
    if image_url:
        await update.message.reply_photo(
            photo=image_url,
            caption=text,
            parse_mode="Markdown",
            reply_markup=keyboard,
        )
    else:
        await update.message.reply_text(text, parse_mode="Markdown", reply_markup=keyboard)


# ──────────────────────────────────────────────
# Section Selection — with persistent registration check
# ──────────────────────────────────────────────

async def section_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    section = query.data.split(":")[1]
    context.user_data["section"] = section

    user_id = str(query.from_user.id)
    existing = _load_existing_reg(context, user_id)

    if existing:
        # User is already registered — load their data and skip all registration questions
        _seed_user_data_from_reg(context, existing)

        if section == "fixed":
            # Jump straight to the congrats + unlock button
            return await _show_fixed_congrats(query, context)
        else:
            # Jump straight to tasks (skip name/phone/email/questionnaire)
            return await _show_free_tasks(query, context)

    # ── New user: start registration ──
    await query.message.reply_text(
        "📝 Let's get you registered!\n\nFirst, what is your *Full Name*?",
        parse_mode="Markdown",
    )
    return NAME


async def _show_fixed_congrats(query, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Send congrats + direct WhatsApp/DM link for returning fixed-ticket users."""
    congrats = get_setting("fixed_congrats_text", "Registration complete! Tap below to contact admin.")
    whatsapp_link = get_setting("whatsapp_link", "https://wa.me/1234567890")
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📲 Contact Admin Now", url=whatsapp_link)]
    ])
    await query.message.reply_text(congrats, parse_mode="Markdown", reply_markup=keyboard)
    return ConversationHandler.END


async def _show_free_tasks(query, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Send tasks + T&C for returning free-trial users (skip registration)."""
    tg_link = get_setting("tg_channel_link", "https://t.me/yourchannel")
    video_link = get_setting("video_link", "https://youtu.be/example")
    app_link = get_setting("app_link", "https://example.com/app")

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📢 Join Telegram Channel", url=tg_link)],
        [InlineKeyboardButton("🎥 Watch Video", url=video_link)],
        [InlineKeyboardButton("📲 Download App", url=app_link)],
        [InlineKeyboardButton("✅ I've Completed All Steps", callback_data="tasks:done")],
    ])
    await query.message.reply_text(
        "🎯 *Almost there!*\n\n"
        "Complete these 3 quick steps to claim your Free Trial:",
        parse_mode="Markdown",
        reply_markup=keyboard,
    )
    return Q2


# ──────────────────────────────────────────────
# Registration Flow — only reached for new users
# ──────────────────────────────────────────────

async def get_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    name = update.message.text.strip()
    if not name:
        await update.message.reply_text("Please enter your full name.")
        return NAME
    context.user_data["name"] = name

    contact_button = KeyboardButton("📱 Share My Phone Number", request_contact=True)
    markup = ReplyKeyboardMarkup([[contact_button]], resize_keyboard=True, one_time_keyboard=True)
    await update.message.reply_text(
        f"Thanks, *{name}*! 👋\n\nNow please share your phone number:",
        parse_mode="Markdown",
        reply_markup=markup,
    )
    return PHONE


async def get_phone(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.message.contact:
        phone = update.message.contact.phone_number
    elif update.message.text:
        phone = update.message.text.strip()
    else:
        await update.message.reply_text("Please share your phone number.")
        return PHONE

    context.user_data["phone"] = phone
    await update.message.reply_text(
        "📧 Great! Now enter your *Email Address*:",
        parse_mode="Markdown",
        reply_markup=ReplyKeyboardRemove(),
    )
    return EMAIL


async def get_email(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    email = update.message.text.strip()
    if "@" not in email:
        await update.message.reply_text("Please enter a valid email address.")
        return EMAIL
    context.user_data["email"] = email

    section = context.user_data.get("section", "fixed")
    q_key = "q1_fixed" if section == "fixed" else "q1_free"
    q1 = get_setting(q_key, "Tell us about yourself:")
    await update.message.reply_text(f"❓ {q1}")
    return Q1


async def get_q1(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["q1"] = update.message.text.strip()
    section = context.user_data.get("section", "fixed")
    q_key = "q2_fixed" if section == "fixed" else "q2_free"
    q2 = get_setting(q_key, "One more question:")
    await update.message.reply_text(f"❓ {q2}")
    return Q2


async def get_q2(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["q2"] = update.message.text.strip()
    section = context.user_data.get("section", "fixed")

    if section == "free":
        return await start_free_trial_tasks(update, context)
    else:
        return await complete_fixed_registration(update, context)


# ──────────────────────────────────────────────
# Free Trial — Tasks & Terms
# ──────────────────────────────────────────────

async def start_free_trial_tasks(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    tg_link = get_setting("tg_channel_link", "https://t.me/yourchannel")
    video_link = get_setting("video_link", "https://youtu.be/example")
    app_link = get_setting("app_link", "https://example.com/app")

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📢 Join Telegram Channel", url=tg_link)],
        [InlineKeyboardButton("🎥 Watch Video", url=video_link)],
        [InlineKeyboardButton("📲 Download App", url=app_link)],
        [InlineKeyboardButton("✅ I've Completed All Steps", callback_data="tasks:done")],
    ])
    await update.message.reply_text(
        "🎯 *Almost there!*\n\n"
        "Complete these 3 quick steps to claim your Free Trial:",
        parse_mode="Markdown",
        reply_markup=keyboard,
    )
    return Q2


async def tasks_done_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    terms = get_setting("terms_text", "Do you accept the Terms & Conditions?")
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Accept", callback_data="terms:accept"),
         InlineKeyboardButton("❌ Decline", callback_data="terms:decline")],
    ])
    await query.message.reply_text(terms, parse_mode="Markdown", reply_markup=keyboard)
    return Q2


async def terms_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    decision = query.data.split(":")[1]

    if decision == "decline":
        await query.message.reply_text(
            "No problem! You've been redirected to our Fixed Ticket section. 👇"
        )
        context.user_data["section"] = "fixed"
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("🔒 Unlock 100% Fixed Ticket", callback_data="section:fixed")]
        ])
        await query.message.reply_text(
            get_setting("fixed_ticket_text", "Fixed Ticket section."),
            parse_mode="Markdown",
            reply_markup=keyboard,
        )
        return ConversationHandler.END

    # Check if this is a returning user (already registered) accepting T&C
    existing = context.user_data.get("existing_reg")
    if existing:
        # They already have a registration — just show congrats + unlock
        congrats = get_setting("congratulations_text", "Congratulations! Tap UNLOCK BETSLIP.")
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("🔓 UNLOCK BETSLIP", callback_data="unlock:betslip")]
        ])
        await query.message.reply_text(congrats, parse_mode="Markdown", reply_markup=keyboard)
        return ConversationHandler.END

    return await complete_free_registration(query, context)


# ──────────────────────────────────────────────
# Complete Registrations
# ──────────────────────────────────────────────

async def complete_fixed_registration(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user = update.message.from_user
    reg = save_registration(
        user_id=str(user.id),
        name=context.user_data.get("name", ""),
        phone=context.user_data.get("phone", ""),
        email=context.user_data.get("email", ""),
        reg_type="fixed",
    )
    context.user_data["reg_id"] = reg.get("id")
    context.user_data["reg_type"] = "fixed"
    # Cache the new registration so re-entry is immediate from now on
    context.user_data["existing_reg"] = reg

    await notify_admin(context, user, context.user_data, "Fixed Ticket")

    congrats = get_setting("fixed_congrats_text", "Registration complete! Tap below to contact admin.")
    whatsapp_link = get_setting("whatsapp_link", "https://wa.me/1234567890")
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📲 Contact Admin Now", url=whatsapp_link)]
    ])
    await update.message.reply_text(congrats, parse_mode="Markdown", reply_markup=keyboard)
    return ConversationHandler.END


async def complete_free_registration(query, context: ContextTypes.DEFAULT_TYPE) -> int:
    user = query.from_user
    reg = save_registration(
        user_id=str(user.id),
        name=context.user_data.get("name", ""),
        phone=context.user_data.get("phone", ""),
        email=context.user_data.get("email", ""),
        reg_type="free_trial",
    )
    context.user_data["reg_id"] = reg.get("id")
    context.user_data["reg_type"] = "free_trial"
    # Cache the new registration so re-entry is immediate from now on
    context.user_data["existing_reg"] = reg

    await notify_admin(context, user, context.user_data, "Free Trial")

    congrats = get_setting("congratulations_text", "Congratulations! Tap UNLOCK BETSLIP.")
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔓 UNLOCK BETSLIP", callback_data="unlock:betslip")]
    ])
    await query.message.reply_text(congrats, parse_mode="Markdown", reply_markup=keyboard)
    return ConversationHandler.END


# ──────────────────────────────────────────────
# Betslip Reveal — Secure 5-Second Vanish
# ──────────────────────────────────────────────

async def unlock_betslip(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer("🔓 Unlocking your betslip...", show_alert=False)

    user_id = str(query.from_user.id)

    # ── Ticket Lock: check for an existing assignment within the last 24 hours ──
    locked = get_recent_user_ticket(user_id)

    if locked:
        # Already viewed today — block with a popup alert, do not show image
        await query.answer(
            "❌ You have already viewed your betslip for today! "
            "Upgrade to VIP for unlimited access.",
            show_alert=True,
        )
        return

    else:
        # No active lock — pick a fresh random ticket and record the assignment
        ticket = get_random_ticket()
        if not ticket:
            await query.message.reply_text(
                "⚠️ No betslips available right now. Please contact admin.",
            )
            return
        image_url = ticket["image_url"]
        ticket_ref = f"ticket#{ticket['id']}"
        save_user_ticket(user_id, ticket["id"], image_url)
        logger.info(f"User {user_id} assigned new ticket {ticket_ref}")

    # Log the ticket against the registration record
    reg_id = context.user_data.get("reg_id")
    if reg_id:
        update_ticket_shown(reg_id, ticket_ref)

    try:
        sent = await query.message.reply_photo(
            photo=image_url,
            caption="🎯 *Your Betslip — Disappears in 5 seconds!*",
            parse_mode="Markdown",
            protect_content=True,
        )
    except Exception as e:
        logger.error(f"Failed to send betslip image: {e}")
        await query.message.reply_text("⚠️ Error sending betslip. Contact admin.")
        return

    await asyncio.sleep(5)

    try:
        await sent.delete()
    except Exception:
        pass

    whatsapp_link = get_setting("whatsapp_link", "https://wa.me/1234567890")
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📩 Review Betslip with Admin", url=whatsapp_link)]
    ])
    review_text = get_setting(
        "review_text",
        "📩 *Review your Betslip*\n\nContact our admin for support or to place your stake."
    )
    await query.message.reply_text(review_text, parse_mode="Markdown", reply_markup=keyboard)


# ──────────────────────────────────────────────
# Admin Notification
# ──────────────────────────────────────────────

async def notify_admin(context: ContextTypes.DEFAULT_TYPE, user, data: dict, reg_type: str) -> None:
    try:
        text = (
            f"🔔 *New Registration — {reg_type}*\n\n"
            f"👤 Name: {data.get('name', 'N/A')}\n"
            f"📱 Phone: {data.get('phone', 'N/A')}\n"
            f"📧 Email: {data.get('email', 'N/A')}\n"
            f"🆔 Telegram ID: `{user.id}`\n"
            f"👤 Username: @{user.username or 'N/A'}\n"
            f"📋 Q1: {data.get('q1', 'N/A')}\n"
            f"📋 Q2: {data.get('q2', 'N/A')}"
        )
        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=text,
            parse_mode="Markdown",
        )
    except Exception as e:
        logger.error(f"Failed to notify admin: {e}")


# ──────────────────────────────────────────────
# Cancel
# ──────────────────────────────────────────────

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(
        "Registration cancelled. Type /start to begin again.",
        reply_markup=ReplyKeyboardRemove(),
    )
    context.user_data.clear()
    return ConversationHandler.END
