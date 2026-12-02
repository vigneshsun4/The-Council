"""The Council: FastAPI backend + the webpage.
Run:  python app.py   (or: uvicorn app:app --reload --port 8000)   then open http://localhost:8000"""
import asyncio
import secrets
from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.sessions import SessionMiddleware

from council import config, gemini, google, store, voice, whatsapp, actions  # noqa: E402
from council.moderator import run_session  # noqa: E402
from council.swiggy_auth import router as swiggy_router, token_for as swiggy_token_for  # noqa: E402
from council.watcher import check_watches  # noqa: E402

STATIC = Path(__file__).resolve().parent / "static"
scheduler = AsyncIOScheduler()
SHOWCASE = {"Neel": 12000, "Pranav": 9000, "Vignesh": 10000}


@asynccontextmanager
async def lifespan(app):
    scheduler.add_job(check_watches, "interval", minutes=config.WATCH_INTERVAL_MIN)
    scheduler.start()
    print(f"\n  The Council is running:  {config.APP_BASE_URL}\n")
    for name, on in status_flags().items():
        print(f"  [{'on' if on else '--'}] {name}")
    print()
    greeting_task = asyncio.create_task(asyncio.to_thread(voice.warm_greeting))
    yield
    greeting_task.cancel()
    scheduler.shutdown()


app = FastAPI(title="The Council", lifespan=lifespan)
app.include_router(swiggy_router)
app.add_middleware(SessionMiddleware, secret_key=config.SESSION_SECRET, same_site="lax", max_age=14 * 24 * 3600)
if STATIC.exists():
    app.mount("/static", StaticFiles(directory=STATIC), name="static")


def email_of(request: Request) -> str | None:
    return request.session.get("email")


def status_flags() -> dict:
    return {"Google sign-in + Calendar": google.enabled(), "Gemini (debate + web search)": gemini.enabled(),
            "ElevenLabs voice": voice.enabled(), "WhatsApp Cloud API": whatsapp.enabled(),
            "Circle recipients": bool(config.recipients())}


# ---------------- page ----------------
@app.get("/", response_class=HTMLResponse)
def index():
    page = STATIC / "index.html"
    return FileResponse(page) if page.exists() else HTMLResponse("<h1>The Council</h1><p>static/index.html missing. API docs: /docs</p>")


@app.get("/api/status")
def api_status():
    return {"live": True, "stt_provider": "ElevenLabs" if voice.enabled() else "Gemini" if gemini.enabled() else None, **status_flags()}


# ---------------- Google sign-in ----------------
@app.get("/auth/login")
def auth_login(request: Request):
    if not google.enabled():
        return RedirectResponse("/#council")
    state = secrets.token_urlsafe(16)
    request.session["oauth_state"] = state
    return RedirectResponse(google.login_url(state))


@app.get("/auth/callback")
def auth_callback(request: Request, code: str = "", state: str = "", error: str = ""):
    if error or not code or state != request.session.get("oauth_state"):
        return RedirectResponse("/?signin=failed#council")
    user = google.finish_login(code)
    request.session["email"] = user["email"]
    return RedirectResponse("/?signin=ok#council")


@app.post("/auth/logout")
def auth_logout(request: Request):
    request.session.clear()
    return {"ok": True}


class Showcase(BaseModel):
    name: str


@app.post("/api/showcase")
def showcase(body: Showcase, request: Request):
    """One-click showcase profiles (no Google): sample calendar, real everything else."""
    name = body.name if body.name in SHOWCASE else "Neel"
    email = f"{name.lower()}@showcase.council"
    store.upsert_user(email, name, {})
    if not store.get_user(email)["budget"] or store.get_user(email)["budget"] == 10000:
        store.set_budget(email, SHOWCASE[name])
    request.session["email"] = email
    return me(request)


@app.get("/api/me")
def me(request: Request):
    u = store.get_user(email_of(request))
    swiggy_ok = bool(swiggy_token_for(request.session.get("swiggy_grant", "")))
    if not u:
        return {"user": None, "google": google.enabled(), "swiggy": swiggy_ok}
    return {"user": {"name": u["name"], "email": u["email"], "budget": u["budget"],
                     "google": bool(u["tokens"].get("access_token")), "demo": u["email"].endswith("@showcase.council"),
                     "swiggy": swiggy_ok},
            "plans": store.list_plans(u["email"]), "spend": store.month_spent()[0],
            "phone": bool(store.recent_health(1) or store.month_spent()[1]), "flags": status_flags()}


class Budget(BaseModel):
    budget: int


@app.post("/api/budget")
def set_budget(body: Budget, request: Request):
    e = email_of(request)
    if not e:
        raise HTTPException(401, "Sign in first")
    store.set_budget(e, max(0, body.budget))
    return {"ok": True}


class Plan(BaseModel):
    what: str
    when: str = ""


@app.post("/api/plans")
def add_plan(body: Plan, request: Request):
    pid = store.add_plan(email_of(request), body.what, body.when, source="web")
    return {"id": pid}


