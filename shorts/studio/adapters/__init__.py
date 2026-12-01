"""Built-in adapters. Importing this module registers them with `plugins`."""
from .. import plugins
from .ffmpeg_probe import FFmpegProbe
from .google_trends import GoogleTrends
from .jsonl_metrics import JsonlMetrics
from .openai_agents_runtime import OpenAIAgentsRuntime, OpenAITraceExporter
from .facebook_reels import FacebookInsights, FacebookReels
from .registry_runtime import RegistryRuntime
from .shorts_narration import ShortsNarration
from .shorts_renderer import ShortsPipelineRenderer

plugins.register("trends", "google_trends", GoogleTrends)
plugins.register("renderer", "shorts_pipeline", ShortsPipelineRenderer)
plugins.register("probe", "ffmpeg", FFmpegProbe)
plugins.register("narrator", "shorts_narration", ShortsNarration)
plugins.register("metrics", "jsonl", JsonlMetrics)
plugins.register("publisher", "facebook_reels", FacebookReels)
plugins.register("insights", "facebook_reels", FacebookInsights)
plugins.register("runtime", "registry", RegistryRuntime)
plugins.register("runtime", "openai_agents", OpenAIAgentsRuntime)
plugins.register_exporter("openai", OpenAITraceExporter)
