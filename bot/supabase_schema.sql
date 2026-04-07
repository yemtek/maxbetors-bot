-- Run this in your Supabase SQL Editor to create the required tables

-- Settings table: stores all bot texts, links, and config
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL DEFAULT ''
);

-- Tickets table: pool of betslip images for the reveal
CREATE TABLE IF NOT EXISTS tickets (
    id        SERIAL PRIMARY KEY,
    image_url TEXT NOT NULL
);

-- Registrations table: logs every user who registers
CREATE TABLE IF NOT EXISTS registrations (
    id            SERIAL PRIMARY KEY,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    user_id       TEXT NOT NULL,
    name          TEXT NOT NULL DEFAULT '',
    phone         TEXT NOT NULL DEFAULT '',
    email         TEXT NOT NULL DEFAULT '',
    type          TEXT NOT NULL DEFAULT 'fixed',
    ticket_shown  TEXT NOT NULL DEFAULT ''
);

-- Enable Row Level Security (RLS) and allow service role full access
ALTER TABLE settings      ENABLE ROW LEVEL SECURITY;
ALTER TABLE tickets       ENABLE ROW LEVEL SECURITY;
ALTER TABLE registrations ENABLE ROW LEVEL SECURITY;

-- Allow all operations for service_role (your bot uses the service key)
CREATE POLICY "service_role_all" ON settings      FOR ALL USING (true);
CREATE POLICY "service_role_all" ON tickets       FOR ALL USING (true);
CREATE POLICY "service_role_all" ON registrations FOR ALL USING (true);
