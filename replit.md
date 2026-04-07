# Workspace

## Overview

pnpm workspace monorepo using TypeScript, plus a Python Telegram Bot service.

## Stack

- **Monorepo tool**: pnpm workspaces
- **Node.js version**: 24
- **Package manager**: pnpm
- **TypeScript version**: 5.9
- **API framework**: Express 5
- **Database (JS)**: PostgreSQL + Drizzle ORM
- **Validation**: Zod (`zod/v4`), `drizzle-zod`
- **API codegen**: Orval (from OpenAPI spec)
- **Build**: esbuild (CJS bundle)

## Telegram Bot (`bot/`)

A Python Telegram bot built with `python-telegram-bot` + `supabase-py`.

### Entry Point

```
python -m bot.main
```

### Key Files

- `bot/main.py` — Application entry, registers all handlers
- `bot/handlers_user.py` — User flow: start, registration, betslip reveal
- `bot/handlers_admin.py` — Admin panel: edit texts/links, manage tickets, view registrations
- `bot/database.py` — All Supabase queries (settings, tickets, registrations)
- `bot/defaults.py` — Default settings seeded on first run
- `bot/states.py` — ConversationHandler state constants
- `bot/supabase_schema.sql` — SQL to run in Supabase dashboard to create tables

### Required Secrets

- `TELEGRAM_BOT_TOKEN` — from @BotFather
- `SUPABASE_URL` — Supabase project URL
- `SUPABASE_KEY` — Supabase service role key
- `ADMIN_ID` — Telegram user ID of the bot owner (integer)

### Supabase Tables

- `settings (key text PK, value text)` — bot texts, links, images
- `tickets (id serial PK, image_url text)` — betslip image pool
- `registrations (id, created_at, user_id, name, phone, email, type, ticket_shown)` — user logs

### Features

- Fixed Ticket & Free Trial dual-section sales funnel
- ConversationHandler registration: name → phone (contact button) → email → 2 questionnaire Qs
- Free Trial: task links (TG channel, video, app) + T&C accept/decline
- 5-second vanishing betslip reveal with `protect_content=True`
- Admin panel (`/admin`): edit all texts/links, manage ticket pool, view registrations
- Admin gets notified on every registration

## Key Commands

- `pnpm run typecheck` — full typecheck across all packages
- `pnpm run build` — typecheck + build all packages
- `pnpm --filter @workspace/api-spec run codegen` — regenerate API hooks and Zod schemas from OpenAPI spec
- `pnpm --filter @workspace/db run push` — push DB schema changes (dev only)
- `pnpm --filter @workspace/api-server run dev` — run API server locally

See the `pnpm-workspace` skill for workspace structure, TypeScript setup, and package details.
