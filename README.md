# TalkBetter 🎙️

**A private speaking coach for non-native English speakers.**
Record yourself in the browser and get feedback on filler words, pace, grammar,
clarity, confidence, how well you structure your thoughts, and your American accent,
and follow a **30-day, 30-minutes-a-day program** that measures your progress honestly.

It runs on your own machine or a Raspberry Pi; the heavy lifting is done by three
cloud APIs (Groq for speech-to-text, Claude for feedback, Azure for accent scoring),
so it needs no GPU or big downloads (see [Privacy](#privacy)).

---

## What you get

### 📅 30 Days to Confident English
A structured 30-day course, 30 minutes a day:

| Part | Time | What you do |
|---|---|---|
| **Daily benchmark** | 5 min | Read the **same passage** aloud and answer a **90-second question** (the topic changes daily, the format never does). Only your first take counts, so the score is an honest measure you can compare week to week. |
| **Pronunciation** | 8 min | Two sentences that drill the day's sounds, with a 🔊 button to hear them in American English first. |
| **Speaking practice** | 17 min | Two open-ended answers practising one technique: silent pauses instead of "um", answering first, PREP, STAR stories, small talk, disagreeing politely, and interview answers. |

The weeks build on each other: **sounds & filler awareness → rhythm & structured
thinking → real conversations → confidence under pressure**. Review days (7, 14, 21, 28)
repeat earlier prompts so you can hear the difference. A trend chart and a
week-by-week table show whether your benchmark is going up.

### 🎤 Practice
Free speaking with instant feedback, or read any sentence you like for accent scoring.

### 📈 Progress
Your history across all sessions: pace, fillers, clarity and pronunciation over time, plus a practice streak.

### What each recording is scored on

| Feedback | How | Needs |
|---|---|---|
| Transcript, words per minute, long pauses | Whisper hosted by [Groq](https://groq.com) | Groq API key |
| Filler words ("um", "like", "you know", …) | counted on the transcript | Groq API key |
| Pronunciation clarity (per word and per sound) | [Azure Pronunciation Assessment](https://learn.microsoft.com/azure/ai-services/speech-service/how-to-pronunciation-assessment) | Azure Speech key + region, `ffmpeg` |
| Grammar you can hear, clarity | Claude | Anthropic API key |
| Confidence, structure (thought process), vocabulary, and a "say it like this" rewrite | Claude, scored against a fixed rubric | Anthropic API key |

The Groq key is required; each of the other two turns on its section when added.

---

## Quick start (macOS / Linux)

### 1. Install the prerequisites

| | macOS ([Homebrew](https://brew.sh)) | Ubuntu / Debian |
|---|---|---|
| Python 3.11+, Node.js 18+, ffmpeg | `brew install python node ffmpeg` | `sudo apt install python3 python3-venv nodejs npm ffmpeg` |

> **Ubuntu 22.04 or older:** the `nodejs` package is too old for the frontend. Install Node 18+ from [nodejs.org](https://nodejs.org) or [NodeSource](https://github.com/nodesource/distributions) instead.
>
> **Windows:** use [WSL2](https://learn.microsoft.com/windows/wsl/install) with Ubuntu and follow the Linux steps. This hasn't been tested.

### 2. Get the code and start it

```bash
git clone https://github.com/filtercoffeeway/talkbetter.git
cd talkbetter
./start.sh
```

`start.sh` checks the prerequisites, creates a Python virtual environment, installs
everything, creates `backend/.env`, and starts both servers.

Then open **http://localhost:5173**, create a profile with your name, and allow microphone access.

### 3. Add your API keys

Put them in `backend/.env`, then restart with `./restart.sh`:

```bash
GROQ_API_KEY=gsk_...            # required: console.groq.com/keys
ANTHROPIC_API_KEY=sk-ant-...    # grammar, clarity, confidence, structure: platform.claude.com → API keys
AZURE_SPEECH_KEY=...            # accent scoring: an Azure "Speech" resource (free F0 tier is enough)
AZURE_SPEECH_REGION=eastus
```

Rough cost for daily practice: Groq transcription is cents a month, Azure's free
tier covers read-aloud scoring, and Claude is well under a dollar a day with the
default model (Claude Sonnet).

### Stop / restart

```bash
./stop.sh
./restart.sh
```

Logs go to `backend.log` and `frontend.log` in the repo root.

---

## Run it on a Raspberry Pi

Nothing heavy runs locally, so a Pi 4 is plenty (64-bit Pi OS).

**From your laptop, in one go** (the Pi needs no GitHub access):

```bash
git clone https://github.com/filtercoffeeway/talkbetter.git && cd talkbetter
./deploy/pi/deploy.sh echo        # any ssh host or alias; defaults to echo
```

It (1) pulls `main`, copies it to the Pi and runs the installer there, (2) opens
`/etc/talkbetter/env` in nano on the Pi for you to type the API keys, and (3)
restarts the service, checks it and prints the HTTPS address. Rerun it for every
update and answer `n` at the keys step.

**Or on the Pi itself:**

```bash
git clone https://github.com/filtercoffeeway/talkbetter.git && cd talkbetter
sudo ./deploy/pi/install.sh
sudo nano /etc/talkbetter/env          # add the keys
sudo systemctl restart talkbetter
```

The script installs the packages, builds the web UI, and runs everything as the
`talkbetter.service` systemd service (code in `/opt/talkbetter`, keys in
`/etc/talkbetter/env`, history in `/var/lib/talkbetter`). With
[Tailscale](https://tailscale.com) installed it also publishes the app over HTTPS
on your tailnet, e.g. `https://<pi>.<tailnet>.ts.net`, so you can practise from your
phone. HTTPS matters: browsers only allow the microphone on HTTPS pages (or
localhost). The first time, Tailscale may print a link to enable Serve on your
tailnet: open it, approve, and rerun the script (or turn on HTTPS certificates in
the Tailscale admin console, DNS page).

Update: `./deploy/pi/deploy.sh` from the laptop, or `git pull && sudo ./deploy/pi/install.sh` on the Pi. Logs: `journalctl -u talkbetter -f`.

### Deploy on merge (PiFleet pipeline)

Once set up, merging to `main` deploys to echo by itself, so a change made in a Claude
session on the phone ships when you merge the PR in the GitHub app:

1. Pull requests run the backend tests and a web UI build on GitHub (`.github/workflows/test.yml`).
2. A push to `main` runs `.github/workflows/deploy.yml` on the PiFleet runner on delta: the backend
   tests again, then `deploy/ci/deploy.sh echo`. That copies the tree to echo through the PiFleet
   deploy gate and calls `talkbetter-host backup`, `install <sha>` (venv and web UI, built as the
   `talkbetter` user) and `restart` (fails unless `/api/health` answers and the unit stays up).
3. A Telegram message reports the result. `[skip ci]` in the commit message skips the deploy.

The pipeline can't change the unit file or the API keys, and nothing in the repo runs as root on echo.
Key changes still go through `deploy/pi/deploy.sh` (or `sudo nano /etc/talkbetter/env` on the Pi).
Roll back by reverting the commit on `main`; every deploy first saves the database to
`/var/lib/talkbetter/backups/`. Check what's live: `ssh echo sudo talkbetter-host revision`.

One-time setup, from the Mac in a PiFleet checkout, after the first install above:

```bash
./deploy-gate/install.sh echo talkbetter                       # gate + talkbetter-host on echo
./runner/install_runner.sh filtercoffeeway/talkbetter echo     # a runner on delta for this repo
```

---

## Configuration

All settings live in `backend/.env` (on a Pi: `/etc/talkbetter/env`). See [`backend/.env.example`](backend/.env.example) for the full list with comments.

| Setting | Default | What it does |
|---|---|---|
| `GROQ_API_KEY` | *(empty)* | Required. Speech-to-text (Whisper hosted by Groq). |
| `GROQ_WHISPER_MODEL` | `whisper-large-v3-turbo` | `whisper-large-v3` is a little more accurate and costs more. |
| `ANTHROPIC_API_KEY` | *(empty)* | Turns on grammar, clarity, confidence and structure feedback. |
| `ANTHROPIC_MODEL` | `claude-sonnet-5-5` | `claude-haiku-5-5` is cheaper and faster; Sonnet judges more reliably. |
| `AZURE_SPEECH_KEY` / `AZURE_SPEECH_REGION` | *(empty)* | Turns on accent scoring for read-aloud practice. |
| `SAVE_RECORDINGS` | `false` | Keep read-aloud audio in `data/recordings/` for replaying or re-scoring. |

> 💡 **Doing the 30-day program?** Choose your models before Day 1 and keep them. Changing a model changes how scores are calculated, which makes your trend harder to compare.

---

## Privacy

- Recorded **audio** is sent to Groq for transcription.
- Read-aloud **audio** is also sent to Azure for accent scoring.
- The **transcript text** (not audio) is sent to the Claude API for feedback.
- Your history is stored locally in `data/talkbetter.db` (SQLite; `/var/lib/talkbetter` on a Pi). It is gitignored, as are `backend/.env` and `data/recordings/`.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| No microphone prompt, or recording fails | Use `http://localhost:5173` or an HTTPS address (a plain `http://` address to another machine can't use the mic), and check the browser's site permissions. |
| "Transcription is not configured" | Add `GROQ_API_KEY` and restart. The backend's startup lines (`backend.log`, or `journalctl -u talkbetter` on a Pi) show whether each part is ON. |
| No "Pronunciation clarity" section | Add `AZURE_SPEECH_KEY`/`AZURE_SPEECH_REGION`, check `ffmpeg` is installed, and restart. |
| No grammar or confidence feedback | Add `ANTHROPIC_API_KEY` (to `backend/.env`, or `/etc/talkbetter/env` on a Pi) and restart. |
| "TalkBetter is already running" | `./stop.sh`, then `./start.sh`. |
| Port 8000 or 5173 already in use | Find what's using it with `lsof -i :8000` (or `:5173`) and stop it. |

**Start the 30-day program over** (keeps your profile, erases its results):

```bash
cd backend
.venv/bin/python -m scripts.reset_profile "Your Name"                  # everything
.venv/bin/python -m scripts.reset_profile "Your Name" --program-only   # just the 30-day program
```

---

## Manual setup (without start.sh)

```bash
# Backend (terminal 1)
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload          # http://127.0.0.1:8000  (API docs at /docs)

# Frontend (terminal 2)
cd frontend
npm install
npm run dev                            # http://localhost:5173
```

---

## Development

```bash
cd backend && .venv/bin/python -m pytest      # fast; no network or API keys needed
cd frontend && npm run build
```

| Where | What |
|---|---|
| `backend/app/models/schemas.py` | API contract, the single source of truth for response shapes |
| `backend/app/routers/` | `analysis` (`POST /api/analyze`), `program`, `history`, `profiles` |
| `backend/app/services/program_content.py` | The 30-day curriculum: edit text freely, but keep day numbers and activity ids |
| `backend/app/services/program.py` | Program scoring and progress |
| `backend/app/services/` | transcription (Groq), fillers/pace, LLM feedback (Claude), pronunciation (Azure); each behind one dispatch function |
| `deploy/pi/` | Raspberry Pi install script and systemd unit (first install, key edits) |
| `deploy/ci/`, `.github/workflows/` | Deploy-on-merge pipeline: tests, deploy through the PiFleet gate, Telegram |
| `frontend/src/` | React + Vite UI (`components/Program.jsx` is the 30-day view) |
| `docs/spec.html` | Detailed design spec and API reference |

**Tech stack:** React + Vite · FastAPI · Groq Whisper API · Claude API · Azure Speech · SQLite · Chart.js

---

## License

[MIT](LICENSE)
