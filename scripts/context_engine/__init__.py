"""
Context engine for the bamr87 monorepo's consolidated README.

Distills the aggregated docs/ corpus (L3) into structured facts (L2),
per-project cards (L1), and a consolidated apex README (L0), then builds a
query index served by the CLI and the MCP server (mcp/server.py).

Pipeline: registry -> extract -> synthesize -> assemble -> index
Lifecycle hooks (hooks.d/<stage>/) and an optional AI enrichment layer
(Anthropic / xAI / a local OpenAI-compatible server / mock; ai.py) plug into
each stage. ai_cache.py keeps model-written prose under the hash of its
input, so a build with no provider reproduces it (ADR 0005).
"""

ENGINE_VERSION = "1.0.0"
