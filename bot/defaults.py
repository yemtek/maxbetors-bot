DEFAULT_SETTINGS = {
    "welcome_text": (
        "Welcome! Choose a section below to get started."
    ),
    "fixed_ticket_text": (
        "🏆 *Fixed Ticket — 100% Guaranteed Win*\n\n"
        "Our expert analysts have locked in a FIXED match result.\n"
        "This is not a prediction — it is a secured outcome.\n\n"
        "Tap the button below to unlock your Fixed Ticket."
    ),
    "fixed_ticket_teaser_image": "",
    "free_trial_text": (
        "🎁 *Free Trial Betslip*\n\n"
        "Get a taste of our winning picks — absolutely FREE.\n"
        "Complete a few quick steps to claim your free betslip."
    ),
    "free_trial_teaser_image": "",
    "q1_fixed": "How did you hear about us?",
    "q2_fixed": "What is your preferred betting platform?",
    "q1_free": "What sports do you bet on?",
    "q2_free": "How long have you been sports betting?",
    "tg_channel_link": "https://t.me/yourchannel",
    "video_link": "https://youtu.be/example",
    "app_link": "https://example.com/app",
    "whatsapp_link": "https://wa.me/1234567890",
    "admin_dm_link": "https://t.me/yourusername",
    "terms_text": (
        "📋 *Terms & Conditions*\n\n"
        "By accepting you agree to:\n"
        "• Keep this information strictly confidential.\n"
        "• Not share or forward any content from this service.\n"
        "• Use this information at your own financial risk.\n"
        "• You are 18+ years of age.\n\n"
        "Do you accept these terms?"
    ),
    "congratulations_text": (
        "🎉 *Congratulations!*\n\n"
        "You have successfully claimed your Free Trial Betslip.\n"
        "Tap *UNLOCK BETSLIP* below to reveal your pick.\n\n"
        "⚠️ The betslip will vanish in *5 seconds* — stay ready!"
    ),
    "fixed_congrats_text": (
        "✅ *Registration Complete!*\n\n"
        "Thank you for registering for our Fixed Ticket service.\n"
        "Tap *UNLOCK BETSLIP* below to reveal your secured pick.\n\n"
        "⚠️ The betslip will vanish in *5 seconds* — stay ready!"
    ),
    "review_text": (
        "📩 *Review your Betslip*\n\n"
        "Tap below to message our admin directly for support or to place your stake."
    ),
}


def seed_defaults() -> None:
    from bot.database import get_all_settings, set_setting
    existing = get_all_settings()
    for key, value in DEFAULT_SETTINGS.items():
        if key not in existing:
            set_setting(key, value)