@app.delete("/api/plans/{pid}")
def del_plan(pid: int):
    store.delete_plan(pid)
    return {"ok": True}


# ---------------- the Council ----------------
class Ask(BaseModel):
    question: str
    phone: str | None = None


def ui_actions(sid: int) -> list[dict]:
    out = []
    for a in store.list_actions(sid):
        st = {"pending": "pending", "approved": "done", "undone": "pending", "skipped": "skipped"}.get(a["status"], "pending")
        out.append({"id": f"a{a['id']}", "sid": a["id"], "m": a["m"], "type": a["type"], "verb": a["verb"], "title": a["title"],
                    "pv": a["pv"], "undo": a["undo"], "status": st, "live": True})
    return out


def packed(result: dict, sid: int) -> dict:
    return {"session_id": sid, "scn": result["ui"], "actions": ui_actions(sid), "status": result["status"],
            "verdict": result["verdict"], "summary": result.get("ctx_summary")}


@app.post("/api/ask")
async def api_ask(body: Ask, request: Request):
    e = email_of(request)
    result = await run_session(body.question, email=e, swiggy_grant=request.session.get("swiggy_grant", ""))
    sid = store.save_session(result, e)
    if result["status"] == "watching":
        circle = list(config.recipients().keys())
        store.add_watch(sid, body.question, body.phone or (circle[0] if circle else None), e)
    return packed(result, sid)


class SessionRef(BaseModel):
    session_id: int


@app.post("/api/recheck")
async def api_recheck(body: SessionRef, request: Request):
    """Demo button: the watcher re-checks now (until live seat data arrives, the sample 'opens a seat')."""
    old = store.get_session(body.session_id)
    if not old:
        raise HTTPException(404)
    result = await run_session(old["question"], recheck=True, email=email_of(request),
                               swiggy_grant=request.session.get("swiggy_grant", ""))
    sid = store.save_session(result, email_of(request))
    out = packed(result, sid)
    if result["status"] == "decided" and old.get("status") == "watching":
        trip = next((o for o in result["opinions"] if o["member"] == "TRIP"), None)
        out["scn"]["changes"] = [f"Trip: {trip['reason']}" if trip else "Trip: seats opened.",
                                 "Verdict changed from “Watching” to “Go”.", "New actions were drafted. Each one needs your approval."]
        for w in store.active_watches():
            if w["session_id"] == body.session_id:
                store.close_watch(w["id"])
    return out


@app.post("/api/override")
def api_override(body: SessionRef):
    old = store.get_session(body.session_id)
    if not old:
        raise HTTPException(404)
    if not any(a for a in store.list_actions(body.session_id)):
        store.add_actions(body.session_id, old.get("override_drafts", []))
    return {"actions": ui_actions(body.session_id)}


@app.post("/api/act/{action_id}")
async def api_act(action_id: int, request: Request):
    a = store.get_action(action_id)
    if not a:
        raise HTTPException(404)
    u = store.get_user(email_of(request))
    try:
        res = await asyncio.to_thread(actions.execute, a, email_of(request), u["name"] if u else None)
    except Exception as ex:
        return JSONResponse({"error": str(ex)}, status_code=502)
    if res.get("error"):
        return JSONResponse({"error": res["text"]}, status_code=400)
    store.set_action(action_id, "approved", res)
    return res


@app.post("/api/undo/{action_id}")
async def api_undo(action_id: int, request: Request):
    a = store.get_action(action_id)
    if not a:
        raise HTTPException(404)
    try:
        res = await asyncio.to_thread(actions.undo, a, email_of(request))
    except Exception as ex:
        return JSONResponse({"error": str(ex)}, status_code=502)
    store.set_action(action_id, "undone", {})
    return res


# ---------------- voice (ElevenLabs) ----------------
class Speak(BaseModel):
    text: str = Field(min_length=1, max_length=600)
    who: str = "aros"


class VoiceLine(BaseModel):
    text: str = Field(min_length=1, max_length=600)
    speaker: str


@app.get("/voice/config")
async def voice_config():
    try:
        return await asyncio.to_thread(voice.voice_config)
    except voice.VoiceError as exc:
        raise HTTPException(exc.status, str(exc)) from None


@app.post("/voice/speak")
async def voice_speak(body: VoiceLine):
    try:
        path = await asyncio.to_thread(voice.cached_audio, body.text, body.speaker)
    except voice.VoiceError as exc:
        raise HTTPException(exc.status, str(exc)) from None
    except OSError:
        raise HTTPException(503, "Voice cache unavailable.") from None
    return FileResponse(path, media_type="audio/mpeg", headers={"Cache-Control": "private, no-store"})


@app.post("/api/tts")
async def api_tts(body: Speak):
    return await voice_speak(VoiceLine(text=body.text, speaker="family" if body.who == "friends" else body.who))


