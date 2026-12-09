"""nova-voice: uyandırma sözcüğü + konuşma tanıma + sesli yanıt (ayrı süreç).

İki uyandırma kipi (Ayarlar › Nova › Uyandırma):
  "stt"           (varsayılan) "Hey Nova" — küçük bir Whisper modeli kısa konuşma parçalarını
                  yazıya çevirir, içinde "Nova" geçerse uyanır. Eğitim gerektirmez. Komutu aynı
                  cümlede söyleyebilirsin: "Hey Nova, saat kaç?"
  <model adı>     openWakeWord modeli (örn. hey_jarvis veya kendi eğittiğin .onnx yolu).
                  Daha az işlemci kullanır ama "Nova" için hazır model yoktur.

Gerekli (hepsi yerel çalışır): numpy, sounddevice, faster-whisper; openwakeword yalnızca ikinci kip için.
Buluta yalnızca uyandıktan sonraki komutun YAZIYA ÇEVRİLMİŞ metni gider (Nova beyni Claude API ise).
Mikrofon sesi hiçbir zaman diske yazılmaz veya dışarı gönderilmez.

Çalıştır:  python3 -m nexod.nova.voice
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

from .. import config
from .wake import split_wake

BASE = f"http://127.0.0.1:{config.PORT}"
RATE = 16000
CHUNK = 1280  # 80 ms
LOUD = 350  # ortalama genlik eşiği (int16)
SILENCE_CHUNKS = 8  # ~0,65 sn sessizlik = cümle bitti
MAX_PHRASE_S = 12


def _token() -> str:
    return (config.RUNTIME / "token").read_text().strip()


def _post(path: str, payload: dict) -> dict:
    req = urllib.request.Request(
        BASE + path, data=json.dumps(payload).encode(), method="POST",
        headers={"Authorization": f"Bearer {_token()}", "Content-Type": "application/json", "X-Nexo": "1"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def speak(text: str) -> None:
    if shutil.which("piper") and os.environ.get("NEXO_PIPER_MODEL"):
        p = subprocess.Popen(["piper", "--model", os.environ["NEXO_PIPER_MODEL"], "--output-raw"],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        a = subprocess.Popen(["aplay", "-r", "22050", "-f", "S16_LE", "-t", "raw", "-"], stdin=p.stdout)
        p.stdin.write(text.encode()); p.stdin.close(); a.wait()
    elif shutil.which("espeak-ng"):
        subprocess.run(["espeak-ng", "-v", "tr", text])


def main() -> int:
    try:
        import numpy as np
        import sounddevice as sd
        from faster_whisper import WhisperModel
    except ImportError as e:
        print(f"nova-voice devre dışı, eksik paket: {e.name}", file=sys.stderr)
        return 1

    s = config.load_settings()["nova"]
    lang = s["language"]
    mode_stt = s["wake_word"] == "stt"
    wake_model = None
    if not mode_stt:
        try:
            from openwakeword.model import Model
        except ImportError:
            print("openwakeword yok; 'stt' kipine geçiliyor", file=sys.stderr)
            mode_stt = True
        else:
            wake_model = Model(wakeword_models=[s["wake_word"]])
    tiny = WhisperModel("tiny", compute_type="int8")   # uyandırma için hızlı
    small = WhisperModel("small", compute_type="int8")  # komut için daha doğru
    print("nova-voice hazır; kip:", "stt (Hey Nova)" if mode_stt else s["wake_word"], flush=True)

    def transcribe(model, audio) -> str:
        segs, _ = model.transcribe(audio.astype("float32") / 32768.0, language=lang, beam_size=1, vad_filter=False)
        return " ".join(x.text for x in segs).strip()

    def record_phrase(stream, first=None):
        """Konuşma başlayınca kaydeder, ~0,65 sn sessizlikte biter."""
        frames = [first] if first is not None else []
        quiet, t0 = 0, time.time()
        while time.time() - t0 < MAX_PHRASE_S:
            data, _ = stream.read(CHUNK)
            frames.append(data[:, 0].copy())
            quiet = 0 if np.abs(data).mean() > LOUD else quiet + 1
            if quiet >= SILENCE_CHUNKS:
                break
        return np.concatenate(frames)

    def handle(text: str) -> None:
        reply = _post("/api/nova/ask", {"text": text}).get("reply", "")
        if reply and config.load_settings()["nova"]["voice_reply"]:
            speak(reply)
        _post("/api/nova/idle", {})

    with sd.InputStream(samplerate=RATE, channels=1, dtype="int16", blocksize=CHUNK) as stream:
        while True:
            data, _ = stream.read(CHUNK)
            if mode_stt:
                if np.abs(data).mean() <= LOUD:
                    continue
                audio = record_phrase(stream, data[:, 0].copy())
                if not 0.4 < len(audio) / RATE < MAX_PHRASE_S:
                    continue
                matched, rest = split_wake(transcribe(tiny, audio))
                if not matched:
                    continue  # uyandırma sözcüğü yok: ses atılır
                _post("/api/nova/wake", {})
                if not rest:  # "Hey Nova" dedi, komutu bekle
                    cmd = record_phrase(stream)
                    rest = transcribe(small, cmd)
                if rest:
                    handle(rest)
                else:
                    _post("/api/nova/idle", {})
            else:
                scores = wake_model.predict(data[:, 0])
                if max(scores.values(), default=0) < 0.5:
                    continue
                wake_model.reset()
                _post("/api/nova/wake", {})
                text = transcribe(small, record_phrase(stream))
                if text:
                    handle(text)
                else:
                    _post("/api/nova/idle", {})


if __name__ == "__main__":
    sys.exit(main())
