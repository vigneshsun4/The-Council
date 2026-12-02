# The Council (Integrated Final Release)

**Team AROS · wHACKiest 2026 · Track 1: Make MCP Matter · Team ID 359de872**

Your apps, one table. Ask a life decision ("Can I do a Goa trip this weekend?", "Movies playing in Bengaluru", or "Find biryani near RVCE"). Six members, each an **MCP server** speaking for one of your apps, check your data and debate it. Gatekeepers can **veto** with hard facts; advisors weigh in. The Moderator gives a verdict and drafts actions you **approve one by one**. If the answer is "not yet", a **watcher** keeps checking and the Council **reconvenes** when something changes.

## What's integrated in this build

| Feature Area | Source / Providers | Status |
|---|---|---|
| **Sign-in & Calendar (TIME)** | Google OAuth 2.0 + Google Calendar (primary & selected calendars, pagination, "Events from Gmail", add & undo) | Real when signed in |
| **Trip (TRIP)** | Open-Meteo weather (global geocoding), Indian Railways schedules & fares via RapidAPI (`council/rail.py`), redBus via Apify + Flights via RapidAPI (`council/bus_flight.py`) | Real |
| **Outings & Movies (OUTINGS)** | BookMyShow cinema showtimes & city discovery (`council/bookmyshow.py`) + Swiggy Dineout & Swiggy Scenes MCP over PKCE OAuth (`council/swiggy_auth.py`, `council/swiggy_outings.py`) | Real |
| **Wallet (WALLET)** | Monthly budget + companion app UPI/payment alert sync (`Decimal` amounts, deduplication, preview mode) | Real once synced |
| **Health (HEALTH)** | Steps + phone-down sleep from the Android companion app | Real once synced |
| **Friends & Family** | The Circle via WhatsApp Cloud API (forward-to-save, YES/NO questions, approved messages, `wa.me` links) | Real |
| **Audio, Music, SFX & Voice** | ElevenLabs 8-speaker auto-assigned & disk-cached TTS (`/voice/speak`, `/api/tts`), ElevenLabs Scribe STT + Gemini WAV STT fallback (`/api/stt`), ambient home background music, procedural gem chimes & MP3 sound effects (`static/audio.js`, `static/sfx/`) | Real |

## Run it (Windows, PowerShell)

```powershell
cd "The-Council-Final"
.\.venv\Scripts\activate
# (If setting up fresh: py -3 -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements.txt)
if (!(Test-Path .env)) { Copy-Item .env.example .env }   # then fill in your API keys in .env
python scripts\test_keys.py                               # optional: verifies configured keys
python app.py                                             # open http://localhost:8000 (or APP_BASE_URL)
```

Tests:
```powershell
.\.venv\Scripts\python.exe -m pytest -q
```
Terminal demo without keys:
```powershell
.\.venv\Scripts\python.exe demo.py
```

### Google Sign-in & Calendar
Open **http://localhost:8000** (or your configured `APP_BASE_URL`) → Account → **Continue with Google**. Ensure your Google OAuth client includes `http://localhost:8000/auth/callback` (matching `APP_BASE_URL + "/auth/callback"`) as an Authorized Redirect URI.

### BookMyShow & Swiggy Outings
- **BookMyShow (no API key needed):** Open `#council` and ask `"movies playing in Bengaluru"` or `"BookMyShow events in Mumbai"`, then open **Actions** to see cinema findings and direct BookMyShow links.
- **Swiggy Dineout & Scenes:** Open `http://localhost:8000/auth/swiggy` (or click **Connect Swiggy** inside the Account drawer on localhost), complete Swiggy OAuth consent, and ask `"Find biryani near RVCE"`, `"Comedy events in Indiranagar"`, or `"Dining slots at NAME in AREA on YYYY-MM-DD"`.

### ElevenLabs Voice, Background Music & Sound Effects
- Ambient home music, UI transition sound effects (`static/sfx/*.mp3`), and procedural stone chimes work out of the box via Web Audio (`static/audio.js`) as soon as you interact with the page (toggle mute anytime with the header sound button).
- Add `ELEVENLABS_API_KEY` in `.env` (and optional `VOICE_*` overrides) to enable distinct ElevenLabs voices for Aros and every Council stone with local disk caching in `data/voice_cache/`, plus ElevenLabs Scribe microphone dictation (with automatic Gemini WAV fallback when ElevenLabs is unset).

### Trip (IRCTC, redBus, Flights & Weather)
- **Open-Meteo Weather:** Works automatically with no API key for any destination city worldwide.
- **IRCTC Trains & Flights:** Set `RAPIDAPI_KEY` in `.env`.
- **redBus Buses:** Set `APIFY_TOKEN` in `.env`.

### Companion App (Health + Wallet)
Open `companion-android` in Android Studio or install `Council-Companion.apk` on Android 10+, set the server URL and `COMPANION_SHARED_SECRET`, grant permissions, and tap **Sync now** (or run `python scripts\fake_companion.py` to send test data).
