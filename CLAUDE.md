# TalkBetter — Context for AI coding sessions

Read this first, then read `docs/spec.html` (open it in a browser — it's the
authoritative, detailed build spec). This file is the quick orientation.

## What this is
An app that helps a non-native English speaker (the owner, Mahesh)
improve spoken English along four axes: **filler words, speaking pace, grammar,
clarity, and American accent**. Audio is captured in the browser and analyzed by
a Python backend. It runs on the owner's machine or a Raspberry Pi (`deploy/pi/`);
speech-to-text, feedback and pronunciation scoring are cloud APIs; the only local model is the small,
optional, experimental American-accent score.

## Current status
**Built and in use.** All four phases and the 30-day program are implemented and tested
(`cd backend && python -m pytest`). Runs as a service on a PiFleet Pi.

## Tech stack
- **Frontend:** React + Vite (`frontend/`). Mic capture via browser `MediaRecorder`.
- **Backend:** FastAPI + Uvicorn (`backend/`).
- **Transcription:** **Groq-hosted Whisper** (`TRANSCRIPTION_PROVIDER=groq`, needs `GROQ_API_KEY`) — Phase 1.
- **Grammar/clarity:** **Claude** (`LLM_PROVIDER=anthropic`, needs `ANTHROPIC_API_KEY`) — Phase 2.
- **Accent:** **Azure Pronunciation Assessment** (`PRONUNCIATION_PROVIDER=azure`, needs key + region) — Phase 3.
- Local providers (faster-whisper, wav2vec2 + espeak-ng) and the OpenAI LLM path were removed
  (Dec 2026) so the backend fits a Pi; they are in git history if ever needed.
- **ffmpeg** must be on the host (audio transcode for Azure).

## Build phases (do in order; each has acceptance criteria in spec.html)
1. **Phase 1 — Transcription + pace + fillers.** Needs a Groq key. First working loop.
2. **Phase 2 — Grammar + clarity.** Needs an LLM key.
3. **Phase 3 — American accent.** Reference-based (user reads a sentence). Azure.
4. **Phase 4 — Progress tracking & polish.** Optional; SQLite history + charts.

## Where things live
- API contract / response shapes: `backend/app/models/schemas.py` (single source of truth).
- Endpoint orchestration: `backend/app/routers/analysis.py` (`POST /api/analyze`).
- Services: `backend/app/services/{transcription,filler_pace,llm_feedback,pronunciation}.py`
  (`transcription.py` dispatches to `transcription_groq.py`; `pronunciation.py` to `pronunciation_azure.py`).
- Config (reads `.env`): `backend/app/config.py`; template in `backend/.env.example`.
- Read-aloud headline score (`pron_score`): `backend/app/services/accent_score.py`, our own blend from Azure's raw
  scores (weakest 20% of sounds x completeness). It measures clarity, **not** accent; the UI says "Pronunciation clarity".
  Re-score saved audio without storing anything: `cd backend && .venv/bin/python -m scripts.rescore_recordings [name part]`.
- Experimental `accent.american_score`: `backend/app/services/american_accent.py` (CommonAccent accent classifier, the one
  local model, ONNX Runtime). Off unless `models/commonaccent-ecapa.onnx` sits next to the DB (Pi: `/var/lib/talkbetter/models/`,
  copied by hand; rebuild with `backend/scripts/export_accent_model.py`). Kept out of the program scores.
- `SAVE_RECORDINGS=true` archives accent-practice audio + its sentence to `data/recordings/`
  (`services/recordings.py`).
- Pi deploy: `deploy/pi/deploy.sh [host]` from a laptop (rsync + install + key edit + check), or `deploy/pi/install.sh` on the Pi (rerunnable; `/opt/talkbetter`, keys in `/etc/talkbetter/env`,
  data in `/var/lib/talkbetter`, `talkbetter.service` on 127.0.0.1:8300, HTTPS via `tailscale serve`).
  The backend serves the built frontend (`frontend/dist`) on the same origin when it exists.
- **Deploy on merge:** a push to `main` runs `.github/workflows/deploy.yml` on the PiFleet runner (delta):
  `deploy/ci/test.sh`, then `deploy/ci/deploy.sh echo` through the PiFleet deploy gate (`talkbetter-host`
  backup / install / restart, health-checked), then a Telegram message (`deploy/ci/notify.sh`). PRs run
  `test.yml` on GitHub. So **merging a PR ships it**: keep `main` deployable. The pipeline never touches the
  unit or `/etc/talkbetter/env`; those come from `deploy/pi/` (run by hand). Installed files under
  `/opt/talkbetter` belong to the `talkbetter` user. `[skip ci]` skips a deploy; revert to roll back.
- Frontend entry: `frontend/src/App.jsx` (has both "free speaking" and "accent practice" modes).
- **Phase 4 (built): profiles + progress.** SQLite layer `backend/app/db.py` (stdlib `sqlite3`, DB at
  `data/talkbetter.db`, gitignored); persistence/queries `backend/app/services/storage.py`; endpoints
  `backend/app/routers/{profiles,history}.py` (`GET/POST /api/profiles`, `GET /api/history`).
  Frontend: `ProfilePicker.jsx` (name-only, no auth) + `Dashboard.jsx` (Chart.js trends + streak).
  `/api/analyze` takes an optional `profile_id` form field; when present the session is saved and the
  response includes `session_id`. Persistence works even before Phases 1–3 land (metrics nullable).
- **30-day program (built, the default view).** 30 days × 30 min. Content in
  `backend/app/services/program_content.py`; scoring + assembly in `services/program.py`; endpoints
  `GET /api/program[?profile_id=]` and `GET /api/program/benchmarks?profile_id=`, `POST /api/program/restart?profile_id=` (clears the profile's scores and
  history after a DB backup) (`routers/program.py`).
  Every day opens with a **fixed benchmark** (same read-aloud passage + a 90 s opinion answer with a
  rotating topic in a fixed format). Only the first take per day is stored (`benchmark_results`,
  UNIQUE per day+part), so the weekly trend is honest. Practice results live in
  `program_activity_results` keyed `(profile_id, day, activity_id)`. `/api/analyze` takes
  `program_day` + `activity_id`; speak activities also get `llm_feedback.assess_speaking` (confidence /
  structure / vocabulary rubric, schema-enforced output via `messages.parse`). **Don't change the benchmark passage, prompt format,
  rubric anchors or scoring weights mid-program** — that moves the denominator. Frontend: `Program.jsx`.

## Conventions
- Keep `schemas.py` and the API section of `docs/spec.html` in sync — the frontend trusts those field names.
- Later-phase fields (`language`, `accent`) are nullable; the frontend renders only present sections,
  so a partially-built backend still works end to end.
- Don't commit `.env` or anything under `data/recordings/` (already gitignored).
- Transcription, LLM and pronunciation providers must each stay behind a single dispatch
  (`transcription.transcribe`, `llm_feedback.analyze`, `pronunciation.assess`) so switching is a config change, not a code change.

## Running locally
Backend: `cd backend && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && cp .env.example .env && uvicorn app.main:app --reload`
Frontend: `cd frontend && npm install && npm run dev`
Then open http://localhost:5173 . API docs at http://127.0.0.1:8000/docs .

## Owner notes
- Mahesh is comfortable with dev tools. He'll supply API keys in `.env` himself.
- Goal is both to **improve his English** and to **own/extend the project** — favor clean,
  extensible code over shortcuts.
