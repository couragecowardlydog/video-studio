"""Ollama adapter: open-weight models on the machine running the pipeline (a GitHub runner's CPU), at zero cost.

Text and vision go through the native /api/chat endpoint, which constrains decoding to a JSON schema
(`format`), so strict studio schemas hold even for small models. Agents that call tools run through the
Agents SDK against Ollama's OpenAI-compatible /v1 endpoint instead (see openai_agents_runtime).
"""
import base64
import json
import time
import urllib.error
import urllib.request

from .base import AIError, EmbedResult, Provider, TextResult, Usage


class OllamaProvider(Provider):
    name = "ollama"

    def __init__(self, options):
        super().__init__(options)
        self.base_url = options.get("base_url", "http://localhost:11434").rstrip("/")
        self.timeout = options.get("timeout", 1800)       # CPU inference: long prompts take minutes
        self.retries = options.get("retries", 1)
        self.num_ctx = options.get("num_ctx", 16384)
        self.keep_alive = options.get("keep_alive", "60m")

    def _post(self, path, body):
        data = json.dumps(body).encode()
        for attempt in range(self.retries + 1):
            req = urllib.request.Request(f"{self.base_url}{path}", data=data,
                                         headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    return json.loads(r.read())
            except urllib.error.HTTPError as e:
                detail = e.read().decode(errors="replace")[:500]
                if e.code < 500 or attempt == self.retries:
                    raise AIError(f"Ollama {path} failed ({e.code}): {detail}") from None
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt == self.retries:
                    raise AIError(f"Ollama {path} unreachable at {self.base_url}: {e}") from None
            time.sleep(2 ** attempt)

    def generate(self, model, prompt, *, system=None, schema=None, schema_name="result",
                 max_output_tokens=None, reasoning=None, images=None, image_detail="auto"):
        user = {"role": "user", "content": prompt}
        if images:
            user["images"] = [base64.b64encode(i).decode() for i in images]
        options = {"num_ctx": self.num_ctx, **({"num_predict": max_output_tokens} if max_output_tokens else {})}
        body = {"model": model, "messages": ([{"role": "system", "content": system}] if system else []) + [user],
                "stream": False, "think": bool(self.options.get("think")), "options": options,
                "keep_alive": self.keep_alive}
        if schema:
            body["format"] = schema
        response = self._post("/api/chat", body)
        if response.get("done_reason") == "length":
            raise AIError(f"Ollama output hit the token limit for '{schema_name}'")
        text = (response.get("message") or {}).get("content") or ""
        if not text.strip():
            raise AIError(f"Ollama returned an empty answer for '{schema_name}'")
        usage = Usage(input_tokens=response.get("prompt_eval_count", 0), output_tokens=response.get("eval_count", 0),
                      requests=1)
        data = None
        if schema:
            try:
                data = json.loads(text)
            except json.JSONDecodeError as e:
                raise AIError(f"Ollama returned invalid JSON for schema '{schema_name}': {e}") from None
        return TextResult(text=text, data=data, usage=usage)

    def embed(self, model, texts, *, dimensions=None):
        vectors, usage = [], Usage()
        for i in range(0, len(texts), 64):
            batch = texts[i:i + 64]
            response = self._post("/api/embed", {"model": model, "input": batch, "keep_alive": self.keep_alive,
                                                "truncate": False})
            embeddings = response.get("embeddings") or []
            if len(embeddings) != len(batch) or any(not v for v in embeddings):
                raise AIError("Ollama returned missing or empty embeddings")
            vectors += embeddings
            usage.input_tokens += response.get("prompt_eval_count", 0)
            usage.requests += 1
        return EmbedResult(vectors=vectors, usage=usage)
