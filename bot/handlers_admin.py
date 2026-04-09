import logging
import os
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
)
from telegram.ext import ContextTypes, ConversationHandler

from bot.database import (
    get_all_settings, set_setting,
    get_all_tickets, add_ticket, remove_ticket,
    get_recent_registrations, clear_user_ticket,
)

logger = logging.getLogger(__name__)
ADMIN_ID = int(os.environ["ADMIN_ID"])

ADMIN_MAIN = 0
ADMIN_EDIT_KEY = 10
ADMIN_EDIT_VALUE = 11
ADMIN_ADD_TICKET = 20
ADMIN_REMOVE_TICKET = 21

# Settings keys that accept an image (photo or URL)
IMAGE_KEYS = {"fixed_ticket_teaser_image", "free_trial_teaser_image"}


def admin_only(func):
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        user_id = update.effective_user.id if update.effective_user else None
        if user_id != ADMIN_ID:
            if update.message:
                await update.message.reply_text("⛔ Access denied.")
            elif update.callback_query:
                await update.callback_query.answer("⛔ Access denied.", show_alert=True)
            return ConversationHandler.END
        return await func(update, context, *args, **kwargs)
    return wrapper


# ──────────────────────────────────────────────
# Admin Main Menu
# ──────────────────────────────────────────────

@admin_only
async def admin_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("✏️ Edit Bot Texts", callback_data="admin:edit_texts")],
        [InlineKeyboardButton("🖼️ Edit Links & Images", callback_data="admin:edit_links")],
        [InlineKeyboardButton("🎟️ Manage Tickets", callback_data="admin:tickets")],
        [InlineKeyboardButton("📋 Recent Registrations", callback_data="admin:registrations")],
        [InlineKeyboardButton("❌ Close", callback_data="admin:close")],
    ])
    text = "🛠️ *Admin Panel*\n\nSelect an option:"
    if update.message:
        await update.message.reply_text(text, parse_mode="Markdown", reply_markup=keyboard)
    else:
        await update.callback_query.message.reply_text(text, parse_mode="Markdown", reply_markup=keyboard)
    return ADMIN_MAIN


# ──────────────────────────────────────────────
# Admin Callbacks — Main Router
# ──────────────────────────────────────────────

@admin_only
async def admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    action = query.data

    if action == "admin:edit_texts":
        return await show_text_settings(query, context)
    elif action == "admin:edit_links":
        return await show_link_settings(query, context)
    elif action == "admin:tickets":
        return await show_tickets(query, context)
    elif action == "admin:registrations":
        return await show_registrations(query, context)
    elif action == "admin:close":
        await query.message.reply_text("Admin panel closed.")
        return ConversationHandler.END
    elif action.startswith("admin:edit:"):
        key = action.split("admin:edit:")[1]
        context.user_data["edit_key"] = key
        current = get_all_settings().get(key, "")
        if key in IMAGE_KEYS:
            prompt = (
                f"🖼️ Editing: `{key}`\n\n"
                "Send a *photo* directly, or send a URL as text:"
            )
        else:
            short = current[:200] + ("..." if len(current) > 200 else "")
            prompt = f"✏️ Editing: `{key}`\n\nCurrent value:\n_{short}_\n\nSend the new value:"
        await query.message.reply_text(prompt, parse_mode="Markdown")
        return ADMIN_EDIT_VALUE
    elif action == "admin:add_ticket":
        await query.message.reply_text(
            "🖼️ *Add Ticket Image*\n\n"
            "Send a *photo* directly from your phone/gallery,\n"
            "or send an image *URL* as text.",
            parse_mode="Markdown",
        )
        return ADMIN_ADD_TICKET
    elif action.startswith("admin:remove_ticket:"):
        ticket_id = int(action.split("admin:remove_ticket:")[1])
        remove_ticket(ticket_id)
        await query.message.reply_text(f"✅ Ticket #{ticket_id} removed.")
        return await show_tickets(query, context)
    elif action == "admin:back":
        return await admin_start(update, context)

    return ADMIN_MAIN


async def show_text_settings(query, context) -> int:
    text_keys = [
        "welcome_text", "fixed_ticket_text", "free_trial_text",
        "terms_text", "congratulations_text", "fixed_congrats_text", "review_text",
        "q1_fixed", "q2_fixed", "q1_free", "q2_free",
    ]
    buttons = [
        [InlineKeyboardButton(f"✏️ {k}", callback_data=f"admin:edit:{k}")]
        for k in text_keys
    ]
    buttons.append([InlineKeyboardButton("⬅️ Back", callback_data="admin:back")])
    await query.message.reply_text(
        "✏️ *Edit Bot Texts*\n\nChoose which text to edit:",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(buttons),
    )
    return ADMIN_MAIN


async def show_link_settings(query, context) -> int:
    link_keys = ["tg_channel_link", "video_link", "app_link", "whatsapp_link", "admin_dm_link"]
    image_keys_list = ["fixed_ticket_teaser_image", "free_trial_teaser_image"]
    buttons = [
        [InlineKeyboardButton(f"🔗 {k}", callback_data=f"admin:edit:{k}")]
        for k in link_keys
    ]
    for k in image_keys_list:
        buttons.append([InlineKeyboardButton(f"🖼️ {k}", callback_data=f"admin:edit:{k}")])
    buttons.append([InlineKeyboardButton("⬅️ Back", callback_data="admin:back")])
    await query.message.reply_text(
        "🔗 *Edit Links & Images*\n\nFor teaser images, you can send a photo directly.",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(buttons),
    )
    return ADMIN_MAIN


