# Experimental runner-only AI stack

This is an isolated feasibility test, **not a replacement for live autopost**.
The existing production configuration and publishing workflow are unchanged.
Elapsed time is not an acceptance gate: the priority is a complete usable reel,
the existing factuality/safety/quality gates, and zero paid inference or search.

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
Local tool loops run without a response-format constraint (setting one prevents
Ollama from calling tools). If their final notes are prose, one native
schema-constrained extraction converts those notes to the studio's schema,
without repeating searches. Empty answers still fail. The existing notebook
filter rejects URLs never returned by a tool, and the fact desk still checks the
result; formatting a response does not establish that its claims are true.

## GitHub CPU tests

Run **Free pipeline feasibility (isolated)** manually in Actions. Five independent
jobs test search, text/tools, speech/alignment, embeddings and vision. They receive
no API keys or publishing credentials and upload JSON measurements and service
logs. The model-server image and actual CPU/memory specifications are recorded.
There is no cron or chaining.

Standard GitHub-hosted runners for public repositories have no per-minute charge
for eligible usage. However, the
[Actions terms](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features#actions)
restrict use to software development and testing and prohibit unrelated hosted
compute. These manual component tests test this application; an ongoing service
generating 30 videos a day must not be assumed to qualify as free CI. Confirm the
intended production workload with GitHub before relying on hosted runners.
Private repository minutes, larger runners, storage and future service changes
can also have costs. Neither 30 free reels per day nor production-equivalent
quality has been established by component tests.

## GitHub full reel (chained slices, does not publish)

Run **Free reel (isolated, never publishes)** manually. A hosted job stops at 6 h,
and one qwen3:14b reel on a 4-vCPU runner needs more than that (about 150k input
and 22k output tokens through the script, measured locally), so the lean line is cut at step
boundaries and each slice runs on a fresh runner:

| job | lean steps | needs |
|---|---|---|
| `evidence` | pick, evidence (research desks, fact desk, follow-ups) | SearXNG, LLM |
| `script` | spine, script (writer/critic rounds, cold viewer) | LLM |
| `production` | sound, voice, visuals, render, media QA | LLM, vision, Kokoro, ffmpeg |
| `overflow` | only after an interrupted `production`: the rest | same |

- Each slice is one reusable workflow (`free-reel-slice.yml`): it starts or `resume`s the
  run with `--stop-after`, and uploads `build/free-stack/` as the artifact the next slice restores.
- Every slice runs under `timeout -s INT`: at its budget the run saves its board and manifest
  (`interrupted`) and the next slice resumes it; finished steps are never redone.
  An interrupted step restarts from its beginning.
- Model pulls start first and overlap Python/system setup; models live on the runner's `/mnt` disk.
- Slices receive only the moderation key and the free footage/music keys; publishing is disabled
  in `studio.free.json` and no Facebook credentials are passed. A non-free text role fails the job.
- Each job summary lists minutes and tokens per stage, the measurement the next optimisation needs.

Not yet split: the five research desks run inside one job, queued on one CPU model
server. Running each desk as a matrix job on its own runner (and merging their notebooks before
the fact desk) is the next step if `evidence` dominates the wall clock.

## Measured component results

The [isolated CPU run](https://github.com/couragecowardlydog/video-studio/actions/runs/46800077396)
uses a standard public-repository runner: four logical CPUs (two physical cores),
AMD EPYC, no GPU (the individual jobs received different EPYC variants).

| Test | Local Mac | GitHub CPU |
|---|---|---|
| Search + article reading | 3/3 queries usable; 9/15 pages readable | 3/3 queries usable; 11/15 pages readable |
| Speech + alignment | 19.7 s audio in 4.2 s, alignment 3.6 s | Same audio in 6.9 s, alignment 6.9 s |
| Speech transcript match | 98.4% | 98.4% |
| Embeddings | 768 dimensions; related/unrelated similarity 0.872/0.424 | Same; 0.4 s |
| Vision smoke test | Red square recognised; 2.7 s | Red square recognised; 32.1 s |
| Text / research tool test | Schema output and actual tool invocation passed | Both passed; schema call 18.4 s, one-tool agent 98.2 s |

These are component smoke tests, not editorial-quality benchmarks. In particular,
recognising a coloured shape does not establish reliable footage selection.
The local text test used Apple GPU acceleration, so its speed does not predict
runner CPU performance.

The five most recent production ledger runs inspected for this test averaged
48 text/vision model requests, 285,813 input tokens and 38,763 output tokens each
(runs `20261202-002324-8ef6` through `20261202-023808-46af`). That is about
8.6 million input tokens and 1.16 million output tokens for 30 runs. These are
attempts, not necessarily successfully published reels. A tiny successful model
call is therefore not evidence that the full daily workload fits a runner.

On the CPU runner, the 4,038-token prompt alone took 244.1 seconds to return a
77-token answer. Server timings measured 17.9–23.8 input tokens/second and
4.1–8.8 generated tokens/second. Scaling the production token counts without
cache reuse suggests several runner-hours per attempt, not a 30-minute cadence.
This is a rough capacity warning, **not a measured full-reel runtime**: model
tokenisation, caching, response lengths and vision work differ.

GitHub Models is not an alternative inference subsidy:
[GitHub documents that the service was retired](https://docs.github.com/en/github-models)
on July 30, 2026. A successful HTTP status from its former catalog address is not
proof that a usable inference API remains.
