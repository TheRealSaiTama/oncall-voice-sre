"""Generate every spoken line of the demo video with Sarvam TTS (bulbul:v3).
    ..\\.venv\\Scripts\\python.exe make_voice.py [--check]
Reads src/script.json, the one source for what is spoken and what the subtitles show. Writes public/voice/<id>.wav,
each normalised to the same loudness, and src/voice.json (durations in seconds). --check transcribes each narration
clip back with Sarvam STT and prints how many of the script's words were heard. Needs SARVAM_API_KEY in ../.env."""
import array, base64, io, json, math, os, re, sys, wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from oncall import config  # noqa: F401  (loads ../.env)
from sarvamai import SarvamAI

TARGET_DBFS = -20.0      # speech RMS level for every clip, so narrator, agent and engineer sound equally loud


def words(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", s.lower())


def normalise(data: bytes) -> bytes:
    with wave.open(io.BytesIO(data)) as w:
        params, frames = w.getparams(), w.readframes(w.getnframes())
    if params.sampwidth != 2:
        return data
    a = array.array("h", frames)
    if sys.byteorder == "big":
        a.byteswap()
    rms = math.sqrt(sum(x * x for x in a) / max(1, len(a)))
    peak = max((abs(x) for x in a), default=0)
    if rms < 1 or peak < 1:
        return data
    gain = min(32768 * 10 ** (TARGET_DBFS / 20) / rms, 32000 / peak)   # never clip
    b = array.array("h", (max(-32768, min(32767, round(x * gain))) for x in a))
    if sys.byteorder == "big":
        b.byteswap()
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setparams(params)
        w.writeframes(b.tobytes())
    return out.getvalue()


def main() -> None:
    script = json.loads((HERE / "src" / "script.json").read_text(encoding="utf-8"))
    client = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"])
    out = HERE / "public" / "voice"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.wav"):            # drop clips of lines that no longer exist
        old.unlink()
    durations = {}
    for line in script["lines"]:
        who = line["who"]
        res = client.text_to_speech.convert(text=line["tts"], target_language_code=line["lang"], model="bulbul:v3",
                                            speaker=script["voices"][who], pace=script["pace"][who])
        audio = normalise(base64.b64decode("".join(res.audios)))
        (out / f"{line['id']}.wav").write_bytes(audio)
        with wave.open(io.BytesIO(audio)) as w:
            durations[line["id"]] = round(w.getnframes() / w.getframerate(), 2)
        print(f"{line['id']:4} {who:9} {durations[line['id']]:6.2f} s")
    (HERE / "src" / "voice.json").write_text(json.dumps({"durations": durations}, indent=1), encoding="utf-8")
    nar = sum(durations[l["id"]] for l in script["lines"] if l["who"] == "narrator")
    dia = sum(durations[l["id"]] for l in script["lines"] if l["who"] != "narrator")
    print(f"narration {nar:.1f} s, dialogue {dia:.1f} s, speech total {nar + dia:.1f} s")
    if "--check" in sys.argv:
        for line in script["lines"]:
            if line["who"] != "narrator":
                continue
            f = io.BytesIO((out / f"{line['id']}.wav").read_bytes())
            f.name = f"{line['id']}.wav"
            try:
                heard = getattr(client.speech_to_text.transcribe(file=f, model="saaras:v3", mode="transcribe"), "transcript", "") or ""
                got, want = set(words(heard)), words(line["tts"])
                print(f"check {line['id']:4} heard {sum(w in got for w in want)}/{len(want)} | {heard}")
            except Exception as e:  # the check is advisory, never fatal
                print(f"check {line['id']:4} skipped: {type(e).__name__}: {str(e)[:120]}")


if __name__ == "__main__":
    main()