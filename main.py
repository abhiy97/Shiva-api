import json
import os
from datetime import datetime
from urllib import request as urlrequest

from fastapi import FastAPI, Header, HTTPException
from google import genai
from google.genai import types
from pydantic import BaseModel

app = FastAPI(title="SHIVA Voice API")

API_KEY_HEADER = os.getenv("SHIVA_SHARED_SECRET", "shiva123")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
SHEETS_WEBHOOK_URL = os.getenv("SHEETS_WEBHOOK_URL", "").strip()
SHEETS_WEBHOOK_SECRET = os.getenv("SHEETS_WEBHOOK_SECRET", "").strip()


class VoiceRequest(BaseModel):
    text: str
    source: str = "iphone-shortcut"


class VoiceResponse(BaseModel):
    intent: str
    task: str = ""
    date_time: str = ""
    contact: str = ""
    sheet_action: str = ""
    party: str = ""
    amount: str = ""
    notes: str = ""
    sheet_logged: bool = False
    reply: str


def post_to_sheets(payload: dict) -> bool:
    if not SHEETS_WEBHOOK_URL:
        return False

    body = json.dumps(payload).encode("utf-8")
    req = urlrequest.Request(
        SHEETS_WEBHOOK_URL,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlrequest.urlopen(req, timeout=15) as resp:
        return 200 <= resp.status < 300


@app.get("/")
def home():
    return {"status": "SHIVA is running"}


@app.post("/voice", response_model=VoiceResponse)
def handle_voice(
    payload: VoiceRequest,
    x_shiva_key: str | None = Header(default=None),
):
    if x_shiva_key != API_KEY_HEADER:
        raise HTTPException(status_code=401, detail="Invalid SHIVA key")

    transcript = payload.text.strip()
    if not transcript:
        raise HTTPException(status_code=400, detail="Empty transcript")

    client = genai.Client()
    prompt = (
        "You are SHIVA, a concise voice assistant for iPhone Shortcuts. "
        "Classify the user's request into one intent: "
        "'reminder', 'note', 'calendar', 'whatsapp', 'sheet_entry', or 'general_assistant'. "
        "Extract: task, date_time, contact, sheet_action (append/update/expense/payment), "
        "party, amount, notes, and reply (1-2 short spoken sentences). "
        f"User said: {transcript}"
    )

    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=VoiceResponse,
        ),
    )

    data = json.loads(response.text or "{}")
    intent = data.get("intent", "general_assistant")
    sheet_logged = False
    reply = data.get("reply", "Done.")

    if intent == "sheet_entry":
        sheet_payload = {
            "secret": SHEETS_WEBHOOK_SECRET,
            "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "action": data.get("sheet_action") or "append",
            "party": data.get("party", ""),
            "amount": data.get("amount", ""),
            "notes": data.get("notes") or data.get("task") or transcript,
            "source": payload.source,
        }
        try:
            sheet_logged = post_to_sheets(sheet_payload)
            if not sheet_logged:
                reply = "Sheet webhook set nahi hai, par entry samajh aa gayi."
        except Exception:
            sheet_logged = False
            reply = "Sheet mein entry bhejte waqt error aaya."

    return VoiceResponse(
        intent=intent,
        task=data.get("task", ""),
        date_time=data.get("date_time", ""),
        contact=data.get("contact", ""),
        sheet_action=data.get("sheet_action", ""),
        party=data.get("party", ""),
        amount=data.get("amount", ""),
        notes=data.get("notes", ""),
        sheet_logged=sheet_logged,
        reply=reply,
    )
