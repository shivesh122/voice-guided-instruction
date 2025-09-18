# file: demo_voice_system.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from pathlib import Path
from typing import Optional
from gtts import gTTS
from fastapi.middleware.cors import CORSMiddleware
import hashlib
import asyncio

# ---------------- Setup ----------------
app = FastAPI(title="Demo Voice Guidance System")

# Allow requests from anywhere (for demo)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict this to your app domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
AUDIO_DIR = Path("./audio_cache")
AUDIO_DIR.mkdir(exist_ok=True)

# ---------------- Models ----------------
class InstructionRequest(BaseModel):
    letter: str
    step: int
    age_group: str  # '3-4', '5-6', '7-8'
    voice_profile: Optional[str] = "female_teacher"

class FeedbackRequest(BaseModel):
    handwriting_analysis: dict  # e.g. {"letter":"A","accuracy":78}
    child_profile: dict  # e.g. {"age_group":"5-6","voice_preference":"female_teacher"}

# ---------------- Letter Templates ----------------
LETTER_TEMPLATES = {
    "A": {
        "steps": {
            1: "Start at the top and draw a line going down and to the left.",
            2: "Now draw a line from the top going down and to the right.",
            3: "Finally, draw a line across the middle to connect both sides."
        },
        "completion": "Amazing job! Your letter A looks fantastic!"
    },
    "B": {
        "steps": {
            1: "Draw a vertical line from top to bottom.",
            2: "Make a small curve at the top.",
            3: "Make a bigger curve at the bottom."
        },
        "completion": "Great! You wrote the letter B!"
    },
    "C": {
        "steps": {
            1: "Start at the top and make a curve to the left.",
            2: "Curve down and finish at the bottom."
        },
        "completion": "Nice! You completed the letter C!"
    }
}

# ---------------- Simple TTS Function ----------------
async def generate_tts(text: str, voice_profile: str = "female_teacher", rate: float = 1.0) -> Path:
    # Create cache key
    key = hashlib.sha256(f"{text}_{voice_profile}".encode()).hexdigest()[:10] + ".mp3"
    out_path = AUDIO_DIR / key
    if out_path.exists():
        return out_path

    # Generate speech
    tts = gTTS(text=text, lang="en")
    tts.save(str(out_path))
    return out_path

# ---------------- API Endpoints ----------------
@app.post("/api/v1/voice/instruction")
async def voice_instruction(req: InstructionRequest):
    letter = req.letter.upper()
    if letter not in LETTER_TEMPLATES:
        raise HTTPException(status_code=404, detail="Letter not found")
    steps = LETTER_TEMPLATES[letter]["steps"]
    text = steps.get(req.step)
    if not text:
        raise HTTPException(status_code=400, detail="Step not found")
    
    # Map age group to speaking rate
    age_rate = {"3-4": 0.7, "5-6": 0.85, "7-8": 1.0}.get(req.age_group, 1.0)
    path = await generate_tts(text, req.voice_profile, age_rate)
    return {
        "audio_url": f"/local_audio/{path.name}",
        "text_content": text
    }

@app.post("/api/v1/voice/feedback")
async def voice_feedback(req: FeedbackRequest):
    analysis = req.handwriting_analysis
    letter = analysis.get("letter", "").upper()
    acc = int(analysis.get("accuracy", 0))

    # Simple feedback logic
    if acc >= 90:
        text = "Perfect! Outstanding work!"
    elif acc >= 75:
        text = "Great job! You're doing really well!"
    elif acc >= 50:
        text = "Good try! Let's practice this a bit more."
    else:
        text = "That's okay! Let's try slower strokes and start at the top."

    rate = {"3-4":0.7,"5-6":0.85,"7-8":1.0}.get(req.child_profile.get("age_group"), 1.0)
    path = await generate_tts(text, req.child_profile.get("voice_preference","female_teacher"), rate)
    return {
        "feedback_audio_url": f"/local_audio/{path.name}",
        "feedback_text": text
    }

# ---------------- Serve Audio Files ----------------
from fastapi.staticfiles import StaticFiles
app.mount("/local_audio", StaticFiles(directory=str(AUDIO_DIR)), name="local_audio")

# ---------------- Run ----------------
# To run: uvicorn demo_voice_system:app --reload --port 8000