@app.post("/api/stt")
async def api_stt(file: UploadFile = File(...)):
    if not voice.enabled() and not gemini.enabled():
        raise HTTPException(503, "Server dictation is unavailable.")
    limit = 8 * 1024 * 1024
    data = await file.read(limit + 1)
    if not data or len(data) > limit:
        raise HTTPException(413 if data else 400, "Record a short question and try again.")
    mime = (file.content_type or "audio/webm").split(";")[0]
    try:
        if voice.enabled():
            text = await asyncio.to_thread(voice.stt, data, file.filename or "speech.webm", mime)
        else:
            text = await asyncio.to_thread(gemini.transcribe, data, mime)
    except Exception as ex:
        print("[dictation] transcription failed:", type(ex).__name__)
        raise HTTPException(502, "Transcription failed. Try recording again.") from ex
    return {"text": text}


# ---------------- WhatsApp (Meta Cloud API webhook) ----------------
@app.get("/whatsapp/webhook", response_class=PlainTextResponse)
def wa_verify(request: Request):
    q = request.query_params
    if q.get("hub.mode") == "subscribe" and q.get("hub.verify_token") == config.WHATSAPP_VERIFY_TOKEN:
        return q.get("hub.challenge", "")
    raise HTTPException(403)


@app.post("/whatsapp/webhook")
async def wa_incoming(request: Request):
    payload = await request.json()
    for m in whatsapp.parse_webhook(payload):
        asyncio.create_task(handle_whatsapp(m["from"], m["text"]))
    return {"ok": True}


async def handle_whatsapp(sender: str, text: str):
    """YES/NO → a Circle reply. 'ask …' or a question → the Council answers. Anything else → forward-to-save."""
    name, t = whatsapp.name_for(sender), text.strip()
    word = t.upper().strip(" .!")
    if word in ("YES", "NO", "Y", "N", "HAAN", "NAHI"):
        q = store.pop_pending_ask(sender) or "Free that day?"
        ans = "YES" if word in ("YES", "Y", "HAAN") else "NO"
        store.add_reply(sender, name, q, ans)
        whatsapp.send_text(sender, f"Thanks! I'll tell the Council you said {ans}.")
        return
    if t.lower().startswith("ask ") or (t.endswith("?") and len(t) < 160):
        q = t[4:] if t.lower().startswith("ask ") else t
        result = await run_session(q)
        sid = store.save_session(result)
        if result["status"] == "watching":
            store.add_watch(sid, q, sender)
        lines = [f"⚖️ {result['verdict']}"] + [f"• {o['member'].title()}: {o.get('line') or o['reason']}" for o in result["opinions"]]
        whatsapp.send_text(sender, "\n".join(lines))
        return
    plan = await asyncio.to_thread(gemini.extract_plan, t)
    store.add_plan(None, plan["what"], plan["when"], plan["place"], plan["who"] or name, source="whatsapp")
    bits = " · ".join(b for b in (plan["what"], plan["when"], plan["place"]) if b)
    whatsapp.send_text(sender, f"Got it: {bits}")


# ---------------- companion app (Health + Wallet) ----------------
class HealthIn(BaseModel):
    day: str | None = None
    steps: int | None = None
    sleep_hours: float | None = None


class SpendItem(BaseModel):
    merchant: str = "Payment"
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    at: str = ""


class WalletIn(BaseModel):
    preview: bool = False
    day: str | None = None
    items: list[SpendItem] = []


def check_secret(secret: str | None):
    if secret != config.COMPANION_SHARED_SECRET:
        raise HTTPException(401, "Wrong companion secret")


@app.post("/ingest/health")
def ingest_health(body: HealthIn, x_companion_secret: str | None = Header(None)):
    check_secret(x_companion_secret)
    store.put_health(body.day or date.today().isoformat(), body.steps, body.sleep_hours)
    return {"ok": True}


@app.post("/ingest/wallet")
def ingest_wallet(body: WalletIn, x_companion_secret: str | None = Header(None)):
    check_secret(x_companion_secret)
    if body.preview:
        return {"ok": True, "preview": True, "month_spent": store.month_spent()[0]}
    store.add_spends(body.day or date.today().isoformat(), [i.model_dump() for i in body.items])
    return {"ok": True, "month_spent": store.month_spent()[0]}


# ---------------- watcher + legacy API ----------------
@app.get("/watches")
def watches():
    return store.active_watches()


@app.post("/watches/check")
async def check_now():
    return await check_watches()


@app.post("/session")
async def session(body: Ask, request: Request):
    """Original MVP endpoint (kept for scripts): full raw result."""
    result = await run_session(body.question, email=email_of(request),
                               swiggy_grant=request.session.get("swiggy_grant", ""))
    sid = store.save_session(result, email_of(request))
    if result["status"] == "watching":
        store.add_watch(sid, body.question, body.phone, email_of(request))
    return {"session_id": sid, **{k: v for k, v in result.items() if k != "ui"}, "actions": store.list_actions(sid)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=config.LOCAL_PORT, reload=False)
