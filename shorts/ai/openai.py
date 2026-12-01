"""OpenAI adapter: Responses API (text, JSON schema, web search), embeddings, speech, images, moderation."""
import base64
import difflib
import io
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import wave

from .base import (AIError, EmbedResult, ImageResult, ModerationResult, Provider, SearchResult, Source, SpeechResult,
                   TextResult, Usage)

RETRY_STATUS = {408, 409, 429, 500, 502, 503, 504}
PCM_RATE = 24000


# Conversational models otherwise acknowledge the request ("Sure, here it is...") before performing.
SCRIPT_GUARD = ("You are a narration engine. Your entire output is the provided script spoken aloud, starting "
                "with its first word and ending with its last. Never acknowledge, introduce, explain or add "
                "anything.\n\n")


def script_prompt(text):
    return ("Perform this script now, exactly as written, as one continuous take. Do not reply to it.\n"
            f"<script>\n{text}\n</script>")


def _words(text):
    return re.findall(r"[a-z0-9']+", text.lower())


def script_match(script, transcript):
    """How closely the spoken transcript matches the script; missing AND added words both cost (1.0 = verbatim)."""
    a, b = _words(script), _words(transcript)
    if not a:
        return 1.0
    matched = sum(m.size for m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks())
    return matched / max(len(a), len(b))


def pcm_to_wav(pcm, rate=PCM_RATE):
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return out.getvalue()


def cache_writes(input_details):
    """Prompt-cache write tokens by lifetime, from a response's usage.input_tokens_details."""
    w = (input_details or {}).get("cache_write_tokens_details") or {}
    return {"cache_write_30m_tokens": w.get("ttl_30m_tokens") or 0, "cache_write_12h_tokens": w.get("ttl_12h_tokens") or 0}


def _audio_usage(u, in_key, out_key):
    """Split text and audio tokens so each is billed at its own rate."""
    i, o = u.get(in_key) or {}, u.get(out_key) or {}
    audio_in, audio_out = i.get("audio_tokens", 0), o.get("audio_tokens", 0)
    return Usage(input_tokens=u.get("input_tokens", 0) - audio_in, cached_input_tokens=i.get("cached_tokens", 0),
                 output_tokens=u.get("output_tokens", 0) - audio_out, audio_input_tokens=audio_in,
                 audio_output_tokens=audio_out)


def _mime(data):
    return "image/png" if data[:8] == b"\x89PNG\r\n\x1a\n" else "image/jpeg"


def clean_url(url):
    """Drop tracking parameters (OpenAI appends utm_source=openai) so one article has one URL."""
    parts = urllib.parse.urlsplit(url)
    query = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
             if not k.lower().startswith("utm_")]
    return urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(query)))


