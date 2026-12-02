# The Council

**Team AROS · wHACKiest 2026 · Track 1: Make MCP Matter · Team ID 359de872**

Your apps, one table. Ask a life decision ("Can I do a Goa trip this weekend?"). Six members, each an **MCP server**
speaking for one of your apps, check your data and debate it. Gatekeepers can **veto** with hard facts; advisors weigh in.
The Moderator gives a verdict and drafts actions you **approve one by one**. If the answer is "not yet", a **watcher**
keeps checking and the Council **reconvenes** when something changes.

## What's real right now

| Member | Source | Status |
|---|---|---|
| Sign-in | Google OAuth | Real |
| TIME | Google Calendar (also picks up "Events from Gmail" bookings) | Real when signed in, sample otherwise |
| TRIP | Weather: Open-Meteo | Real. Indian train schedules and indicative fares via RapidAPI when configured. Buses and hotels use labelled samples |
| OUTINGS | Gemini + Google Search when nothing else knows, with links | Real. Demo-trip events are **labelled sample** until Swiggy (Phase 4) |
| WALLET | Your monthly budget + payment alerts from the companion app | Real once the app syncs |
| HEALTH | Steps + phone-down sleep from the companion app | Real once the app syncs |
| FRIENDS & FAMILY | The Circle: the Council's own WhatsApp number. Forward-to-save, YES/NO questions, messages after approval, "send as me" links | Real |
| Moderator | Gemini writes each member's line and the verdict; the vote and veto rules stay in code | Real |
| Voice | ElevenLabs: a voice for Aros and each stone, speech-to-text mic | Real (browser voice as fallback) |

Privacy: the Council never reads your chats, inbox or bank statements. It only sees what people share with it, and nothing
runs without your approval.

## Run it (Windows, PowerShell)

```powershell
cd The-Council-wHACKiest-Hackathon-submission
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # first time only, then fill in the keys
python scripts\test_keys.py # checks every key
python app.py               # open http://localhost:8000
```

The terminal shows which integrations are on. Everything missing falls back to labelled sample data, so the page always works.

Tests: `pytest -q` · Terminal demo without keys: `python demo.py`

### Google sign-in
Open **http://localhost:8000** (not the ngrok address) → Account → **Continue with Google**. The OAuth client must list
`http://localhost:8000/auth/callback` as a redirect URI.

### WhatsApp (The Circle)
1. Start ngrok in a second terminal: `ngrok http --url=daily-tiring-amicably.ngrok-free.dev 8000`
2. Meta app → WhatsApp → Configuration → Webhook: callback `https://daily-tiring-amicably.ngrok-free.dev/whatsapp/webhook`,
   verify token = `WHATSAPP_VERIFY_TOKEN` from `.env`. Subscribe to **messages**.
3. Each person messages the Council's number once (opens the 24-hour window). Test: `python scripts\test_whatsapp.py`

What people can send the Council's number:
- **Any message or forwarded plan** → saved, reply "Got it: …", used in the next debate.
- **YES / NO** → answer to the Council's last question to them.
- **ask …** or a question ending in `?` → the Council debates and replies with the verdict.

### Companion app (Health + Wallet)
Open `companion-android` in Android Studio → Run on an Android 10+ phone. In the app: server address = the ngrok URL,
secret = `COMPANION_SHARED_SECRET`, allow the three permissions, press **Sync now**. It syncs every 15 minutes after that.
For Wallet alone, save the Council server address and matching secret, then tap **Allow notification access (for payments)** and enable **Council payment alerts** in Android settings. New supported outgoing payment alerts sync automatically. Reopen **Account** on the Council webpage to see the monthly spend under **Monthly budget**. The sync sends the merchant, amount, and posting time. The companion retries when connectivity returns.

No phone handy? `python scripts\fake_companion.py` sends one test day.

### Indian train schedules and fares
Enable [IRCTC | Indian Railway PNR Status](https://rapidapi.com/amiteshgupta/api/irctc-indian-railway-pnr-status) in your RapidAPI account. Put the subscribed app's key in the Council server's `.env` as `RAPIDAPI_KEY` and restart the server. Try “Can I travel from Bengaluru to Mysuru this Saturday?” Trip uses Bengaluru as the default origin when none is given, and displays the actual station codes used. City names such as Goa represent one station pair (Goa uses Madgaon).
 
The dated route lookup shows up to five scheduled trains and, where supplied, indicative one-way general-quota fares for one adult with the class indicated. Seat inventory, reservations, hotels and buses are outside this provider integration. Wallet continues to show your recorded balance when the complete trip cost is unknown. Without a key the existing labelled demo scenarios still work.

## How it works

```
question (webpage, WhatsApp or API)
  └─ context.py   gathers calendar, weather, phone data, forwarded plans, Circle replies (web search only if nothing else knows)
  └─ moderator.py
       ├─ gatekeepers over MCP: trip-mcp, outings-mcp, time-mcp → wallet-mcp (gets the real total)
       ├─ any veto? yes → "Not possible yet. Watching." → watcher re-checks → reconvene
       │            no  → advisors: health-mcp, family-mcp
       └─ vote + verdict; Gemini writes the lines → drafted actions → you approve / undo
```

```
app.py                  FastAPI: webpage, /api/ask, /api/act, /api/undo, /api/recheck, /api/override, /api/tts, /api/stt,
                        /auth/*, /whatsapp/webhook, /ingest/health, /ingest/wallet
council/servers/*.py    Six FastMCP servers, each with an `assess` tool (run one alone: python -m council.servers.trip)
council/context.py      Real data for one question
council/moderator.py    Veto rule, vote, verdict, the webpage's data shape
council/actions.py      Calendar add/undo, WhatsApp send/ask; bookings simulated until Phase 4
council/google.py       Google OAuth + Calendar
council/gemini.py       Question parsing, debate lines, forwarded plans, web search with links
council/whatsapp.py     Meta WhatsApp Cloud API
council/voice.py        ElevenLabs text-to-speech and speech-to-text
static/index.html       The Council webpage
companion-android/      Android companion (steps, phone-down sleep, payment alerts)
scripts/                test_keys, test_whatsapp, fake_companion, test_apify_bus (Phase 4)
data/scenarios.json     Labelled sample data (Goa and Mysuru demo trips)
```

## Next (Phase 4)
Swiggy MCP (Scenes, Dineout; Food as a new seat), LiteAPI hotels (sandbox), IRCTC trains via RapidAPI, redBus buses via Apify,
live watcher re-checks.
