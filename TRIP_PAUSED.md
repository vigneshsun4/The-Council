# Trip member: paused (2026-12-01)

State: `pytest -q` passes (120 tests). static/index.html is unchanged (identical to static/index.backup-before-trip.html). Nothing committed.

## Done
- Contract: council/trip/{models,cache,places}.py, docs/trip-plan.md, tests/fixtures/trip/chat_sample_*.json, tests/test_trip_contract.py
- Flights (lane A): council/trip/providers/flights.py, scripts/test_flights.py, tests/test_trip_flights.py. Gets real results for Bengaluru→Goa; none for Mysuru (MYQ). faster-flights 3.8.0 installed in the default Python.
- Buses (lane C): council/trip/providers/buses.py, scripts/test_apify_bus.py, tests/test_trip_buses.py. Offline only: APIFY_TOKEN is empty in .env.

## Stopped part-way (check before trusting)
- Trains (lane B): trains.py, scripts/test_irctc.py and tests/test_trip_trains.py exist; whether they are complete is unknown. Host is irctc1.p.rapidapi.com.
- Hotels (lane D): hotels.py exists, but its tests and scripts/test_liteapi.py were not written.
- Orchestrator (lane E): council/trip/orchestrator.py, chat.py and web.py don't exist; app.py, actions.py, store.py and moderator.py may have partial edits (they parse and tests pass).
- UI (lane G): static/trip.js not written; index.html untouched.

## Left, in order
1. Finish trains and hotels (with offline tests).
2. Lane E: orchestrator, /trip/chat, /trip/check, needs-input in /api/ask, hotel Approve/Undo.
3. Lane G: static/trip.js plus the scoped /* TRIP */ CSS.
4. Lane F: reviews (code and security). Then run pytest -q and the scripts/test_*.py scripts. Set APIFY_TOKEN first.

## Resume
Say "resume Trip". Claude reads this file and docs/trip-plan.md.
