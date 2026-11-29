"""Generate voiceover WAVs on GitHub Actions (open internet there) with Kokoro (Apache-2.0).
Reads voice/jobs.json: [{"id": "...", "voice": "af_heart", "speed": 1.1, "segments": ["text", ...]}]
Writes voice/out/<id>_<n>.wav and voice/out/<id>.json with each segment's duration in seconds."""
import json, os, pathlib
import soundfile as sf
from kokoro_onnx import Kokoro

root = pathlib.Path(__file__).resolve().parent.parent
out = root / "voice" / "out"; out.mkdir(parents=True, exist_ok=True)
k = Kokoro(os.environ.get("KOKORO_MODEL", "kokoro-v1.0.onnx"), os.environ.get("KOKORO_VOICES", "voices-v1.0.bin"))
for j in json.loads((root / "voice" / "jobs.json").read_text()):
    if (out / f"{j['id']}.json").exists() and not j.get("redo"):
        continue
    durs = []
    for i, text in enumerate(j["segments"]):
        samples, sr = k.create(text, voice=j.get("voice", "af_heart"), speed=j.get("speed", 1.1), lang=j.get("lang", "en-us"))
        sf.write(out / f"{j['id']}_{i}.wav", samples, sr)
        durs.append(round(len(samples) / sr, 3))
    (out / f"{j['id']}.json").write_text(json.dumps({"durations": durs, "sr": sr, "voice": j.get("voice", "af_heart")}))
    print(j["id"], durs, flush=True)
