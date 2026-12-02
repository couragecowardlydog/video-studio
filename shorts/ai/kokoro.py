"""Kokoro adapter: an open-weight 82M-parameter TTS model (Apache-2.0) run on CPU via ONNX, at zero cost.

The model files (~340 MB) are fetched once per machine into `model_dir` (cached between CI runs).
`voice` takes a Kokoro voice id (am_michael, af_heart, bf_emma, ...); the OpenAI voice names used by the
studio's hosts fall back to the configured default. Delivery direction (`instructions`) is not supported
by this model and is ignored; `speed` is honoured.
"""
import io
import os
import urllib.request
import wave

from .base import AIError, Provider, SpeechResult, Usage

RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
FILES = ("kokoro-v1.0.onnx", "voices-v1.0.bin")
PREFIXES = ("af_", "am_", "bf_", "bm_")


class KokoroProvider(Provider):
    name = "kokoro"
    _cached = None

    def __init__(self, options):
        super().__init__(options)
        self.model_dir = os.path.expanduser(options.get("model_dir", "~/.cache/kokoro"))
        self.default_voice = options.get("voice", "am_michael")
        self.lang = options.get("lang", "en-us")

    def voice_for(self, voice):
        return voice if (voice or "").startswith(PREFIXES) else self.default_voice

    def _engine(self):
        if KokoroProvider._cached is None:
            from kokoro_onnx import Kokoro  # optional dependency: pip install kokoro-onnx
            os.makedirs(self.model_dir, exist_ok=True)
            for name in FILES:
                path = os.path.join(self.model_dir, name)
                if not os.path.exists(path):
                    urllib.request.urlretrieve(RELEASE + name, path + ".part")
                    os.replace(path + ".part", path)
            KokoroProvider._cached = Kokoro(*(os.path.join(self.model_dir, n) for n in FILES))
        return KokoroProvider._cached

    def speak(self, model, text, *, voice, instructions="", speed=None, format="wav"):
        if format != "wav":
            raise AIError("kokoro: only wav output is supported")
        import numpy as np
        try:
            samples, rate = self._engine().create(text, voice=self.voice_for(voice), speed=speed or 1.0, lang=self.lang)
        except AIError:
            raise
        except Exception as e:  # noqa: BLE001 - model/download errors surface as provider errors
            raise AIError(f"kokoro: synthesis failed: {e}") from e
        pcm = (np.clip(np.asarray(samples, dtype="float32"), -1, 1) * 32767).astype("<i2").tobytes()
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(pcm)
        return SpeechResult(audio=buf.getvalue(), format="wav",
                            usage=Usage(characters=len(text), audio_seconds=len(pcm) / 2 / rate, requests=1))
