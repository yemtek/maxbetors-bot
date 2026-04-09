import os
from supabase import create_client, Client

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_KEY"]

_client: Client | None = None


def get_client() -> Client:
    global _client
    if _client is None:
        _client = create_client(SUPABASE_URL, SUPABASE_KEY)
    return _client


def get_setting(key: str, default: str = "") -> str:
    try:
        res = get_client().table("settings").select("value").eq("key", key).execute()
        if res.data:
            return res.data[0]["value"]
    except Exception:
        pass
    return default


def set_setting(key: str, value: str) -> None:
    client = get_client()
    existing = client.table("settings").select("key").eq("key", key).execute()
    if existing.data:
        client.table("settings").update({"value": value}).eq("key", key).execute()
    else:
        client.table("settings").insert({"key": key, "value": value}).execute()


def get_all_settings() -> dict:
    res = get_client().table("settings").select("key,value").execute()
    return {row["key"]: row["value"] for row in res.data} if res.data else {}


def get_random_ticket() -> dict | None:
    res = get_client().table("tickets").select("id,image_url").execute()
    if not res.data:
        return None
    import random
    return random.choice(res.data)


def get_all_tickets() -> list:
    res = get_client().table("tickets").select("id,image_url").execute()
    return res.data or []


def add_ticket(image_url: str) -> dict:
    res = get_client().table("tickets").insert({"image_url": image_url}).execute()
    return res.data[0] if res.data else {}


def remove_ticket(ticket_id: int) -> None:
    get_client().table("tickets").delete().eq("id", ticket_id).execute()


def save_registration(user_id: str, name: str, phone: str, email: str,
                      reg_type: str, ticket_shown: str = "") -> dict:
    data = {
        "user_id": user_id,
        "name": name,
        "phone": phone,
        "email": email,
        "type": reg_type,
        "ticket_shown": ticket_shown,
    }
    res = get_client().table("registrations").insert(data).execute()
    return res.data[0] if res.data else {}


def update_ticket_shown(reg_id: int, ticket_shown: str) -> None:
    get_client().table("registrations").update(
        {"ticket_shown": ticket_shown}
    ).eq("id", reg_id).execute()


def get_registration_by_user(user_id: str) -> dict | None:
    """Return the most recent registration for a user, or None if not found."""
    res = (
        get_client()
        .table("registrations")
        .select("id,user_id,name,phone,email,type,ticket_shown")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    return res.data[0] if res.data else None


def get_recent_user_ticket(user_id: str) -> dict | None:
    """Return the ticket assigned to this user in the last 24 hours, or None."""
    from datetime import datetime, timedelta, timezone
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    res = (
        get_client()
        .table("user_tickets")
        .select("id,user_id,ticket_id,image_url,assigned_at")
        .eq("user_id", user_id)
        .gte("assigned_at", cutoff)
        .order("assigned_at", desc=True)
        .limit(1)
        .execute()
    )
    return res.data[0] if res.data else None


def save_user_ticket(user_id: str, ticket_id: int, image_url: str) -> dict:
    """Assign a ticket to a user, replacing any old assignment."""
    client = get_client()
    # Remove any previous assignments for this user so only one record exists
    client.table("user_tickets").delete().eq("user_id", user_id).execute()
    res = client.table("user_tickets").insert({
        "user_id": user_id,
        "ticket_id": ticket_id,
        "image_url": image_url,
    }).execute()
    return res.data[0] if res.data else {}


def clear_user_ticket(user_id: str) -> int:
    """Admin: delete all ticket assignments for a user. Returns rows deleted."""
    res = (
        get_client()
        .table("user_tickets")
        .delete()
        .eq("user_id", user_id)
        .execute()
    )
    return len(res.data) if res.data else 0


def get_recent_registrations(limit: int = 10) -> list:
    res = (
        get_client()
        .table("registrations")
        .select("id,created_at,user_id,name,phone,email,type,ticket_shown")
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )
    return res.data or []
