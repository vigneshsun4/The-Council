# WhatsApp PC agent: paused (2026-12-01)

State: code complete and tested offline, **not yet run against a real phone**. `pytest -q` → 31 passed.
`node --check whatsapp-agent/index.js` → OK. Nothing committed. `.env` files untouched.

No `WA_AGENT_ENABLED` flag was needed: nothing is broken. The agent is effectively off until `WA_AGENT_SECRET` is set
(without it `agent_online()` is False and `/whatsapp/agent-inbound` always returns 401), so the app behaves as before:
Cloud API (inside the 24-hour window) → wa.me link.

## Done
- `whatsapp-agent/index.js`, `package.json` (whatsapp-web.js 1.34.8, express 5.3.0, qrcode-terminal 0.12.0, dotenv 18.0.10),
  `.env.example`: LocalAuth + QR, reconnect backoff 5/15/60 s, Express on 127.0.0.1 with X-Agent-Secret,
  `GET /health`, `POST /send` (normalize, demo list, getNumberId, queue with 2–5 s gap), inbound filters
  (status, fromMe, groups, demo list, @lid → phone) and forward to `/whatsapp/agent-inbound` with 3 retries.
- `council/wa_agent.py`: `agent_status`, `agent_online` (15 s cache), `send_via_agent`.
- `council/whatsapp.py`: `normalize`, `wa_me_link` (`wa_me` alias), hints, demo list (`allowed`, `is_allowed`),
  `resolve`, `send` (agent → cloud if window open → wa.me), `reply`, `send_text`/`send_template` result dicts,
  `parse_webhook` with id/name, `parse_statuses` with hints.
- `council/store.py`: tables `circle`, `wa_seen`; `upsert_circle`, `list_circle`, `find_circle_by_name`, `window_open`, `mark_seen`.
- `app.py`: Cloud webhook dedupe + circle + BackgroundTasks; `POST /whatsapp/agent-inbound`; JOIN/HI reply;
  `GET /whatsapp/status` and `POST /whatsapp/send` (X-Council-Admin).
- `council/actions.py` (message/ask via `send()`, UI keys kept, `send` added), `council/watcher.py` (uses `send`).
- `council/config.py`, `.env.example`, `.gitignore`, `scripts/test_whatsapp.py` (`--via auto|agent|cloud`), `README.md`.
- `tests/conftest.py` (offline, real `.env` WhatsApp values blanked), `tests/test_whatsapp.py` (24 tests).

## 2026-12-02 progress
- `npm install` done in `whatsapp-agent/` (node_modules present). npm blocked puppeteer's postinstall, and a manual
  `npx puppeteer browsers install chrome` fails to unzip on this PC (stops at 4.6 MB). Fix: `index.js` now picks
  `WA_AGENT_BROWSER` → puppeteer Chromium → installed Chrome/Edge. Smoke test (secret from env var, port 3999) launched
  Edge and printed the QR; the unlinked session was deleted. README + `whatsapp-agent/.env.example` updated.
- @lid hardening: `resolveSender()` (getContact → getContactLidAndPhone) runs before the demo-list check; drops log
  `dropped: unresolved @lid` / `dropped: not in demo list (…1234)`; `DEBUG_INBOUND=1` adds one `inbound-debug` line per
  message; `forward()` returns `{ ok, status }`. Fake-client harness: 8 cases (c.us/lid, resolved/unresolved, in/out of
  demo list) all correct, no text logged. README troubleshooting table + `scripts/test_whatsapp.py` log guide added.
- Live bug (2026-12-02): @lid senders resolved to the LID's own digits (Contact.number = userid = LID), so the demo list
  dropped everything. Fixed: resolveSender tries cache → getContactLidAndPhone (5 s timeout) → contact.number →
  contact.id → chat.id, all through isRealPhone() (rejects LID digits, ':device' suffix stripped). LID→phone cache in
  .wwebjs_auth/lid-cache.json (≤500, atomic write, `WA_AGENT_LID_CACHE` overrides path), learned after /send (not awaited)
  and from allowed inbound senders only. Debug line shows lid= and phone= separately plus method=. Reviewed; fake-client
  harnesses (scratchpad) pass 19 cases. Next: user retests live with DEBUG_INBOUND=1.
- Still waiting on the user: create both `.env` files (same `WA_AGENT_SECRET`), then scan the QR.

## Left, in order
1. Live test: fill both `.env` files, `npm install` + `npm start` in `whatsapp-agent/`, scan the QR, send JOIN,
   `python scripts\test_whatsapp.py <number> "hello" --via agent`, approve a "message" action in the UI
   (full steps in README → "WhatsApp PC agent").
2. Fix whatever the live test shows (most likely: @lid sender lookup, Chromium/puppeteer start-up on Windows).
3. Optional: X-Hub-Signature-256 check on the Cloud webhook (`WHATSAPP_APP_SECRET`); it's still unsigned.
4. Optional: show "WhatsApp PC agent" in the startup status list in `app.py` (`status_flags`); left out to avoid UI changes.

## Half-done
Nothing. No file is partially edited.

## Resume
Say **"resume WhatsApp"**. Claude reads this file and continues with "Left" step 1.