class OpenAIProvider(Provider):
    name = "openai"

    def __init__(self, options):
        super().__init__(options)
        self.base_url = options.get("base_url", "https://api.openai.com/v1").rstrip("/")
        self.key_env = options.get("api_key_env", "OPENAI_API_KEY")
        self.timeout = options.get("timeout", 300)
        self.retries = options.get("retries", 3)

    def _post(self, path, body, raw=False):
        key = os.environ.get(self.key_env)
        if not key:
            raise AIError(f"{self.key_env} missing (.env)")
        data = json.dumps(body).encode()
        for attempt in range(self.retries + 1):
            req = urllib.request.Request(f"{self.base_url}{path}", data=data, headers={
                "Authorization": f"Bearer {key}", "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    payload = r.read()
                return payload if raw else json.loads(payload)
            except urllib.error.HTTPError as e:
                detail = e.read().decode(errors="replace")[:500]
                if e.code not in RETRY_STATUS or attempt == self.retries:
                    raise AIError(f"OpenAI {path} failed ({e.code}): {detail}") from None
                wait = float(e.headers.get("Retry-After") or 2 ** attempt)
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt == self.retries:
                    raise AIError(f"OpenAI {path} unreachable: {e}") from None
                wait = 2 ** attempt
            time.sleep(min(wait, 30))

    @staticmethod
    def _usage(response):
        u = response.get("usage") or {}
        details = u.get("input_tokens_details") or {}
        return Usage(input_tokens=u.get("input_tokens", 0), cached_input_tokens=details.get("cached_tokens", 0),
                     output_tokens=u.get("output_tokens", 0), **cache_writes(details))

    @staticmethod
    def _message(response):
        if response.get("status") == "incomplete":
            reason = (response.get("incomplete_details") or {}).get("reason", "unknown")
            raise AIError(f"OpenAI response incomplete ({reason})")
        text, annotations = [], []
        for item in response.get("output", []):
            if item.get("type") != "message":
                continue
            for part in item.get("content", []):
                if part.get("type") == "refusal":
                    raise AIError(f"OpenAI refused: {part.get('refusal', '')[:300]}")
                if part.get("type") == "output_text":
                    text.append(part.get("text", ""))
                    annotations += part.get("annotations", [])
        if not text:
            raise AIError("OpenAI response has no text output")
        return "".join(text), annotations

    def generate(self, model, prompt, *, system=None, schema=None, schema_name="result",
                 max_output_tokens=None, reasoning=None, images=None, image_detail="auto"):
        content = prompt
        if images:
            content = [{"role": "user", "content": [{"type": "input_text", "text": prompt}] + [
                {"type": "input_image", "detail": image_detail,
                 "image_url": f"data:{_mime(img)};base64,{base64.b64encode(img).decode()}"} for img in images]}]
        body = {"model": model, "input": content, "store": False}
        if system:
            body["instructions"] = system
        if schema:
            body["text"] = {"format": {"type": "json_schema", "name": schema_name, "schema": schema, "strict": True}}
        if max_output_tokens:
            body["max_output_tokens"] = max_output_tokens
        if reasoning:
            body["reasoning"] = {"effort": reasoning}
        response = self._post("/responses", body)
        text, _ = self._message(response)
        data = None
        if schema:
            try:
                data = json.loads(text)
            except json.JSONDecodeError as e:
                raise AIError(f"OpenAI returned invalid JSON for schema '{schema_name}': {e}") from None
        return TextResult(text=text, data=data, usage=self._usage(response))

    def embed(self, model, texts, *, dimensions=None):
        vectors, usage = [], Usage()
        for i in range(0, len(texts), 256):
            body = {"model": model, "input": texts[i:i + 256]}
            if dimensions:
                body["dimensions"] = dimensions
            response = self._post("/embeddings", body)
            vectors += [d["embedding"] for d in sorted(response["data"], key=lambda d: d["index"])]
            usage.input_tokens += (response.get("usage") or {}).get("prompt_tokens", 0)
        return EmbedResult(vectors=vectors, usage=usage)

    def speak(self, model, text, *, voice, instructions="", speed=None, format="wav"):
        """Speech by model family: realtime/audio chat models perform the script; others use /audio/speech."""
        if model.startswith(("gpt-realtime", "gpt-audio")):
            if format != "wav":
                raise AIError(f"{model}: only wav output is supported here")
            say = self._realtime_take if model.startswith("gpt-realtime") else self._chat_audio_take
            best, usage = None, Usage(characters=len(text))
            # Conversational models occasionally paraphrase or answer the script; retake once if so.
            for _ in range(2):
                pcm, transcript, u = say(model, text, voice, SCRIPT_GUARD + instructions, speed)
                for k in ("input_tokens", "cached_input_tokens", "output_tokens", "audio_input_tokens",
                          "audio_output_tokens"):
                    setattr(usage, k, getattr(usage, k) + getattr(u, k))
                score = script_match(text, transcript)
                if best is None or score > best[0]:
                    best = (score, pcm, transcript)
                if score >= 0.9:
                    break
            _, pcm, transcript = best
            usage.audio_seconds = len(pcm) / (2 * PCM_RATE)
            return SpeechResult(audio=pcm_to_wav(pcm), format="wav", usage=usage, transcript=transcript)

        body = {"model": model, "voice": voice, "input": text, "instructions": instructions,
                "response_format": format}
        if speed is not None:
            body["speed"] = speed
        audio = self._post("/audio/speech", body, raw=True)
        seconds = 0.0
        if format == "wav":
            with wave.open(io.BytesIO(audio)) as w:
                # Streaming WAV headers carry a placeholder frame count; size the payload instead.
                seconds = (len(audio) - 44) / (w.getframerate() * w.getnchannels() * w.getsampwidth())
        return SpeechResult(audio=audio, format=format, usage=Usage(characters=len(text), audio_seconds=seconds))

    def _realtime_take(self, model, text, voice, instructions, speed):
        """One spoken take over the Realtime WebSocket API: returns (pcm16 bytes, transcript, Usage)."""
        from websockets.sync.client import connect

        key = os.environ.get(self.key_env)
        if not key:
            raise AIError(f"{self.key_env} missing (.env)")
        url = self.options.get("realtime_url") or self.base_url.replace("https://", "wss://", 1) + "/realtime"
        output = {"format": {"type": "audio/pcm", "rate": PCM_RATE}, "voice": voice}
        if speed is not None:
            output["speed"] = speed
        session = {"type": "realtime", "model": model, "output_modalities": ["audio"],
                   "instructions": instructions, "audio": {"output": output}}
        if self.options.get("realtime_reasoning"):
            session["reasoning"] = {"effort": self.options["realtime_reasoning"]}
        audio, transcript, usage = bytearray(), [], Usage()
        deadline = time.monotonic() + self.timeout
        try:
            with connect(f"{url}?model={urllib.parse.quote(model)}", max_size=None, open_timeout=30,
                         additional_headers={"Authorization": f"Bearer {key}"}) as ws:
                ws.send(json.dumps({"type": "session.update", "session": session}))
                ws.send(json.dumps({"type": "conversation.item.create", "item": {
                    "type": "message", "role": "user", "content": [{"type": "input_text", "text": script_prompt(text)}]}}))
                ws.send(json.dumps({"type": "response.create", "response": {"output_modalities": ["audio"]}}))
                while True:
                    left = deadline - time.monotonic()
                    if left <= 0:
                        raise AIError(f"OpenAI realtime timed out after {self.timeout}s")
                    event = json.loads(ws.recv(timeout=left))
                    kind = event.get("type", "")
                    if kind == "response.output_audio.delta":
                        audio += base64.b64decode(event["delta"])
                    elif kind == "response.output_audio_transcript.done":
                        transcript.append(event.get("transcript", ""))
                    elif kind == "error":
                        raise AIError(f"OpenAI realtime error: {json.dumps(event.get('error'))[:400]}")
                    elif kind == "response.done":
                        r = event.get("response") or {}
                        if r.get("status") not in ("completed", None):
                            raise AIError(f"OpenAI realtime response {r.get('status')}: "
                                          f"{json.dumps(r.get('status_details'))[:300]}")
                        usage = _audio_usage(r.get("usage") or {}, "input_token_details", "output_token_details")
                        break
        except AIError:
            raise
        except Exception as e:      # connection, handshake and protocol errors from the socket library
            raise AIError(f"OpenAI realtime failed: {type(e).__name__}: {e}") from None
        if not audio:
            raise AIError("OpenAI realtime returned no audio")
        return bytes(audio), " ".join(transcript), usage

    def _chat_audio_take(self, model, text, voice, instructions, speed):
        """One spoken take from an audio-capable chat model (e.g. gpt-audio-1.5)."""
        response = self._post("/chat/completions", {
            "model": model, "modalities": ["text", "audio"], "audio": {"voice": voice, "format": "pcm16"},
            "messages": [{"role": "system", "content": instructions},
                         {"role": "user", "content": script_prompt(text)}]})
        audio = ((response.get("choices") or [{}])[0].get("message") or {}).get("audio") or {}
        if not audio.get("data"):
            raise AIError(f"{model} returned no audio")
        u = response.get("usage") or {}
        usage = _audio_usage({"input_tokens": u.get("prompt_tokens", 0), "output_tokens": u.get("completion_tokens", 0),
                              "input_token_details": u.get("prompt_tokens_details") or {},
                              "output_token_details": u.get("completion_tokens_details") or {}},
                             "input_token_details", "output_token_details")
        return base64.b64decode(audio["data"]), audio.get("transcript", ""), usage

    def search(self, model, query, *, allowed_domains=None, blocked_domains=None, country=None,
               context_size="low", **_):
        tool = {"type": "web_search", "search_context_size": context_size}
        filters = {k: v for k, v in (("allowed_domains", allowed_domains),
                                     ("blocked_domains", blocked_domains)) if v}
        if filters:
            tool["filters"] = filters
        if country:
            tool["user_location"] = {"type": "approximate", "country": country}
        response = self._post("/responses", {"model": model, "input": query, "tools": [tool],
                                             "tool_choice": "required", "store": False})
        answer, annotations = self._message(response)
        sources = {}
        for a in annotations:
            if a.get("type") == "url_citation" and a.get("url"):
                url = clean_url(a["url"])
                sources.setdefault(url, Source(url=url, title=a.get("title", "")))
        calls = [i for i in response.get("output", []) if i.get("type") == "web_search_call"]
        queries = [q for c in calls for q in ((c.get("action") or {}).get("queries")
                                             or [(c.get("action") or {}).get("query")]) if q]
        usage = self._usage(response)
        usage.search_calls = sum(1 for c in calls if (c.get("action") or {}).get("type", "search") == "search")
        return SearchResult(answer=answer, sources=list(sources.values()), queries=queries, usage=usage)

    def image(self, model, prompt, *, size="1024x1536", quality="medium", format="png"):
        response = self._post("/images/generations", {"model": model, "prompt": prompt, "size": size,
                                                      "quality": quality, "output_format": format, "n": 1})
        data = (response.get("data") or [{}])[0]
        if not data.get("b64_json"):
            raise AIError("OpenAI image response has no image data")
        return ImageResult(image=base64.b64decode(data["b64_json"]), format=format, usage=self._usage(response))

    def moderate(self, model, text):
        response = self._post("/moderations", {"model": model, "input": text})
        result = (response.get("results") or [{}])[0]
        flagged = [k for k, v in (result.get("categories") or {}).items() if v]
        return ModerationResult(flagged=bool(result.get("flagged")), categories=flagged,
                                scores=result.get("category_scores") or {})