async def show_tickets(query, context) -> int:
    tickets = get_all_tickets()
    lines = ["🎟️ *Ticket Pool*\n"]
    buttons = []

    if tickets:
        for t in tickets:
            label = t['image_url'][:40] + "..." if len(t['image_url']) > 40 else t['image_url']
            lines.append(f"• ID `{t['id']}`: `{label}`")
            buttons.append([
                InlineKeyboardButton(f"🗑️ Remove #{t['id']}", callback_data=f"admin:remove_ticket:{t['id']}")
            ])
    else:
        lines.append("_No tickets in the pool yet._")

    buttons.append([InlineKeyboardButton("➕ Add Ticket Image", callback_data="admin:add_ticket")])
    buttons.append([InlineKeyboardButton("⬅️ Back", callback_data="admin:back")])

    await query.message.reply_text(
        "\n".join(lines),
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(buttons),
    )
    return ADMIN_MAIN


async def show_registrations(query, context) -> int:
    regs = get_recent_registrations(limit=10)
    if not regs:
        await query.message.reply_text("📋 No registrations yet.")
        return ADMIN_MAIN

    lines = ["📋 *Recent Registrations (last 10)*\n"]
    for r in regs:
        created = r.get("created_at", "")[:10]
        lines.append(
            f"• `{r['name']}` | {r['type']} | {created}\n"
            f"  📱 {r['phone']} | 📧 {r['email']}\n"
            f"  🎟️ {r.get('ticket_shown') or 'Not revealed'}"
        )

    await query.message.reply_text(
        "\n".join(lines),
        parse_mode="Markdown",
    )
    return ADMIN_MAIN


# ──────────────────────────────────────────────
# Edit Value State — handles text AND photos
# ──────────────────────────────────────────────

@admin_only
async def admin_receive_edit_value(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    key = context.user_data.get("edit_key")
    if not key:
        await update.message.reply_text("Error: no key selected. Use /admin to restart.")
        return ConversationHandler.END

    # Photo sent for an image setting
    if update.message.photo:
        if key not in IMAGE_KEYS:
            await update.message.reply_text(
                "⚠️ This field only accepts text. Please send a text value."
            )
            return ADMIN_EDIT_VALUE
        file_id = update.message.photo[-1].file_id  # largest resolution
        set_setting(key, file_id)
        await update.message.reply_text(
            f"✅ `{key}` updated with your photo!",
            parse_mode="Markdown",
        )
        context.user_data.pop("edit_key", None)
        return await _back_to_admin(update, context)

    # Text value (URL or plain text)
    new_value = update.message.text.strip()
    set_setting(key, new_value)
    await update.message.reply_text(
        f"✅ `{key}` updated successfully!",
        parse_mode="Markdown",
    )
    context.user_data.pop("edit_key", None)
    return await _back_to_admin(update, context)


# ──────────────────────────────────────────────
# Add Ticket State — handles photo AND URL text
# ──────────────────────────────────────────────

@admin_only
async def admin_receive_ticket(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    # Photo sent directly
    if update.message.photo:
        file_id = update.message.photo[-1].file_id
        ticket = add_ticket(file_id)
        await update.message.reply_text(
            f"✅ Ticket photo added with ID `{ticket.get('id', '?')}`!",
            parse_mode="Markdown",
        )
        return await _back_to_admin(update, context)

    # URL sent as text
    if update.message.text:
        url = update.message.text.strip()
        if not url.startswith("http"):
            await update.message.reply_text(
                "⚠️ Please send a *photo* directly, or a valid URL starting with http:// or https://",
                parse_mode="Markdown",
            )
            return ADMIN_ADD_TICKET
        ticket = add_ticket(url)
        await update.message.reply_text(
            f"✅ Ticket URL added with ID `{ticket.get('id', '?')}`!",
            parse_mode="Markdown",
        )
        return await _back_to_admin(update, context)

    await update.message.reply_text(
        "⚠️ Please send a *photo* or a URL.",
        parse_mode="Markdown",
    )
    return ADMIN_ADD_TICKET


async def _back_to_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("🛠️ Back to Admin Panel", callback_data="admin:back")]
    ])
    await update.message.reply_text("What would you like to do next?", reply_markup=keyboard)
    return ADMIN_MAIN


@admin_only
async def admin_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("Admin session closed. Use /admin to reopen.")
    return ConversationHandler.END


# ──────────────────────────────────────────────
# /cleartick — Admin manually resets a user's ticket lock
# ──────────────────────────────────────────────

@admin_only
async def admin_clear_ticket(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Usage: /cleartick <telegram_user_id>"""
    args = context.args
    if not args:
        await update.message.reply_text(
            "Usage: `/cleartick <telegram_user_id>`\n\n"
            "Example: `/cleartick 123456789`\n\n"
            "This resets the 24-hour ticket lock for that user so they receive a fresh ticket next time.",
            parse_mode="Markdown",
        )
        return

    target_id = args[0].strip()
    try:
        deleted = clear_user_ticket(target_id)
        if deleted > 0:
            await update.message.reply_text(
                f"✅ Ticket lock cleared for user `{target_id}`.\n"
                f"They will receive a fresh random ticket on their next unlock.",
                parse_mode="Markdown",
            )
        else:
            await update.message.reply_text(
                f"ℹ️ No active ticket lock found for user `{target_id}`.",
                parse_mode="Markdown",
            )
    except Exception as e:
        logger.error(f"Error clearing ticket for {target_id}: {e}")
        await update.message.reply_text(f"⚠️ Error: {e}")
