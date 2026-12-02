# Experimental runner-only AI stack

This is an isolated feasibility test, **not a replacement for live autopost**.
The existing production configuration and publishing workflow are unchanged.

| Capability | Candidate | Runs where |
|---|---|---|
| Search | SearXNG | Temporary Docker container |
| Article reading | trafilatura | Runner CPU |
| Text / research agents | Ollama, Qwen3 4B | Runner CPU |
| Embeddings | Ollama, nomic-embed-text | Runner CPU |
| Footage vision | Ollama, Qwen2.5-VL 3B | Runner CPU |
| Speech | Kokoro ONNX | Runner CPU |
| Speech alignment | Existing faster-whisper | Runner CPU |
| Moderation | Existing free OpenAI moderation API | OpenAI; key still required for a full run |

No paid model is configured in `ai.free.json`. Image generation is explicitly
disabled and the test studio disables thumbnails. There is no automatic paid
fallback. Environment role overrides (`AI_ROLE_*`) still take precedence; unset
them when testing this profile.

Free API usage is not proof of equal quality or adequate throughput. A small
model judging its own scripts is not independent quality assurance. Kokoro
honours speed and voice selection, but not emotional delivery instructions.
Search engines and publishers can block runners; failed article URLs remain
visible to the research agents. SearXNG cannot guarantee fresh results.
These differences must be evaluated before using this profile to publish.

## Separate local tests

```sh
pip install -r requirements-free.txt
# Install ffmpeg, espeak-ng, Docker, and Ollama with your system package manager.
ollama pull qwen3:4b
ollama pull nomic-embed-text
ollama pull qwen2.5vl:3b

docker run -d --name free-search -p 127.0.0.1:8080:8080 \
  -v "$PWD/tools/search_benchmark/searxng.yml:/etc/searxng/settings.yml:ro" \
  searxng/searxng:latest

OPENAI_AGENTS_DISABLE_TRACING=1 python tools/free_stack/probe.py llm
python tools/free_stack/probe.py embed
python tools/free_stack/probe.py vision
python tools/free_stack/probe.py search
python tools/free_stack/probe.py tts
```

Ollama must be running. Kokoro downloads its model and voice files on first use.
The TTS probe also transcribes the audio and requires a script match of at least
90%. The model probe checks actual function-tool invocation and the returned
fact, not merely that the model produced text.

## Separate full reel test (does not publish)

Set the usual Pexels / Freesound credentials and `OPENAI_API_KEY` (moderation only).
Do not supply Facebook credentials.

```sh
export AI_CONFIG=ai.free.json
export STUDIO_CONFIG=tools/free_stack/studio.free.json
export OPENAI_AGENTS_DISABLE_TRACING=1
python -m shorts.studio check --no-publish
python -m shorts.studio run --mode lean --archetype explainer \
  --topic "A current, verifiable news story"
```

Outputs, the AI usage ledger and memory are separate under `build/free-stack/`.
This does not call `autopost` or `publish`, and does not change production state.
The studio profile explicitly maps every host persona to a Kokoro voice.
Model failures, incomplete agent answers and QA gates must still stop the run;
do not lower quality thresholds to obtain a passing demo.

## GitHub CPU tests

Run **Free pipeline feasibility (isolated)** manually in Actions. Five independent
jobs test search, text/tools, speech/alignment, embeddings and vision. They receive
no API keys or publishing credentials and upload JSON measurements and service
logs. The model-server image and actual CPU/memory specifications are recorded.
There is no cron or chaining.

Standard GitHub-hosted runners for public repositories have no per-minute charge,
subject to GitHub's usage policies and limits. Private repository minutes, larger
runners, storage and future service changes can have costs. Neither 30 free reels
per day nor production-equivalent quality has been established by component tests.
