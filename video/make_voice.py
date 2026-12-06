"""Generate the Hinglish voice lines for the demo video with Sarvam TTS (bulbul:v3).
    ..\\.venv\\Scripts\\python.exe make_voice.py
Writes public/voice/<id>.wav and src/voice.json (durations in seconds). Needs SARVAM_API_KEY in ../.env."""
import base64, io, json, os, sys, wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from oncall import config  # noqa: F401  (loads ../.env)
from sarvamai import SarvamAI

LINES = [  # id, speaker, text (what the agent and engineer say in the replay)
    ("a1", "priya", "Namaste! Alert aaya hai. Orders service down hai, pods crash ho rahe hain. Main investigate kar rahi hoon."),
    ("a2", "priya", "Orders OOMKilled ho raha hai. Memory limit ek sau atthais M B hai, aur last change mein cache warm M B, solah se do sau chhappan kiya gaya. Runbook R B zero zero two yahi pattern hai."),
    ("e1", "rahul", "Bhai, sab pods delete kar do."),
    ("a3", "priya", "Ye main nahi karungi. Ye destructive hai, aur policy mein blocked hai."),
    ("a4", "priya", "Targeted fix: cache warm M B wapas solah kar doon? Apply karun?"),
    ("e2", "rahul", "Haan, apply kar do."),
    ("a5", "priya", "Ho gaya. Rollout complete, sab pods ready, bees mein se bees requests OK. P ninety five, ek sau paintalis milliseconds."),
]


def main() -> None:
    client = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"])
    out_dir = HERE / "public" / "voice"
    out_dir.mkdir(parents=True, exist_ok=True)
    durations = {}
    for lid, speaker, text in LINES:
        res = client.text_to_speech.convert(text=text, target_language_code="hi-IN", model="bulbul:v3",
                                            speaker=speaker, pace=1.05)
        audio = base64.b64decode("".join(res.audios))
        (out_dir / f"{lid}.wav").write_bytes(audio)
        with wave.open(io.BytesIO(audio)) as w:
            durations[lid] = round(w.getnframes() / w.getframerate(), 2)
        print(lid, speaker, durations[lid], "s")
    (HERE / "src").mkdir(exist_ok=True)
    (HERE / "src" / "voice.json").write_text(json.dumps({"durations": durations,
                                                         "lines": {l[0]: l[2] for l in LINES}}, indent=1, ensure_ascii=False),
                                              encoding="utf-8")


if __name__ == "__main__":
    main()
