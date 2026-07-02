# 🤖 Father Bot — Multi-Tenant Telegram Selling Bot System

A production-ready, multi-tenant Telegram selling bot framework.  
One **Father Bot** spawns and manages unlimited **Clone Bots**, each with its own:
- Multi-channel gated access via Pyrogram userbot
- Drip content delivery (APScheduler)
- Polished inline storefront with discount, coupons & referrals
- Multi-method payment collection (UPI with QR, Crypto, PayPal, Bank, Binance)
- Centralized order approval from the Father Bot

---

## Architecture

```
telegram_bot/
├── father_bot/          # Master control bot (super-admin only)
│   ├── bot.py           # Entry point
│   └── handlers/
│       ├── main_menu.py        # 🤖 My Clones | ➕ Create | 📊 Stats | ⚙️ Settings
│       ├── clone_management.py # Clone creation FSM, stop/restart
│       ├── order_approval.py   # Centralised approve/reject inbox
│       ├── global_stats.py     # Cross-clone stats + revenue chart
│       ├── settings.py         # Default template editor
│       └── remote_dashboard.py # Routes to shared admin handlers
│
├── clone_runner.py      # Entry point per clone (spawned by clone_manager)
├── clone_manager.py     # spawn / stop / restart / health_check
│
├── shared/
│   ├── database.py      # Per-clone SQLite helpers
│   ├── father_db.py     # Father SQLite helpers
│   ├── states.py        # All aiogram FSM states
│   ├── locales.py       # Hindi / English strings
│   ├── utils.py         # QR gen, order numbers, etc.
│   └── handlers/
│       ├── storefront.py    # Store menu, package list/detail, coupon
│       ├── payment.py       # Method selection → screenshot → UTR → submit
│       ├── orders.py        # Buyer order history + feedback
│       ├── content.py       # /content command
│       └── admin/
│           ├── stats.py         # 📊 Stats & Orders
│           ├── content_mgmt.py  # 📹 Manage Content
│           ├── pricing.py       # 💰 Pricing & Menu
│           ├── payments.py      # 💳 Payment Methods
│           ├── channels.py      # 📡 Manage Channels
│           ├── broadcast.py     # 📢 Broadcast
│           ├── coupons.py       # 🎟 Offers & Coupons
│           ├── referrals.py     # 🧑‍🤝‍🧑 Referrals
│           └── settings.py      # ⚙️ Bot Settings
│
├── data/
│   ├── father.db        # Clone registry, defaults, order inbox
│   └── clones/<id>/shop.db  # Per-clone users, orders, packages, etc.
│
├── systemd/
│   └── father-watcher.service
│
├── requirements.txt
└── .env.example
```

---

## Quick Start

### 1. Clone & install

```bash
git clone <repo>
cd telegram_bot
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure `.env`

```bash
cp .env.example .env
# Edit .env and fill in your values
```

Required values:

| Key | Description |
|-----|-------------|
| `FATHER_BOT_TOKEN` | Token from @BotFather for the master bot |
| `SUPER_ADMIN_IDS` | Comma-separated Telegram user IDs (e.g. `123456,789012`) |
| `PYROGRAM_API_ID` | From https://my.telegram.org |
| `PYROGRAM_API_HASH` | From https://my.telegram.org |
| `PYROGRAM_SESSION` | Pyrogram session string (generate below) |

### 3. Generate Pyrogram session string

```python
from pyrogram import Client
Client("s", api_id=YOUR_API_ID, api_hash="YOUR_API_HASH").run()
# Follow prompts, then print the session string and paste into .env
```

### 4. Run the father bot

```bash
python -m father_bot.bot
```

---

## Systemd deployment (VPS)

```bash
# Copy files to /opt/father-bot/
sudo cp systemd/father-watcher.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable father-watcher
sudo systemctl start father-watcher
sudo journalctl -u father-watcher -f   # follow logs
```

---

## Father Bot Usage

1. Start the father bot and send `/start`
2. **➕ Create New Clone** — provide bot token → admin label → channel IDs  
   The clone launches instantly, pre-configured with your defaults.
3. **🤖 My Clones** → tap a clone → opens the full **Remote Dashboard**  
   Manage content, pricing, payments, channels, coupons, referrals, and settings without opening the clone bot.
4. **📊 Global Stats** — cross-clone revenue chart and leaderboard
5. **⚙️ Settings** — edit default templates (copied into all future clones)

### Centralized Order Approval

Every order from every clone appears in the father bot's inbox:
- **✅ Approve & Send** — sends the package's saved delivery message instantly (one tap)
- **✏️ Approve & Edit** — type a custom delivery message for this order only
- **❌ Reject** — optional reason, sent politely to buyer with a retry button

Screenshots are forwarded natively (preserves "Forwarded from [buyer]" header).

---

## Clone Bot User Flow

1. User sends join request to a linked channel
2. Pyrogram userbot detects it → DMs user with verify button
3. User taps → `/start` triggers → verified, welcome message + free content sent
4. User browses shop: **🛍 Buy Access** → package → payment → screenshot + UTR → submitted
5. Father bot admin approves → delivery message sent to buyer

---

## Key Features

| Feature | Details |
|---------|---------|
| Multi-channel | One clone, many channels; per-channel stats |
| Channel conflict protection | Unique-constraint + duplicate auto-resolution on startup |
| Drip content | APScheduler every 3h; delivery report to father bot |
| Abandoned-cart nudge | One-time nudge if payment opened but no screenshot in 30 min |
| Demo-click nudge | One-time nudge 10 min after clicking demo without purchasing |
| Coupons | Flat ₹ or % discount, usage limits, expiry |
| Referrals | Unique per-user code, leaderboard, admin-configurable reward |
| Bilingual | Hindi / English toggle per user |
| Daily digest | Morning report across all clones to father bot |
| Auto-kick | Optional: kick unpaid users after N days |
| Post-purchase feedback | 1-5 star rating after delivery |
| Low-content warning | Alert when < 3 content items remain |

---

## Database schema overview

**father.db**: `clones`, `clone_channels`, `default_payment_methods`, `default_content`, `default_packages`, `settings`, `order_inbox`

**shop.db (per clone)**: `users`, `orders`, `packages`, `payment_methods`, `content`, `coupons`, `referrals`, `nudge_log`, `settings`

---

## License

MIT
