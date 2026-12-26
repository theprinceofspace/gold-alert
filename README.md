# Gold Alert

A small self-hosted web app that watches Costco's gold, silver, and platinum listings, compares each price to live spot, and sends a notification to your phone when something hits the premium you're looking for.

Gold Alert is free and open source, and it runs on your own hardware as a single Docker container. No accounts, subscriptions, or tracking. Setup happens in the browser: no config files to edit beyond an optional password.

## What it does

- **Tracks Costco bullion** (stock and price), refreshed every 2 minutes
- **Calculates the premium over spot** for every item, color coded from "below spot" to 12%+
- **Shows resale value** using the current highest bid on CollectPure, so you can see estimated profit after fees
- **Sends phone alerts through Pushover** when an item matches your rules (metal, type, size, price range, max premium, minimum resale %, in stock only), at most once an hour per item
- **Tells you if a price source stops working** for an hour, so silence never just means "nothing in stock". One alert when it goes down, a reminder at most every 12 hours, and one when it's back
- **Built for one person, with room for more:** add others with their own rules and Pushover accounts if you like
- **Optional:** dealer buy prices from the "AI - Precious Metals Alerts" Telegram channel

## Quick start

You need:

- [Docker](https://docs.docker.com/get-docker/)
- The [Pushover](https://pushover.net) app on your phone, which delivers the alerts

```bash
git clone https://github.com/theprinceofspace/gold-alert.git
cd gold-alert
cp .env.example .env
docker compose up -d --build
```

Open **[http://localhost:1969](http://localhost:1969)**. A banner walks you through the rest:

1. **Push notifications:** paste your Pushover User Key and API token (the page shows where to find both), then click **Send test**
2. **Telegram (optional):** click **Connect Telegram** and follow the three steps
3. **Choose your alerts:** pick the metals, item types, and maximum premium you care about, then click **Save**

That's it. Prices start loading as soon as the container starts.

> **Set a password if the app can be reached from outside your home network.** Open `.env`, set `ADMIN_PASSWORD=something-strong`, and run `docker compose up -d` again. Your browser will ask for it (any username works). See [Security](#security).

## Telegram dealer prices (optional)

Gold Alert can read dealer buy prices from the "AI - Precious Metals Alerts" Telegram channel. Because a bot can't be added to a channel you don't run, it reads the channel through your own Telegram account.

Before you start, join that channel in the Telegram app. Then in **Settings**, click **Connect Telegram**:

1. **API keys:** create a free app at [my.telegram.org/apps](https://my.telegram.org/apps) and paste its `api_id` and `api_hash`
2. **Phone number:** enter the number on your Telegram account
3. **Code:** type the login code Telegram sends to your Telegram app (and your two-step password, if you use one)

Your phone number, code, and password are sent to Telegram and never saved. Gold Alert keeps the resulting login session in its `data/` folder, so treat the server like a logged-in device. You can log it out any time from Settings, or from Telegram itself under **Settings → Devices**.

## Running on a Synology NAS

1. Copy the project folder to your NAS, for example `/volume1/docker/gold-alert/`
2. Copy `.env.example` to `.env` in that folder (and set `ADMIN_PASSWORD` if you like). Make sure the empty `data` folder came along too; Synology won't start the container without it (`mkdir -p data` creates it)
3. Open **Container Manager**, go to **Project**, click **Create**, and point it at the folder
4. Start the project and open `http://<your-nas-ip>:1969`

## Changing the port

Gold Alert uses port **1969** to stay out of the way of other self-hosted apps. To use a different one, change the left side of the `ports` line in `docker-compose.yml`, for example `"8123:1969"`.

## Security

Gold Alert stores your Pushover keys and, if you connect it, a Telegram login session. **Set `ADMIN_PASSWORD` if the app can be reached from anywhere other than your home network.** Without it, anyone who can reach the page can see and change settings. The Settings page shows a reminder until a password is set.

For access away from home, use a VPN (Tailscale, WireGuard) or an HTTPS reverse proxy rather than opening the port to the internet.

Secrets entered in Settings are stored in the app's database in `data/` and are never sent back to the browser (only the last 4 characters are shown). The `data/` folder and `.env` are ignored by git; don't commit them.

## Configuration

Everything works with the defaults. Optional settings in `.env` (see [`.env.example`](.env.example) for the full list):

| Setting | Default | What it does |
|---|---|---|
| `ADMIN_PASSWORD` | blank | Password for the web UI |
| `POLL_INTERVAL_MINUTES` | 2 | How often Costco is checked |
| `PURE_POLL_INTERVAL_MINUTES` | 15 | How often CollectPure bids are checked |
| `PURE_SELLER_FEE_PCT` | 0.75 | Fee subtracted when estimating resale profit |
| `HIGH_PRIORITY_PREMIUM_THRESHOLD_PCT` | 3.0 | Premiums at or below this get high-priority alerts |

`PUSHOVER_APP_TOKEN`, `PUSHOVER_USER_KEY`, `TELEGRAM_API_ID`, and `TELEGRAM_API_HASH` can also be set in `.env` instead of in Settings. Values saved in Settings take priority.

## How alerts are decided

After every Costco refresh (and every new Telegram post), your alert rules are checked:

1. Does the item match the metal, type, and price filters?
2. Is it in stock (if "in stock only" is on)?
3. Is the premium at or below the maximum you set?
4. If you're watching dealer prices, is that premium within your limit?
5. Has this item already triggered an alert in the last 60 minutes?

If everything passes, a Pushover notification goes out. Items at or below the high-priority threshold are sent as priority 1, which bypasses Pushover quiet hours.

## Data sources

| Source | Used for |
|---|---|
| [gold.seats.aero](https://gold.seats.aero) | Costco stock and pricing |
| [gold-api.com](https://gold-api.com) | Live spot prices |
| [CollectPure](https://www.collectpure.com) | Highest marketplace bid per product |
| Telegram "AI - Precious Metals Alerts" | Dealer buy prices (optional) |

## Local development

```bash
pip install -r requirements.txt
cd frontend && npm install && npm run build && cd ..
uvicorn backend.main:app --reload --port 1969
```

For hot reload on the frontend, run `npm run dev` in `frontend/` (serves on port 5173 and proxies `/api` to port 1969).

## Architecture

```
FastAPI backend (single container)
├── APScheduler   polls Costco, spot prices, and CollectPure
├── Telethon      optional Telegram listener, connected from Settings
├── SQLite        items, prices, users, settings, alert history (in ./data)
└── React UI      built with Vite and served by the backend
```

## Disclaimer

This is a personal hobby project, not affiliated with Costco, CollectPure, gold.seats.aero, gold-api.com, or Telegram. It depends on third-party sites that can change or disappear at any time. Prices and premiums are estimates. Nothing here is financial advice; verify prices before you buy or sell.

## License

[MIT](LICENSE)
