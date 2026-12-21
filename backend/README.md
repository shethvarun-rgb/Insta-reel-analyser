---
title: Insta Reel Analyser API
emoji: 🎬
colorFrom: green
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
---

# Insta Reel Analyser – backend

FastAPI service that downloads an Instagram reel, extracts frames/audio/cuts/transcript, checks the creator's
profile, asks Claude for the parameters, and deletes all media right after each reel.

Set these **Space secrets** (Settings → Variables and secrets):
`APP_PASSWORD`, `ANTHROPIC_API_KEY`, `CLAUDE_MODEL`, `INSTAGRAM_COOKIES`, `ALLOWED_ORIGIN`.
Optional variables: `WHISPER_MODEL` (small | medium), `PRICE_INPUT_PER_MTOK`, `PRICE_OUTPUT_PER_MTOK`.

Health check: `GET /api/health`. All other routes need the `X-App-Password` header.
See the repository's main README for the full setup.
