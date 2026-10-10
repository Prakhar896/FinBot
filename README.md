# FinBot

FinBot is a personal expense tracker with two front ends sharing one backend:

- A **Discord bot** (DM-only) for quickly logging and checking expenses on the go.
- A **FastAPI web dashboard** for browsing, charting, filtering, and editing expense history.

Both halves run in **one Python process** — the FastAPI app starts the Discord bot as a
background task on the same `asyncio` event loop — and both read/write the same data:
a single JSON document ("fragment") persisted via a self-hosted service called
**DataServer**, accessed through the vendored `CloudFragment` client
([app/dataserver_client.py](app/dataserver_client.py)). There is no database beyond this
one fragment; every mutation reads the whole document, changes it in memory, and writes
the whole document back, guarded by a single `asyncio.Lock` since the bot and the API can
both trigger writes concurrently.

## 1. One-time setup

### 1.1 Create the Discord application (user-installable app)

1. Go to the [Discord Developer Portal](https://discord.com/developers/applications) and create a new application.
2. Under **Installation**, enable **User Install** and disable **Guild Install** — FinBot is DM-only and meant to be installed to your own Discord account, not added to a server.
3. Under **Bot**, create a bot user and copy the **bot token** — this goes in `DISCORD_BOT_TOKEN`.
4. No privileged gateway intents are required (FinBot uses slash commands only, no message content access).
5. Install the app to your own account from the **Installation** page's generated install link, then message the bot at least once in DMs (required so Discord lets it DM you first for OTP delivery).

### 1.2 Request a DataServer fragment

FinBot's entire database is one DataServer fragment. Request one with the vendored client:

```python
from app.dataserver_client import CloudFragment

frag = CloudFragment(apiKey="<your DataServer API key>")
frag.secret = "some-secret-with-1-number"   # 6-20 chars, letters + numbers
frag.reason = "FinBot personal expense tracker"
print(frag.request())   # prints the new fragment ID, or an ERROR: ... string
```

The printed fragment ID needs to be **approved by the DataServer maintainer** out-of-band
before `read()`/`write()` calls will succeed. Once approved, put the fragment ID and the
secret you chose into `.env` (`DATASERVER_FRAGMENT_ID`, `DATASERVER_SECRET`).

### 1.3 Fill in `.env`

Copy `.env.example` to `.env` and fill in the values described above, plus:

- `BASE_URL` — the public URL FinBot is deployed at (docs/reference only; not used to provision anything).
- `OTP_TTL_MINUTES` / `SESSION_TTL_HOURS` — auth TTLs (defaults: 15 / 3).

## 2. Running locally

```bash
python -m venv virt
source virt/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then fill it in
uvicorn app.main:app --reload
```

The dashboard is at `http://localhost:8000/`. The bot logs in and starts syncing its
slash commands automatically as part of FastAPI's startup.

## 3. Running via Docker

```bash
docker build -t finbot .
docker run -p 8000:8000 --env-file .env finbot
```

This is a single container running a single `uvicorn` process on one port, intended to
sit behind a reverse proxy terminating TLS for `finbot.prakhar.app`.

## 4. Bot command reference

All commands are DM-only slash commands (`/`) — FinBot is installed as a user app, not
added to any server.

| Command | Description |
|---|---|
| `/register currency timezone` | First-time setup — sets your preferred currency and timezone. Required before any other command works. |
| `/add amount [category] [location] [date] [time] [currency]` | Log a new expense. `date`/`time` default to now in your local timezone; `currency` defaults to your profile currency. |
| `/recent range` | View recent expenses (`day`, `week`, or `month`), times shown in your local timezone. |
| `/mtd` | Month-to-date total (grouped by currency) plus a per-category breakdown. |
| `/profile [currency] [timezone]` | View your profile, or update either field. |
| `/edit id [amount] [category] [location] [date] [time] [currency]` | Edit an existing expense by its short ID. |
| `/delete id` | Delete an expense by its short ID. |
| `/dashboard` | Get a link to the web dashboard (not logged in — just the URL). |
| `/close-account` | Permanently delete your FinBot profile, all your expenses, and any active sessions. Asks for confirmation via buttons first (30s timeout) and cannot be undone. |
| `/help` | Lists all commands. |

Expense IDs are short 8-character hex tokens (e.g. `a1b2c3d4`), shown when you `/add` an
expense and used to `/edit`/`/delete` it later.

## 5. How the OTP login flow works

1. On the dashboard's login page (`/`), you enter your **Discord username** (whatever
   `/register` last recorded — the bot keeps this in sync).
2. `POST /api/auth/request-otp` looks up your Discord ID from that username, generates a
   6-digit code valid for **15 minutes**, stores it in the fragment, and has the running
   bot DM it to you directly (same process, no separate delivery service). Requests are
   limited to **3 per minute per IP address**.
3. You enter the code on the dashboard; `POST /api/auth/verify-otp` checks it against the
   stored OTP. Verification attempts are limited to **5 per minute per IP address**. On
   success, it issues a bearer session token valid for **3 hours** and deletes the OTP.
4. The dashboard stores the token in `localStorage` and sends it as
   `Authorization: Bearer <token>` on every subsequent `/api/*` call. The server resolves
   it back to a Discord ID via the sessions stored in the fragment.
5. Expired OTPs and sessions are purged lazily — opportunistically whenever an OTP is
   checked, and on a periodic background sweep every 15 minutes — so the fragment doesn't
   accumulate stale auth data.
6. `POST /api/auth/logout` deletes the current session token immediately.

## 6. Dashboard feature tour

- **Overview tab** — summary cards for today / this week / month-to-date (grouped by
  currency, never silently summed across currencies), a spend-over-time line chart, and a
  by-category bar chart (both colored consistently by currency).
- **Expenses tab** — an "Add expense" form; a filterable, sortable expense table (date
  range, category, currency, location search) rendered server-side and swapped in via
  HTMX; inline edit (modal) and delete per row; and a period drill-down/bulk-actions panel
  that can browse, bulk-recategorize, or bulk-delete everything in a given day, week,
  month, or year.
- **Settings tab** — view/update your currency and timezone, mirroring `/profile` in the
  bot.

All datetimes are stored in UTC and converted to your configured timezone only at
display time, using the vendored `DateUtil` helper
([app/utils/dates.py](app/utils/dates.py)).
