import os
from fastapi import FastAPI, Header, HTTPException
from google import genai
from pydantic import BaseModel

app = FastAPI(title="SHIVA Voice API")

API_KEY_HEADER = os.getenv("SHIVA_SHARED_SECRET", "shiva123")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


class VoiceRequest(BaseModel):
    text: str
    source: str = "iphone-shortcut"


class VoiceResponse(BaseModel):
    intent: str
    reply: str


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
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=(
            "You are SHIVA, a concise voice assistant for iPhone Shortcuts. "
            "Reply in 1-2 short sentences suitable for speaking out loud. "
            f"User said: {transcript}"
        ),
    )

    reply_text = (response.text or "Done.").strip()
    return VoiceResponse(intent="general_assistant", reply=reply_text)
