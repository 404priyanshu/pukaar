# Pukaar

A small Hindi voice project built on Sarvam's speech and language models.

## Status

Started on December 25, 2026. It works on one computer: you write a complaint,
a friend plays the helpline operator, and you get a result card. It is ready to
put online, but it is not online yet, so the operator has to use the same computer.

## How it works

```mermaid
flowchart LR
    You -- complaint --> Brief[Call brief]
    Brief --> Agent[Hindi voice agent]
    Agent <-- voice --> Operator[Friend playing the operator]
    Agent -- transcript --> Check[Checks]
    Check --> Card[Result card]
```

1. You write a complaint in Hindi, Hinglish, English or one of nine other Indian
   languages. Pukaar turns it into a short call brief, and you check it. If you
   did not write in Hindi, you also see what Pukaar will tell the operator,
   translated back into your language.
2. You send the operator link to a friend. It works for one call.
3. The agent talks to your friend in Hindi. Each line appears on your page after
   it is spoken, and the complaint number is ticked off as it is said, read back
   and confirmed. Each call ends after 3 minutes.
4. You get a card with the complaint number, follow-up date, summary and
   transcript. The call is always in Hindi. The lines, the summary and the
   follow-up date also appear in your language. The buttons and labels are in
   English.

The card shows a complaint number only if the operator said it, the agent read
it back, and the operator said yes. If anything is missing or unclear, the card
says "Needs you".

You can try another Sarvam voice with `SARVAM_TTS_MODEL` and `SARVAM_TTS_VOICE` in
`.env`. Pukaar tests it when you set up a call. If it does not work, the call
uses the default voice.

If Sarvam stops working during a call, the agent says sorry and ends the call.
The card says that a technical problem cut the call short.

Pukaar never calls a real helpline. All names, addresses and numbers in this
repo are made up.

## Sarvam products

- **Sarvam 105B** (`sarvam-105b`) writes the call brief, holds the Hindi voice
  conversation, and translates the live call lines into your language.
- **Saaras v4** (`saaras:v4`) turns the operator's speech into text.
- **Bulbul v4-flash** (`bulbul:v4-flash`) speaks the agent's replies.
- **Mayura v1 / Sarvam Translate** (`mayura:v1`) translates the final result card
  into your language.

## Languages

You can write your complaint in English or in any of these 10 Indian languages:

Hindi (and Hinglish), Bengali, Gujarati, Kannada, Malayalam, Marathi, Odia,
Punjabi, Tamil and Telugu.

The call itself is always in Hindi. The brief check, the live lines and the
result card are shown in the language you picked.

## Run it

You need [uv](https://docs.astral.sh/uv/), Node.js 22 or later and a Sarvam API
key. Calls use your Sarvam credits.

1. Copy `.env.example` to `.env`. Set `SARVAM_API_KEY` and `APP_PASSCODE`.
2. Start the server from the repo root:

   ```bash
   uv run --directory server uvicorn app:app --port 8000
   ```

3. In a second terminal, start the web page:

   ```bash
   npm --prefix web install
   npm --prefix web run dev
   ```

4. Open http://localhost:3000. Open the operator link in a second window. Use
   headphones, so the agent does not hear itself.

## Put it online

One Docker image holds the web page and the server. `railway.json` has the
settings for [Railway](https://railway.com), but any host that runs a Docker image
and keeps one folder between restarts should work. The host must send the visitor's
address in the `X-Real-IP` header. Without it, all visitors share one visitor's limit.

1. Create a [Cloudflare TURN key](https://dash.cloudflare.com/?to=/:account/realtime/turn).
   It carries the audio, because most hosts only let web traffic in.
2. On Railway, create a project from this GitHub repo. Add a volume at `/data`.
3. Set these variables on Railway. Never put them in a file in the repo.

   | Variable | Value |
   | --- | --- |
   | `SARVAM_API_KEY` | Your Sarvam key |
   | `APP_PASSCODE` | A new passcode, only for you |
   | `PUBLIC_CALLS_PER_DAY` | For example `15` |
   | `USAGE_FILE` | `/data/usage.json` |
   | `TURN_KEY_ID` and `TURN_KEY_API_TOKEN` | From step 1 |

4. Deploy, and create a public domain in the network settings.
5. Make one call with the operator on another network, such as a phone on mobile
   data.

Without the passcode, people can make 3 calls a day each, 2 at the same time, and
`PUBLIC_CALLS_PER_DAY` all together. With the passcode, there is no daily limit. To
stop public calls, set `PUBLIC_CALLS_PER_DAY` to `0`. Run only one copy of the image,
because calls are kept in memory.

## Run the checks

```bash
cd server
uv run ruff check .
uv run ruff format --check .
uv run pytest

cd ../web
npm run lint
npm run build
```

GitHub Actions runs the same checks on each pull request.

Choices and the reasons for them are in [docs/decisions.md](docs/decisions.md).

## Credits

I am building this with help from Claude Code.
