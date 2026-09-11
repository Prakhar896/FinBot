# FinBot — Discord Expense Tracker + Dashboard

## Project brief for Claude Code

This document is a complete handoff of a planning conversation. It contains the full requirements, architectural decisions, data schema, and project structure for a personal expense-tracking application. Build it as described below. Two vendor files are embedded verbatim near the end of this document (`dataserver_client.py`, `dates.py`) — copy them into the project **unmodified** at the paths indicated; do not rewrite their internals.

Deployment target (for docs/config only, not something to provision): `https://finbot.prakhar.app`

---

## 1. What this is

A personal expense tracker made of two halves that run as **one single process**:

1. A **Discord bot** (DM-only) for quickly logging and checking expenses on the go.
2. A **FastAPI web dashboard** for browsing, charting, filtering, and editing expense history in more depth.

Both halves read/write the same underlying data store. There is exactly one persistent backing store: a single "fragment" on a custom RTDB-like service called **DataServer** (self-hosted by the project owner at `https://data.prakhar.app`), accessed via the provided `CloudFragment` Python client.

---

## 2. Key architectural decisions (already made — do not re-litigate)

These were decided after discussion; implement them as-is:

- **Single process.** The FastAPI app and the Discord bot client run in the same Python process, sharing one `asyncio` event loop. The bot is started as a background task from FastAPI's lifespan startup event (and cleanly shut down on lifespan shutdown).
- **Single DataServer fragment as the entire database.** One fragment ID/secret, requested once via `CloudFragment.request()` and manually approved by the maintainer (the project owner) out-of-band — this is a one-time deployment step, not part of any user-facing flow. The *entire* app data dict (users, expenses, OTPs, sessions — everything) lives in this one JSON blob. Every read/write operation reads/writes the **whole dict**, every time. There is no partial update capability in DataServer — treat it as a flat document store.
- **In-process locking.** Because the whole document is read-modify-written on every mutation, and both the bot and the web API can trigger mutations concurrently within the same process, all mutations must go through a single `asyncio.Lock`. Pattern: acquire lock → mutate the in-memory dict → `write()` the full dict to DataServer → release lock. Reads can be served from the in-memory cached copy (this process is the sole writer, so the cache is always authoritative) without hitting the network every time.
- **OTPs and sessions persist across restarts.** Unlike an earlier draft of this plan (which considered keeping auth state in-memory only), the final decision is that OTP codes and login session tokens are stored **in the same DataServer fragment**, alongside users and expenses, so that logins/sessions survive a server restart. Expired OTPs/sessions should be lazily purged (e.g., cleaned up opportunistically on each auth-related read, and/or on a periodic background task) so the fragment doesn't grow unbounded with stale auth junk.
- **DM-only bot.** All bot communication happens in Discord DMs — no guild/server text-channel commands, no group DMs. Use discord.py's **user-installable app** support (App Installation Contexts: user install, DM/private-channel interaction context) so the bot is added to the owner's own Discord account rather than invited to a server. This matches "per-user" personal use — there's no scenario where expense data should be posted anywhere semi-public.
- **discord.py version:** use the current stable release, **2.7.x** (confirmed current as of this writing) — modern `app_commands` slash-command tree, proper `Intents`, no legacy prefix-command parsing, no deprecated `MessageEmbed`-style APIs from discord.js muscle memory.
- **Expense IDs:** short, memorable, non-incrementing. Use a hex token (e.g. `secrets.token_hex(4)` → 8 hex chars) as the public-facing expense ID. Regenerate on the rare collision (check against existing IDs for that user before accepting).
- **Multi-currency, not single-currency.** Ask the user to set a default/preferred currency during `/register` (first-time setup). Every individual expense stores its own currency, defaulting to the user's preferred currency at creation time but overridable per-expense at creation time (and editable later). Dashboard stats should be aware that a user's expenses may span multiple currencies — do **not** silently sum across currencies; group/subtotal by currency where amounts are aggregated (e.g. category/timeseries charts), and clearly label which currency each figure is in. No live currency conversion/exchange-rate lookups — out of scope.
- **All datetimes stored in UTC** in the database. Convert to the user's preferred local timezone (also set during `/register`, with the option to change later) **only at display time** — in bot embeds, dashboard pages, and API responses meant for human consumption. Use the provided `DateUtil` utility (see embedded file below) for all timezone conversion, parsing, and formatting — do not hand-roll datetime formatting logic elsewhere in the codebase.
- **Dashboard stack: server-rendered, no JS build step.** FastAPI + Jinja2 templates + HTMX (for partial page updates / interactivity) + Alpine.js (for small bits of client-side state) + Chart.js (for charts) — all loaded via CDN `<script>`/`<link>` tags. No React/Vue/npm/webpack/vite. Keep this a single Python project runnable with `uvicorn`.
- **Auth token mechanics:** OTP-based login (see flow below) issuing a bearer session token valid for 3 hours, stored client-side in `localStorage`, sent as `Authorization: Bearer <token>` on every dashboard API call and validated server-side against the sessions stored in the fragment.
- **Dockerize the app.** Provide a `Dockerfile` (and `.dockerignore`) that packages the whole single-process app into one container exposing one port via `uvicorn`, suitable for deployment behind a reverse proxy at `finbot.prakhar.app`. No docker-compose needed unless it meaningfully simplifies local dev (optional, not required).

---

## 3. Data model

Single JSON document (the entire content of the one DataServer fragment):

```json
{
  "users": {
    "<discord_user_id>": {
      "discord_id": "<discord_user_id>",
      "username": "prakhar896",
      "currency": "USD",
      "timezone": "Asia/Singapore",
      "registered_at": "2026-09-11T08:00:00+00:00",
      "last_dm_channel_id": "1234567890"
    }
  },
  "expenses": {
    "<discord_user_id>": {
      "<short_id>": {
        "id": "a1b2c3d4",
        "amount": 12.50,
        "currency": "USD",
        "category": "General",
        "location": "Starbucks",
        "datetime_utc": "2026-09-11T08:00:00+00:00",
        "created_at": "2026-09-11T08:00:05+00:00",
        "updated_at": "2026-09-11T08:00:05+00:00"
      }
    }
  },
  "otps": {
    "<discord_user_id>": {
      "code": "483920",
      "expires_at": "2026-09-11T08:15:00+00:00"
    }
  },
  "sessions": {
    "<session_token>": {
      "discord_id": "<discord_user_id>",
      "expires_at": "2026-09-11T11:00:00+00:00"
    }
  }
}
```

