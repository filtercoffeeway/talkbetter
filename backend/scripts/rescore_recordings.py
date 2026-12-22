"""Re-score saved accent recordings with the current scoring (nothing is stored).

Sends the audio to the configured provider. From backend/:

    .venv/bin/python -m scripts.rescore_recordings                 # all saved recordings
    .venv/bin/python -m scripts.rescore_recordings benchmark-read  # names containing this
"""
from __future__ import annotations

import sys

from app.config import settings
from app.services import pronunciation

MIN_BYTES = 1000  # skip empty / test uploads


def main() -> None:
    needle = sys.argv[1] if len(sys.argv) > 1 else ""
    for txt in sorted(settings.recordings_dir.glob("*.txt")):
        audio = next((p for p in txt.parent.glob(txt.stem + ".*") if p != txt), None)
        if needle not in txt.stem or audio is None or audio.stat().st_size < MIN_BYTES:
            continue
        print(txt.stem)
        try:
            r = pronunciation.assess(audio.read_bytes(), txt.read_text().strip(), audio.suffix)
        except pronunciation.PronunciationError as exc:
            print(f"  failed: {exc}")
            continue
        print(f"  headline {r.pron_score}  prosody {r.prosody_score}  weak sounds {r.weak_sounds_score}  "
              f"accuracy {r.accuracy_score}  fluency {r.fluency_score}  completeness {r.completeness_score}")
        print("  sounds: " + ", ".join(f"{s.phoneme} in {s.word} {s.accuracy:.0f}" for s in r.weak_sounds))
        print("  words:  " + ", ".join(f"{w.word} {w.accuracy:.0f}" for w in r.problem_words))


if __name__ == "__main__":
    main()
