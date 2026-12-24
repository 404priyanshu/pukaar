# Pukaar

A small Hindi voice project built on Sarvam's speech and language models.

## Status

Started on December 25, 2026. The voice agent runs on your own computer. There
is no web page of its own yet, so it uses Pipecat's test page.

## How it works

```mermaid
flowchart LR
    Browser -- your voice --> STT[Speech to text]
    STT --> LLM[Language model]
    LLM --> TTS[Hindi voice]
    TTS -- agent's voice --> Browser
```

You play the helpline operator and the agent plays the caller. Audio goes over
WebRTC, and each call ends after 3 minutes. All names, addresses and numbers in
this repo are made up.

## Run it

You need [uv](https://docs.astral.sh/uv/) and a Sarvam API key. Calls use your
Sarvam credits.

1. Copy `.env.example` to `.env` and set `SARVAM_API_KEY`.
2. Start the server from the repo root:

   ```bash
   uv run --directory server bot.py -t webrtc
   ```

3. Open http://localhost:7860, connect, and allow the microphone. Headphones
   help, because they stop the agent from hearing itself.

## Run the checks

```bash
cd server
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

Choices and the reasons for them are in [docs/decisions.md](docs/decisions.md).

## Credits

I am building this with help from Claude Code.