Notes:
- `username` is captured/updated from whatever Discord username the bot last observed for that user (needed so the dashboard login page can accept a typed username and resolve it to a `discord_id`). A user must have run `/register` at least once before dashboard login can find them.
- `last_dm_channel_id` tracks where to DM the OTP (should always be the user's DM channel with the bot, since the bot is DM-only).
- Expense `category` defaults to `"General"` if not specified.
- `location` is optional (nullable).
- OTP: 6-digit numeric code, 15-minute validity.
- Session token: 3-hour validity.

---

## 4. Discord bot — commands (all DM-only, slash commands via `app_commands`)

- **`/register`** — first-time setup. Prompts (via command options with autocomplete) for:
  - `currency`: autocomplete over common ISO 4217 currency codes.
  - `timezone`: autocomplete over the `DateUtil.TZ` enum values (see embedded file).
  Creates the user's entry in `users`. Required before any other command works (other commands should politely reject with a hint to run `/register` if the user isn't registered yet).
- **`/add`** — log a new expense. Options: `amount` (required), `category` (optional, default `"General"`), `location` (optional), `date` (optional, default today), `time` (optional, default now), `currency` (optional, defaults to the user's profile currency). Confirms with an embed showing the new expense and its short ID.
- **`/recent`** — view recent expenses. Option `range`: `day` | `week` | `month`. Renders an embed list, times shown in the user's local timezone.
- **`/mtd`** — month-to-date summary: total expenditure (grouped by currency if the user has multi-currency expenses that month) plus a per-category breakdown.
- **`/profile`** — view current currency/timezone; allows updating either.
- **`/edit`** / **`/delete`** — (implied by "add new expenses, view recent ones" plus general usability — include basic edit/delete by short ID for parity with the dashboard, even though the original spec emphasized add/view/mtd as the core three).
- **`/help`** — lists all commands and usage.

OTP delivery is **not** a slash command — it's triggered by the FastAPI login flow, which calls into the running bot client (same process, same event loop) to DM the requesting user their OTP code directly.

---

## 5. FastAPI dashboard

### Pages (Jinja2 + HTMX + Alpine.js)
- `GET /` — login page: enter Discord username → request OTP → enter OTP → on success, receive session token, store in `localStorage`, redirect to `/dashboard`.
- `GET /dashboard` — main dashboard shell. Client-side JS checks for a token in `localStorage` before rendering (redirect to `/` if missing/expired); all data is then fetched from the JSON API below and rendered into the page (HTMX partials + Chart.js canvases + Alpine-driven filter controls).

### API routes
- `POST /api/auth/request-otp` — body: `{ "username": "..." }`. Looks up the Discord ID, generates + stores an OTP (15 min TTL), DMs it via the bot.
- `POST /api/auth/verify-otp` — body: `{ "username": "...", "code": "..." }`. On success, issues a session token (3 hr TTL), persisted in the fragment.
- `POST /api/auth/logout` — invalidates the current session token.
- `GET /api/me` / `PATCH /api/me` — view/update profile (currency, timezone).
- `GET /api/expenses` — list with query-param filtering (date range, category, currency, text search on location).
- `POST /api/expenses` — create.
- `GET /api/expenses/{id}` / `PATCH /api/expenses/{id}` / `DELETE /api/expenses/{id}` — single-record CRUD.
- `GET /api/expenses/period/{granularity}/{date}` — browse expenses at a given group level. `granularity` ∈ `day|week|month|year`; `date` formatted appropriately per granularity (e.g. `2026-09-11`, `2026-W37`, `2026-09`, `2026`).
- `PATCH /api/expenses/period/{granularity}/{date}` / `DELETE /api/expenses/period/{granularity}/{date}` — bulk edit (e.g. recategorize) or bulk delete everything in that period. This is the mechanism behind "CRUD at day/week/month/year group levels."
- `GET /api/stats/summary?period=...` — totals for today/this week/month-to-date etc., grouped by currency.
- `GET /api/stats/timeseries?granularity=...` — time-series data for charting spend over time.
- `GET /api/stats/by-category?...` — category breakdown for pie/bar charts.

All `/api/*` routes except the auth ones require `Authorization: Bearer <token>` and resolve to a `discord_id` via the session store.

### Dashboard UX features
- Summary cards: today / this week / month-to-date (per currency where relevant).
- Spend-over-time chart and category-breakdown chart (Chart.js).
- Drill-down browser: year → month → week → day.
- Filterable, sortable expense table with inline edit and delete.
- "Add expense" form directly on the dashboard.
- Bulk recategorize/delete at any period grouping level.
- Currency/timezone settings page (mirrors `/profile` in the bot).

---

## 6. Project layout

```
finbot/
├── app/
│   ├── main.py                  # FastAPI app; lifespan starts/stops the bot as a background task
│   ├── config.py                # env-driven settings (pydantic-settings)
│   ├── db.py                    # Database class: in-memory cache + asyncio.Lock wrapper around the CloudFragment
│   ├── dataserver_client.py     # vendored CloudFragment client — copy verbatim, see below
│   ├── models.py                # pydantic schemas for API request/response bodies
│   ├── utils/
│   │   ├── dates.py              # vendored DateUtil — copy verbatim, see below
│   │   ├── ids.py                 # short hex ID generation + collision check
│   │   ├── currency.py            # ISO 4217 code list / validation for autocomplete
│   │   └── security.py            # OTP generation, session token generation/validation
│   ├── bot/
│   │   ├── client.py              # discord.py Client/Bot setup, intents, user-install context
│   │   └── commands.py            # /register /add /recent /mtd /profile /edit /delete /help
│   ├── api/
│   │   ├── deps.py                # bearer-token auth dependency
│   │   ├── auth.py                # OTP request/verify/logout routes
│   │   ├── expenses.py            # expense CRUD + period-level bulk routes
│   │   └── stats.py               # summary/timeseries/by-category routes
│   └── web/
│       ├── routes.py              # / and /dashboard page routes
│       ├── templates/             # Jinja2 templates
│       └── static/                # any local CSS/JS not pulled from CDN
├── Dockerfile
├── .dockerignore
├── requirements.txt
├── .env.example
└── README.md                     # full setup + usage docs (see section 8)
```

---

## 7. Docker

- Base image: `python:3.12-slim`.
- Single container, single process, `uvicorn app.main:app` on one exposed port.
- `.env` (not baked into the image) supplies: `DISCORD_BOT_TOKEN`, `DATASERVER_API_KEY`, `DATASERVER_FRAGMENT_ID`, `DATASERVER_SECRET`, `DATASERVER_URL` (default `https://data.prakhar.app`), `BASE_URL` (`https://finbot.prakhar.app`), OTP/session TTL settings (defaults: 15 min / 3 hr).
- Intended deployment: this one container sits behind a reverse proxy terminating TLS for `finbot.prakhar.app`.

---

## 8. Documentation to produce

A `README.md` covering:
1. What the app is and how the bot + dashboard relate (one process, one data store).
2. One-time setup: creating the Discord application/bot as a **user-installable app**, requesting a DataServer fragment via `CloudFragment.request()` and getting it approved, filling in `.env`.
3. Running locally (`uvicorn`) and via Docker.
4. Full bot command reference with examples.
5. How the OTP login flow works end-to-end (username → DM'd OTP → verify → token → dashboard), including the 15-min OTP / 3-hr session TTLs and where each is enforced.
6. Dashboard feature tour.

---

## 9. Background context from the planning conversation (for reference only)

This project is a deliberate pivot away from an old (2021-era) Discord.js homework-reminder bot the user shared for reference — that code is **not** part of this project and should be ignored other than as the reason "let's use current frameworks properly this time" came up. Nothing from that Discord.js bot should be ported or referenced.

The two files embedded below (`dataserver_client.py` and `dates.py`) were supplied directly by the project owner as production-ready utilities and must be copied into the project **unmodified**:
- `dataserver_client.py` → `app/dataserver_client.py`. Provides the `CloudFragment` class used to talk to DataServer (`request`, `read`, `write`, `delete`, plus an optional WebSocket `Stream` mode that this project does not need to use — polling/direct `read()`/`write()` via the sync HTTP client, wrapped in `asyncio.to_thread(...)` for use from async code, is sufficient here. The WebSocket streaming mode is not required for this project's locking model but is available if useful).
- `dates.py` → `app/utils/dates.py`. Provides the `DateUtil` static utility class (timezone conversion, human-readable formatting, ISO parsing) — use this everywhere datetimes are formatted or converted, rather than writing new datetime-formatting logic.

---

## 10. Embedded source files (copy verbatim)

### `app/dataserver_client.py`

```python
## Author: Prakhar Trivedi
## Version: 1.1
## Copyright: © 2025 Prakhar Trivedi. All rights reserved.

import os, requests, copy, json, datetime
from websockets.sync.client import ClientConnection, connect
from websockets import Data
from dotenv import load_dotenv
load_dotenv()

class CloudFragment:
    """
    ## Introduction
    `CloudFragment` is a class that allows interaction with the DataServer API developed by Prakhar Trivedi.
    
    Features include persistence of JSON data, with the ability to read, write, and delete data to what is known as a "fragment".
    
    A fragment is a unit of JSON data anchored to a unique fragment ID, which is generated upon a successful request.
    Fragments have to be requested, and approved by the maintainer of the target DataServer.
    
    ## Features
    - `__init__(apiKey: str=os.environ.get("APIKey", None), fragmentID: str=None, secret: str=None, reason: str=None, url: str="https://data.prakhar.app")`: Initialises the CloudFragment object.
    - `request()`: Requests a new fragment from the DataServer. Returns the fragment ID if successful.
    - `read(updateData: bool=True, returnOutputCopy: bool=True)`: Reads the data from the fragment. Returns the data as a dictionary if successful.
    - `write(data: dict=None, updateData: bool=True)`: Writes data to the fragment. Returns a success message if successful.
    - `delete(resetParams: bool=True)`: Deletes the fragment. Returns a success message if successful.
    - `data`: The data stored in the fragment. The `read()` and `write()` functions will update this attribute if `updateData=True`.
    
    ## Usage
    ```python
    # Initialising a fragment
    
    ## Initialising a fragment is very modular, based on the circumstance you are in.
    ## For API authorisation purposes, you need to set the API key accepted by the server; this can be done by setting the `APIKey` parameter or by simply setting a `APIKey` environment variable in a .env file.
    ## For other parameters, defaults are set, which can be changed as per your requirements.
    
    ### Example 1: Setting all parameters explicitly
    fragment = CloudFragment(apiKey="YourAPIKey", fragmentID="123456", secret="ABCD1234", reason="Testing", url="https://data.prakhar.app")
    
    #### In the above example, you are ready to call functions like `read()`, `write()`, `delete()`, etc.
    
    ### Example 2: Setting only the API key
    fragment = CloudFragment(apiKey="YourAPIKey")
    
    ### Example 3: API key in environment variable, and default values for other parameters
    fragment = CloudFragment()
    
    #### In the above examples, do note that you need to set the fragment ID and secret before calling any functions.
    
    # Typical workflow
    fragment = CloudFragment()
    fragment.reason = "I want to store some data."
    fragment.secret = "ABCD1234"
    print(fragment.request()) ## Expected output: Fragment ID or error message. If successful, the fragment ID will be auto-set in the object.
    
    ## Before proceeding with CRUD operations, the DataServer maintainer will have to approve your new fragment request.
    
    print(fragment.read()) ## Expected output: JSON Dictionary Data or error message.
    
    print(fragment.write({"hello": "world"})) ## Expected output: Success message or error message.
    
    print(fragment.data) ## Expected output: {"hello": "world"}
    
    print(fragment.delete()) ## Expected output: Success message or error message. Resets the fragment ID and secret.
    ```
    
    ## Advanced
    - The `data` attribute can be accessed directly to read the data stored in the fragment.
    - The `delete()` function can be called with `resetParams=False` to retain the fragment ID and secret.
    - Calling `read()`, `write()`, or `delete()` without setting the fragment ID and secret will raise an exception or return an error.
    - `write()` function accepts a specific payload as a parameter, which will be written to the fragment. If no payload is provided, the `data` attribute will be written.
    - The `url` parameter can be changed to point to a different DataServer instance.
    - See `CloudFragment.Stream` for more details on WebSocket-based data fragment streaming.
    
    ## Errors
    - The functions will try their best to return errors as strings.
    - The string will start with "ERROR: " followed by a message describing the error.
    - The error message will be detailed enough to understand the issue.
    - The error message will be returned if the request fails, or if the parameters are not set correctly.
    
    ## Dependencies
    - `os`, `requests`, `copy`, `dotenv`
    - `dotenv` is used to load environment variables from a `.env` file.
    - `requests` is used to make HTTP requests to the DataServer.
    - `copy` is used to create a deep copy of the data attribute.
    
    ## About this service
    This service has been written by Prakhar Trivedi, and is a part of the DataServer project.
    Thank you for using this service!
    
    Learn more at https://prakhartrivedi.works
    
    © 2025 Prakhar Trivedi. All rights reserved.
    """
    
    class StreamMessage:
        """
        `StreamMessage` is a class that represents JSON messages from the WebSocket server. Messages from the server can be of different types, and may/may not include messages or data.
        The server is expected to always send JSON parsable messages. This class parses the JSON data initialises it into a `StreamMessage` object.
        The aim is to make it easier to understand the message type and data.
        
        Attributes:
            type (str): The type of the message. Possible values are "error", 
                "event", "message", or "unknown".
            data (Any): The data payload of the message, if present. Defaults to None.
            message (str): The message content, if present. Defaults to None.
            buffer (str): The original JSON buffer string used to initialize the object.
        Methods:
            __str__(): Returns a string representation of the StreamMessage object.
        """
        def __init__(self, buffer: str):
            data = json.loads(buffer)
            msgType = None
            msg = None
            
            # Understand the message type
            if "error" in data:
                msgType = "error"
                msg = data["error"]
            elif "event" in data:
                msgType = data["event"]
            else:
                msgType = "unknown"
            
            # See if a message is present
            if "message" in data:
                if msgType == "unknown":
                    msgType = "message"
                msg = data["message"]
            
            self.type: str = msgType
            self.data = data["data"] if "data" in data else None
            self.message = msg
            self.buffer = buffer

        def __str__(self):
            return "StreamMessage(type='{}', data='{}', message='{}')".format(self.type, self.data, self.message)
    
    class Stream:
        """
        `Stream` is a sub-component of `CloudFragment` that enables WebSocket and stateful streaming of data to and from a data fragment at the server.
        The class, when initialised, connects to a WebSocket API endpoint at the given URL. `CloudFragment.initStream()` can be used to quickly create a WebSocket connection and `Stream` object at `CloudFragment.stream`.
        All implementations are synchronous and are non-blocking, though blocking could be achieved.
        
        Attributes:
            fragmentID (str): The unique identifier for the data fragment being streamed.
            secret (str): A secret key used for authentication with the server.
            apiKey (str): An optional API key for authentication. Defaults to the value of the
                          "APIKey" environment variable if not provided.
            url (str): The WebSocket server URL. Defaults to "wss://data.prakhar.app".
            conn (ClientConnection): The WebSocket connection object. Initialized as None.
        Methods:
            serverPath(path: str) -> str:
                Constructs the full server path by appending the given path to the base URL.
            status() -> bool:
                Checks the health of the WebSocket connection.
            addHistory(item):
                Adds a new item to the stream's history. Useful for debugging and investigation purposes.
                Requires self.historyEnabled=True.
            showHistory():
                Prints out all history items.
            send(data) -> bool | str:
                Sends data to the server over the WebSocket connection. Returns True if successful,
                or an error message if the operation fails.
            receive(timeout: float = None) -> Data | str:
                Receives data from the server over the WebSocket connection. Returns the received
                data or an error message if the operation fails.
            disconnect() -> bool:
                Closes the WebSocket connection if it is open. Always returns True.
            connect() -> bool | str:
                Establishes a WebSocket connection to the server, performs authentication, and
                validates the connection. Returns True if successful, or an error message if
                the connection or authentication fails.
            ping() -> bool | str:
                Sends a ping action to the server and expects to receive a pong acknowledgement within 3 seconds.
                Returns `True` is the procedure is successful. Error string if otherwise.
            write(data: dict) -> 'CloudFragment.StreamMessage | str':
                Sends a write action to the server with the provided data. Returns an acknowledgment
                message from the server or an error message if the operation fails.
            read() -> 'CloudFragment.StreamMessage | str':
                Sends a read action to the server to retrieve data. Returns the retrieved data or
                an error message if the operation fails.
    
        Example:
        ```
        # initialisation
        frag = CloudFragment(secret="a123456", reason="Testing")
        frag.request()
        input() # server admin approves request
        
        # setup a stream and send a write
        frag.initStream()
        frag.data = {"Hello": "World"}
        res: CloudFragment.StreamMessage = frag.writeWS() # the write action is pushed out as an update, delivering the write instantanously to all connections streaming the fragment.
        print(res)
        
        # stream the fragment yourself
        def doSomething(givenData):
            print("Implement your own function here which may or may not use 'data'.")
        frag.liveStream(runner=a) # providing runner is optional. this function is blocking on a given thread.
        
        # frag.liveStream will continuously receive updates (with a default 5 minute timeout for a period of no updates) and update the frag.data attribute.
        # if provided, the runner will be called with the data received from the server (CloudFragment.StreamMessage.data).
        ```
        """
        
        def __init__(self, fragmentID: str, secret: str, apiKey: str=os.environ.get("APIKey", None), url: str="wss://data.prakhar.app"):
            self.fragmentID: str = fragmentID
            self.secret: str = secret
            self.apiKey: str = apiKey
            self.url: str = url
            self.conn: ClientConnection = None
            self.historyEnabled: bool = True
            self.history = []
        
        def serverPath(self, path: str):
            return self.url + path
        
        def status(self):
            # Check connection status
            return self.conn != None and self.conn.close_code == None
        
        def addHistory(self, item):
            if self.historyEnabled:
                item = "{} {}".format(datetime.datetime.now(datetime.timezone.utc).isoformat(), item)
                self.history.append(item)
        
        def showHistory(self):
            print("{} Items".format(len(self.history)))
            for item in self.history:
                print(item)
            print("End of History")

        def send(self, data) -> bool | str:
            if not self.status():
                return "ERROR: Stream status unhealthy."
            
            try:
                self.conn.send(data, text=True)
            except Exception as e:
                self.addHistory("SNDERR: {}".format(e))
                return "ERROR: Send failed. Error: {}".format(e)
            
            self.addHistory("SND: {}".format(data))
            
            return True
        
        def receive(self, timeout: float=None) -> Data | str:
            if not self.status():
                return "ERROR: Stream status unhealthy."
            
            try:
                rc = self.conn.recv(timeout=timeout)
            except Exception as e:
                self.addHistory("RECERR: {}".format(e))
                return "ERROR: Receive failed. Error: {}".format(e)
            
            self.addHistory("REC: {}".format(rc))
            
            return rc

        def disconnect(self):
            if self.conn != None:
                if self.conn.close_code == None:
                    self.send(json.dumps({"action": "close"}))
                    self.conn.close(reason="Client disconnected.")
                self.conn = None
                self.addHistory("DC: {}".format(self.fragmentID))
            
            return True
        
        def connect(self):
            self.disconnect()
            
            try:
                self.conn = connect(self.serverPath("/api/streamFragment"))
            except Exception as e:
                self.disconnect()
                return "ERROR: Failed to connect. Error: {}".format(e)
            
            initialInstructions = self.receive(5)
            if initialInstructions.startswith("ERROR"):
                self.disconnect()
                return "ERROR: Failed to receive initial instructions. Error: {}".format(initialInstructions)
            
            authPayload = {
                "apiKey": self.apiKey,
                "fragmentID": self.fragmentID,
                "secret": self.secret
            }
            sendResult = self.send(json.dumps(authPayload))
            if sendResult != True:
                self.disconnect()
                return "ERROR: Failed to submit auth payload. Error: {}".format(sendResult)
            
            authSuccess = self.receive(5)
            if authSuccess.startswith("ERROR"):
                self.disconnect()
                return "ERROR: Failed to obtain authorisation attempt result. Error: {}".format(authSuccess)
            authSuccess = CloudFragment.StreamMessage(authSuccess)
            
            if authSuccess.type == "error":
                self.disconnect()
                return "ERROR: Authorisation attempt failed. Message: {}".format(authSuccess.message)
            if authSuccess.type != "success":
                self.disconnect()
                return "ERROR: Unknown auth result. Received: {}".format(authSuccess)
            
            self.addHistory("CONN: {}".format(self.fragmentID))
            
            print("{} STREAM: Connected successfully.".format(self.fragmentID))
            return True
        
        def ping(self) -> bool | str:
            if not self.status():
                return "ERROR: Stream status unhealthy."
            
            res = self.send(json.dumps({"action": "ping"}))
            if res != True:
                return "ERROR: Failed to submit ping action. Error: {}".format(res)
            
            ack = self.receive(3)
            if ack.startswith("ERROR"):
                return "ERROR: Ping submitted, but error in pong reception: {}".format(ack)
            
            ack = CloudFragment.StreamMessage(ack)
            if ack.type != "success":
                return "ERROR: Received unexpected message. Expected: 'success', received: '{}'".format(ack)
            
            return True

        def write(self, data: dict, ignoreAck=False) -> 'CloudFragment.StreamMessage | str':
            if not self.status():
                return "ERROR: Stream status unhealthy."
            
            res = self.send(json.dumps({
                "action": "write",
                "data": data
            }))
            if res != True:
                return "ERROR: Failed to submit write action. Error: {}".format(res)
            
            if ignoreAck:
                return CloudFragment.StreamMessage(json.dumps({"event": "write", "data": data}))
            
            ack = self.receive(3)
            if ack.startswith("ERROR"):
                return "ERROR: Write action submitted, but error in acknowledgement reception: {}".format(ack)
            ack = CloudFragment.StreamMessage(ack)
            
            return ack

        def read(self) -> 'CloudFragment.StreamMessage | str':
            if not self.status():
                return "ERROR: Stream status unhealthy."
            
            res = self.send(json.dumps({"action": "read"}))
            if res != True:
                return "ERROR: Failed to submit read action. Error: {}".format(res)
            
            read = self.receive(3)
            if read.startswith("ERROR"):
                return "ERROR: Read action submitted, error in receiving result: {}".format(read)
            read = CloudFragment.StreamMessage(read)
            
            return read
    
    def __init__(self, apiKey: str=os.environ.get("APIKey", None), fragmentID: str=None, secret: str=None, reason: str=None, url: str="https://data.prakhar.app", wsURL: str="wss://data.prakhar.app"):
        self.apiKey: str | None = apiKey
        self.fragmentID: str | None = fragmentID
        self.secret: str | None = secret
        self.reason: str | None = reason
        self.url: str = url
        self.wsURL: str = wsURL
        self.stream: CloudFragment.Stream | None = None
        self.data: dict | None = None
    
    def serverPath(self, path: str):
        return self.url + path
    
    def apiHeaders(self):
        if self.apiKey == None:
            raise Exception("API Key not set.")
        return {
            "APIKey": self.apiKey
        }

    def request(self) -> str:
        if self.fragmentID != None:
            return "ERROR: Fragment ID already set."
        
        if not isinstance(self.secret, str) or not isinstance(self.reason, str):
            return "ERROR: Secret and reason must be strings."
        
        if len(self.secret) < 6 or len(self.secret) > 20:
            return "ERROR: Secret must be between 6 and 20 characters."
        if len(self.reason) > 150:
            return "ERROR: Reason must be less than 150 characters."
        
        hasNumbers = any(char.isdigit() for char in self.secret)
        hasLetters = any(char.isalpha() for char in self.secret)
        if not hasNumbers or not hasLetters:
            return "ERROR: Secret must contain both letters and numbers."
        
        data = {
            "reason": self.reason,
            "secret": self.secret
        }
        
        requestResponse = None
        try:
            requestResponse = requests.post(
                url=self.serverPath("/api/requestFragment"),
                headers=self.apiHeaders(),
                json=data
            )
            
            requestResponse.raise_for_status()
            self.fragmentID = requestResponse.text[len("SUCCESS: Fragment request successful; await approval. ID: ")::]
            return self.fragmentID
        except Exception as e:
            readableMessage: str = "<No readable message>"
            try:
                readableMessage = requestResponse.text
            except:
                pass
            
            return "ERROR: Exception: {} Message: {}".format(e, readableMessage)

    def read(self, updateData: bool=True, returnOutputCopy: bool=True) -> dict | str:
        if self.fragmentID == None or self.secret == None:
            return "ERROR: Fragment ID or secret not set."
        
        data = {
            "fragmentID": self.fragmentID,
            "secret": self.secret
        }
        
        readResponse = None
        try:
            readResponse = requests.post(
                url=self.serverPath("/api/readFragment"),
                headers=self.apiHeaders(),
                json=data
            )
            
            readResponse.raise_for_status()
            
            if updateData:
                self.data = readResponse.json()
                
                if returnOutputCopy:
                    return copy.deepcopy(self.data)
                else:
                    return self.data
            else:
                return readResponse.json()
        except Exception as e:
            readableMessage: str = "<No readable message>"
            try:
                readableMessage = readResponse.text
            except:
                pass
            
            return "ERROR: Exception: {} Message: {}".format(e, readableMessage)
    
    def write(self, data: dict=None, updateData: bool=True) -> str:
        if self.fragmentID == None or self.secret == None:
            return "ERROR: Fragment ID or secret not set."
        
        payload = self.data if data == None else data
        
        writeResponse = None
        try:
            writeResponse = requests.post(
                url=self.serverPath("/api/writeFragment"),
                headers=self.apiHeaders(),
                json={
                    "fragmentID": self.fragmentID,
                    "secret": self.secret,
                    "data": payload
                }
            )
            
            writeResponse.raise_for_status()
            
            if updateData:
                self.data = payload
            
            return writeResponse.text
        except Exception as e:
            readableMessage: str = "<No readable message>"
            try:
                readableMessage = writeResponse.text
            except:
                pass
            
            return "ERROR: Exception: {} Message: {}".format(e, readableMessage)
    
    def delete(self, resetParams: bool=True) -> str:
        if self.fragmentID == None or self.secret == None:
            return "ERROR: Fragment ID or secret not set."
        
        data = {
            "fragmentID": self.fragmentID,
            "secret": self.secret
        }
        
        deleteResponse = None
        try:
            deleteResponse = requests.post(
                url=self.serverPath("/api/deleteFragment"),
                headers=self.apiHeaders(),
                json=data
            )
            
            deleteResponse.raise_for_status()
            
            if resetParams:
                self.fragmentID = None
                self.secret = None
                self.data = None
            
            return deleteResponse.text
        except Exception as e:
            readableMessage: str = "<No readable message>"
            try:
                readableMessage = deleteResponse.text
            except:
                pass
            
            return "ERROR: Exception: {} Message: {}".format(e, readableMessage)
    
    def initStream(self, autoConnect: bool=True) -> bool | str:
        if self.fragmentID == None or self.secret == None:
            return "ERROR: Fragment ID or secret not set."

        self.stream = CloudFragment.Stream(self.fragmentID, self.secret, self.apiKey, self.wsURL)
        
        if autoConnect:
            res = self.stream.connect()
            if res != True:
                return "ERROR: Failed to auto-connect new stream. Error: {}".format(res)
        
        return True
    
    def readWS(self, updateData: bool=True, returnOutputCopy: bool=True) -> dict | str:
        if self.stream == None:
            return "ERROR: Stream not initialised."
        if not self.stream.status():
            return "ERROR: Stream status unhealthy."
        
        readResponse = self.stream.read()
        if isinstance(readResponse, str):
            return readResponse
        if readResponse.type != "read":
            return "ERROR: Received unexpected event type. Expected: 'read', received: '{}'".format(readResponse.event)
        if readResponse.data == None:
            return "ERROR: No data received."
        
        if updateData:
            self.data = readResponse.data
            
            if returnOutputCopy:
                return copy.deepcopy(self.data)
            else:
                return self.data
        else:
            return readResponse.data
    
    def writeWS(self, data: dict=None, updateData: bool=True, ignoreAck: bool=False) -> bool | str:
        data = self.data if data == None else data
        if self.stream == None:
            return "ERROR: Stream not initialised."
        if not self.stream.status():
            return "ERROR: Stream status unhealthy."
        
        writeResponse = self.stream.write(data, ignoreAck=ignoreAck)
        if isinstance(writeResponse, str):
            return writeResponse
        if writeResponse.type != "write":
            return "ERROR: Received unexpected event type. Expected: 'write', received: '{}'".format(writeResponse.type)
        if writeResponse.data == None:
            return "ERROR: No data received."
        if updateData:
            self.data = writeResponse.data
        
        return True
    
    def liveStream(self, handler=None, timeout: float=300.0):
        if self.stream == None:
            return "ERROR: Stream not initialised."
        if not self.stream.status():
            return "ERROR: Stream status unhealthy."
        
        while True:
            update = self.stream.receive(timeout=timeout)
            if update.startswith("ERROR"):
                print("CF LIVESTREAM {} ERROR: {}".format(self.fragmentID, update))
                break
            update = CloudFragment.StreamMessage(update)
            if update.type == "ping":
                self.stream.send(json.dumps({"action": "pong"}))
            elif update.type == "write" and update.data != None:
                self.data = update.data
                if handler != None:
                    handler(self.data)
            else:
                print("CF LIVESTREAM {}: Unusual update received: {}".format(self.fragmentID, update))
    
    def __str__(self):
        return "CloudFragment: fragmentID={}, secret={}, reason={}".format(self.fragmentID, self.secret, self.reason)```

### `app/utils/dates.py`

```python
import datetime
from enum import Enum
from zoneinfo import ZoneInfo
from typing import Optional, Union

class DateUtil:
    """Static utility class for datetime operations with timezone support."""
    
    class TZ(str, Enum):
        """Common timezone identifiers."""
        UTC = "UTC"
        GMT = "GMT"  # GMT+0:00
        
        # Asia
        SINGAPORE = "Asia/Singapore"  # GMT+8:00
        TOKYO = "Asia/Tokyo"  # GMT+9:00
        HONG_KONG = "Asia/Hong_Kong"  # GMT+8:00
        SHANGHAI = "Asia/Shanghai"  # GMT+8:00
        SEOUL = "Asia/Seoul"  # GMT+9:00
        DUBAI = "Asia/Dubai"  # GMT+4:00
        KOLKATA = "Asia/Kolkata"  # GMT+5:30
        
        # Europe
        LONDON = "Europe/London"  # GMT+0:00 / GMT+1:00 (BST)
        PARIS = "Europe/Paris"  # GMT+1:00 / GMT+2:00 (CEST)
        BERLIN = "Europe/Berlin"  # GMT+1:00 / GMT+2:00 (CEST)
        AMSTERDAM = "Europe/Amsterdam"  # GMT+1:00 / GMT+2:00 (CEST)
        ZURICH = "Europe/Zurich"  # GMT+1:00 / GMT+2:00 (CEST)
        
        # Americas
        NEW_YORK = "America/New_York"  # GMT-5:00 / GMT-4:00 (EDT)
        LOS_ANGELES = "America/Los_Angeles"  # GMT-8:00 / GMT-7:00 (PDT)
        CHICAGO = "America/Chicago"  # GMT-6:00 / GMT-5:00 (CDT)
        TORONTO = "America/Toronto"  # GMT-5:00 / GMT-4:00 (EDT)
        SAO_PAULO = "America/Sao_Paulo"  # GMT-3:00
        
        # Australia
        SYDNEY = "Australia/Sydney"  # GMT+10:00 / GMT+11:00 (AEDT)
        MELBOURNE = "Australia/Melbourne"  # GMT+10:00 / GMT+11:00 (AEDT)
        PERTH = "Australia/Perth"  # GMT+8:00
    
    class Readable(str, Enum):
        """Common readable datetime format strings."""
        # Long formats
        LONG = "%B %d, %Y at %I:%M %p"  # February 09, 2025 at 02:30 PM
        LONG_WITH_SECONDS = "%B %d, %Y at %I:%M:%S %p"  # February 09, 2025 at 02:30:45 PM
        LONG_24H = "%B %d, %Y at %H:%M"  # February 09, 2025 at 14:30
        LONG_24H_WITH_SECONDS = "%B %d, %Y at %H:%M:%S"  # February 09, 2025 at 14:30:45
        
        # Medium formats
        MEDIUM = "%b %d, %Y %I:%M %p"  # Feb 09, 2025 02:30 PM
        MEDIUM_WITH_SECONDS = "%b %d, %Y %I:%M:%S %p"  # Feb 09, 2025 02:30:45 PM
        MEDIUM_24H = "%b %d, %Y %H:%M"  # Feb 09, 2025 14:30
        MEDIUM_24H_WITH_SECONDS = "%b %d, %Y %H:%M:%S"  # Feb 09, 2025 14:30:45
        
        # Short formats
        SHORT = "%d/%m/%Y %I:%M %p"  # 09/02/2025 02:30 PM
        SHORT_WITH_SECONDS = "%d/%m/%Y %I:%M:%S %p"  # 09/02/2025 02:30:45 PM
        SHORT_24H = "%d/%m/%Y %H:%M"  # 09/02/2025 14:30
        SHORT_24H_WITH_SECONDS = "%d/%m/%Y %H:%M:%S"  # 09/02/2025 14:30:45
        
        # Date only
        DATE_LONG = "%B %d, %Y"  # February 09, 2025
        DATE_MEDIUM = "%b %d, %Y"  # Feb 09, 2025
        DATE_SHORT = "%d/%m/%Y"  # 09/02/2025
        DATE_ISO = "%Y-%m-%d"  # 2025-02-09
        
        # Time only
        TIME_12H = "%I:%M %p"  # 02:30 PM
        TIME_24H = "%H:%M"  # 14:30
        TIME_WITH_SECONDS_12H = "%I:%M:%S %p"  # 02:30:45 PM
        TIME_WITH_SECONDS_24H = "%H:%M:%S"  # 14:30:45
        
        ISO = "ISO"  # Special case for ISO format
    
    @staticmethod
    def now(tz: Optional[Union[TZ, str]] = None) -> datetime.datetime:
        """
        Get the current datetime in UTC or converted to a specific timezone.
        
        Args:
            tz: Optional timezone to convert to. If None, returns UTC.
        
        Returns:
            Timezone-aware datetime object.
        
        Examples:
            >>> DateUtil.now()  # Current time in UTC
            >>> DateUtil.now(DateUtil.TZ.SINGAPORE)  # Current time in Singapore
        """
        utc_now = datetime.datetime.now(datetime.timezone.utc)
        
        if tz is None:
            return utc_now
        
        return DateUtil.toTz(utc_now, tz)
    
    @staticmethod
    def toTz(dt: datetime.datetime, tz: Union[TZ, str]) -> datetime.datetime:
        """
        Convert a datetime to a specific timezone.
        
        Args:
            dt: Datetime to convert (if naive, assumes UTC).
            tz: Target timezone.
        
        Returns:
            Datetime converted to the target timezone.
        
        Examples:
            >>> utc_time = DateUtil.now()
            >>> DateUtil.toTz(utc_time, DateUtil.TZ.SINGAPORE)
        """
        # If the datetime is naive, assume it's UTC and make it aware
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        
        # Convert timezone enum to string if needed
        tz_str = tz.value if isinstance(tz, DateUtil.TZ) else tz
        
        return dt.astimezone(ZoneInfo(tz_str))
    
    @staticmethod
    def makeAware(dt: datetime.datetime, tz: Union[TZ, str] = TZ.UTC) -> datetime.datetime:
        """
        Make a naive datetime timezone-aware.
        
        Args:
            dt: Naive datetime to make aware.
            tz: Timezone to assign (default: UTC).
        
        Returns:
            Timezone-aware datetime.
        
        Examples:
            >>> naive_dt = datetime.datetime(2025, 2, 9, 14, 30)
            >>> DateUtil.makeAware(naive_dt, DateUtil.TZ.SINGAPORE)
        """
        if dt.tzinfo is not None:
            return dt  # Already aware
        
        tz_str = tz.value if isinstance(tz, DateUtil.TZ) else tz
        return dt.replace(tzinfo=ZoneInfo(tz_str))
    
    @staticmethod
    def daysBetween(dt1: datetime.datetime, dt2: datetime.datetime) -> float:
        """
        Calculate the number of days between two datetimes.
        
        Args:
            dt1: First datetime.
            dt2: Second datetime.
        
        Returns:
            Number of days (can be negative if dt1 > dt2).
        
        Examples:
            >>> dt1 = datetime.datetime(2025, 2, 1, tzinfo=datetime.timezone.utc)
            >>> dt2 = datetime.datetime(2025, 2, 9, tzinfo=datetime.timezone.utc)
            >>> DateUtil.daysBetween(dt1, dt2)
            8.0
        """
        delta = dt2 - dt1
        return delta.total_seconds() / 86400  # 86400 seconds in a day
    
    @staticmethod
    def hoursBetween(dt1: datetime.datetime, dt2: datetime.datetime) -> float:
        """
        Calculate the number of hours between two datetimes.
        
        Args:
            dt1: First datetime.
            dt2: Second datetime.
        
        Returns:
            Number of hours (can be negative if dt1 > dt2).
        
        Examples:
            >>> dt1 = datetime.datetime(2025, 2, 9, 12, 0, tzinfo=datetime.timezone.utc)
            >>> dt2 = datetime.datetime(2025, 2, 9, 14, 30, tzinfo=datetime.timezone.utc)
            >>> DateUtil.hoursBetween(dt1, dt2)
            2.5
        """
        delta = dt2 - dt1
        return delta.total_seconds() / 3600  # 3600 seconds in an hour
    
    @staticmethod
    def minutesBetween(dt1: datetime.datetime, dt2: datetime.datetime) -> float:
        """
        Calculate the number of minutes between two datetimes.
        
        Args:
            dt1: First datetime.
            dt2: Second datetime.
        
        Returns:
            Number of minutes (can be negative if dt1 > dt2).
        
        Examples:
            >>> dt1 = datetime.datetime(2025, 2, 9, 14, 0, tzinfo=datetime.timezone.utc)
            >>> dt2 = datetime.datetime(2025, 2, 9, 14, 30, tzinfo=datetime.timezone.utc)
            >>> DateUtil.minutesBetween(dt1, dt2)
            30.0
        """
        delta = dt2 - dt1
        return delta.total_seconds() / 60  # 60 seconds in a minute
    
    @staticmethod
    def secondsBetween(dt1: datetime.datetime, dt2: datetime.datetime) -> float:
        """
        Calculate the number of seconds between two datetimes.
        
        Args:
            dt1: First datetime.
            dt2: Second datetime.
        
        Returns:
            Number of seconds (can be negative if dt1 > dt2).
        
        Examples:
            >>> dt1 = datetime.datetime(2025, 2, 9, 14, 30, 0, tzinfo=datetime.timezone.utc)
            >>> dt2 = datetime.datetime(2025, 2, 9, 14, 30, 45, tzinfo=datetime.timezone.utc)
            >>> DateUtil.secondsBetween(dt1, dt2)
            45.0
        """
        delta = dt2 - dt1
        return delta.total_seconds()
    
    @staticmethod
    def readable(
        dt: datetime.datetime,
        format: Union[Readable, str] = Readable.MEDIUM,
        tz: Optional[Union[TZ, str]] = None
    ) -> str:
        """
        Format a datetime as a human-readable string.
        
        Args:
            dt: Datetime to format.
            format: Format string or Readable enum.
            tz: Optional timezone to convert to before formatting.
        
        Returns:
            Formatted datetime string.
        
        Examples:
            >>> dt = DateUtil.now()
            >>> DateUtil.readable(dt, DateUtil.Readable.LONG)
            'February 09, 2025 at 02:30 PM'
            >>> DateUtil.readable(dt, DateUtil.Readable.SHORT_24H, DateUtil.TZ.SINGAPORE)
            '09/02/2025 22:30'
        """
        # Convert to target timezone if specified
        if tz is not None:
            dt = DateUtil.toTz(dt, tz)
        
        # Get format string
        format_str = format.value if isinstance(format, DateUtil.Readable) else format
        
        return dt.strftime(format_str) if format_str != DateUtil.Readable.ISO.value else dt.isoformat()
    
    @staticmethod
    def fromISO(iso_string: str) -> datetime.datetime:
        """
        Parse an ISO format datetime string.
        
        Args:
            iso_string: ISO format datetime string.
        
        Returns:
            Timezone-aware datetime object.
        
        Examples:
            >>> DateUtil.fromISO("2025-02-09T14:30:00+00:00")
        """
        return datetime.datetime.fromisoformat(iso_string)
    
    @staticmethod
    def toISO(dt: datetime.datetime) -> str:
        """
        Convert a datetime to ISO format string.
        
        Args:
            dt: Datetime to convert.
        
        Returns:
            ISO format string.
        
        Examples:
            >>> dt = DateUtil.now()
            >>> DateUtil.toISO(dt)
            '2025-02-09T14:30:00+00:00'
        """
        return dt.isoformat()
    
    @staticmethod
    def getTimezoneOffset(tz: Union[TZ, str], at: Optional[datetime.datetime] = None) -> str:
        """
        Get the GMT offset string for a timezone at a specific time.
        
        Args:
            tz: Timezone to check.
            at: Datetime to check offset at (default: now).
        
        Returns:
            GMT offset string (e.g., "GMT+8:00", "GMT-5:00").
        
        Examples:
            >>> DateUtil.getTimezoneOffset(DateUtil.TZ.SINGAPORE)
            'GMT+8:00'
            >>> DateUtil.getTimezoneOffset(DateUtil.TZ.NEW_YORK)
            'GMT-5:00'
        """
        if at is None:
            at = DateUtil.now()
        
        tz_str = tz.value if isinstance(tz, DateUtil.TZ) else tz
        localized = at.astimezone(ZoneInfo(tz_str))
        
        offset = localized.utcoffset()
        if offset is None:
            return "GMT+0:00"
        
        total_seconds = int(offset.total_seconds())
        hours, remainder = divmod(abs(total_seconds), 3600)
        minutes = remainder // 60
        
        sign = "+" if total_seconds >= 0 else "-"
        return f"GMT{sign}{hours}:{minutes:02d}"```

---

## 11. Suggested build order

1. Scaffold project structure, `requirements.txt`, `.env.example`, `config.py`.
2. `db.py`: wrap the vendored `CloudFragment` with the in-memory cache + `asyncio.Lock`, including initial fragment load on startup and the document schema from section 3.
3. `utils/ids.py`, `utils/currency.py`, `utils/security.py` (OTP + session token generation/validation, all persisted through `db.py`).
4. Bot: client setup with user-install/DM context, then commands one at a time (`/register` first, since everything else depends on a registered user).
5. API: auth routes, then expense CRUD, then period-level bulk routes, then stats routes.
6. Web: login page, dashboard shell, then wire up HTMX partials/Chart.js against the API routes.
7. Dockerfile + `.dockerignore`.
8. README.md.

Ask before making further architectural changes beyond what's specified here (e.g. changing the storage model, splitting into multiple fragments, switching frontend stack) — everything in sections 1–8 reflects decisions already finalized with the project owner.
