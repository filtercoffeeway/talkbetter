"""TalkBetter FastAPI entrypoint.

Run (from backend/):
    uvicorn app.main:app --reload
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.db import init_db
from app.routers import analysis, history, profiles, program
from app.services import llm_feedback, pronunciation, transcription


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    def line(label: str, on: bool, detail: str, hint: str) -> None:
        state = "ON " if on else f"OFF — {hint}"
        print(f"  {label.ljust(31)}{state} [{detail}]")

    line("Phase 1 (transcription/pace):", transcription.is_available(),
         transcription.describe(), "set GROQ_API_KEY in " + settings.keys_file)
    line("Phase 2 (grammar/clarity LLM):", llm_feedback.is_available(),
         settings.anthropic_model, "set ANTHROPIC_API_KEY in " + settings.keys_file)
    line("Phase 3 (accent):", pronunciation.is_available(),
         settings.pronunciation_provider, "set AZURE_SPEECH_KEY/REGION in " + settings.keys_file)
    yield


app = FastAPI(title="TalkBetter API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(analysis.router, prefix="/api")
app.include_router(profiles.router, prefix="/api")
app.include_router(history.router, prefix="/api")
app.include_router(program.router, prefix="/api")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


# Serve the built frontend (frontend/dist, from `npm run build`) on the same
# origin as the API, so one process serves everything on a host like the Pi.
# In development the Vite dev server serves the frontend instead.
if settings.frontend_dist.is_dir():
    app.mount("/", StaticFiles(directory=settings.frontend_dist, html=True), name="frontend")
