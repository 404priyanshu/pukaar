# Pukaar (पुकार)

**Pukaar makes the helpline call you keep putting off.**

Type what went wrong, the way you'd text a friend. Pukaar talks to the operator in
Hindi, then gives you the complaint number and the date to follow up.

**[Watch it make a call](https://pukaar-production.up.railway.app)**: press one button, and
Pukaar calls an AI helpline while you listen. You need no phone and no sign-up.

![A Pukaar call. The Hindi conversation has English under each line, and complaint number 4572 has three ticks.](docs/call.jpg)

*A scripted example with made-up details.*

> **This is a demo.** A friend plays the operator. Pukaar never calls a real helpline,
> and for now it only handles electricity complaints.

## Why I'm building it

Reporting a power cut takes five minutes, and people still put it off for days. You
wait, you repeat your details, you write down a number and hope you heard it right.

A reminder app doesn't fix that. Remembering was never the problem. Making the call is.

## How it works

1. **You write the problem** in Hindi, Hinglish, English or one of nine other Indian
   languages.
2. **You check the details.** Pukaar only tells the operator what's on this page. If
   you didn't write in Hindi, you also see what it will say, in your own language.
3. **Your friend opens a link** and answers as the operator. You follow the call line
   by line while it happens.
4. **You get a result:** the complaint number, the follow-up date, a short summary and
   the full conversation.

## Can you trust the number?

A wrong complaint number is worse than none. So Pukaar only shows a number as confirmed
after all three of these:

- the operator said it
- Pukaar read it back
- the operator said yes

Plain code checks this against the transcript. The AI model doesn't get to decide. If
anything is missing or unclear, the result says **"Needs you"** and tells you why.

## Where it stands

- ✅ [Live to try](https://pukaar-production.up.railway.app), with 40 demo calls and 15 calls of your own a day
- ✅ Rings a real phone and holds the whole conversation
- ✅ Shows the call live, in your language

## What it's built with

| Job | Tool |
| --- | --- |
| Understands the complaint, holds the conversation, translates the call and its summary | **Sarvam 105B** (`sarvam-105b`) |
| Hears the operator | **Saaras v4** (`saaras:v4`) |
| Speaks, for Pukaar and for the AI helpline in the live demo | **Bulbul v4-flash** (`bulbul:v4-flash`) |
| Translates the notes on the result | **Mayura v1 / Sarvam Translate** (`mayura:v1`) |
| Runs the voice call | Pipecat, over WebRTC |
| Server and web page | FastAPI and Next.js |

**Languages:** Hindi (and Hinglish), English, Bengali, Gujarati, Kannada, Malayalam,
Marathi, Odia, Punjabi, Tamil and Telugu. The call itself is always in Hindi, and the
buttons are in English.

```mermaid
flowchart LR
    You -- complaint --> Brief[Checked details]
    Brief --> Agent[Pukaar on the call]
    Agent <-- Hindi voice --> Operator[Friend as the operator]
    Agent -- transcript --> Check[Number check]
    Check --> Result[Your result]
```

Curious why something works the way it does? See [the decisions](docs/decisions.md).

## Try it on your computer

You need [uv](https://docs.astral.sh/uv/), Node.js 22 or later and a Sarvam API key.
Calls use your Sarvam credits.

1. Copy `.env.example` to `.env`. Fill in `SARVAM_API_KEY`, and make up an
   `APP_PASSCODE` of at least 8 characters.
2. Start the server:

   ```bash
   uv run --directory server uvicorn app:app --port 8000
   ```

3. In a second terminal, start the web page:

   ```bash
   npm --prefix web install
   npm --prefix web run dev
   ```

4. Open http://localhost:3000 and follow the steps. Open the operator link in a second
   window on the same computer. Wear headphones, so Pukaar doesn't hear itself.

<details>
<summary><b>Good to know about calls</b></summary>

- A call ends after 3 minutes. An operator link works once, and expires after 30
  minutes.
- Calls are kept in memory. They're gone after a day, or when the server stops.
- If Sarvam stops working during a call, Pukaar says sorry and hangs up. The result
  tells you that a technical problem cut the call short.
- To try another Sarvam voice, set `SARVAM_TTS_MODEL` and `SARVAM_TTS_VOICE` in `.env`.
  If it doesn't work, the call uses the default voice.

</details>

<details>
<summary><b>Put it online</b></summary>

One Docker image holds the web page and the server. These steps are for
[Railway](https://railway.com).

1. Create a [Cloudflare TURN key](https://dash.cloudflare.com/?to=/:account/realtime/turn).
   It carries the audio, because most hosts only let web traffic in.
2. On Railway, create a project from this GitHub repo and add a volume at `/data`. In the
   settings, choose the region closest to your callers and set the health check path to
   `/api/health`.
3. Set these variables on Railway. Never put them in a file in the repo.

   | Variable | Value |
   | --- | --- |
   | `SARVAM_API_KEY` | Your Sarvam key |
   | `APP_PASSCODE` | A new passcode, only for you, with at least 8 characters |
   | `PUBLIC_CALLS_PER_DAY` | For example `15` |
   | `USAGE_FILE` | `/data/usage.json` |
   | `TURN_KEY_ID` and `TURN_KEY_API_TOKEN` | From step 1 |

4. Deploy, and create a public domain for port `8080` in the network settings.
5. Make one call with the operator on another network, such as a phone on mobile data.

**Who can call:** without the passcode, each visitor gets 3 calls a day, and 2 public
calls can run at once. `PUBLIC_CALLS_PER_DAY` is the limit for everyone together. Set it
to `0` to stop public calls. The passcode has no daily limit.

**Another host?** It must run a Docker image, keep one folder between restarts, and send
the visitor's address in the `X-Real-IP` header. Without that header, all visitors share
one visitor's limit. Run only one copy, because calls are kept in memory.

</details>

<details>
<summary><b>Call a real phone</b></summary>

Pukaar can also ring a phone through [Vobiz](https://vobiz.ai), an Indian phone service.
It needs a public address, so it doesn't work on your own computer alone.

| Variable | Value |
| --- | --- |
| `VOBIZ_AUTH_ID` and `VOBIZ_AUTH_TOKEN` | From the Vobiz console |
| `VOBIZ_PHONE_NUMBER` | The number that Pukaar calls from, such as `+918000000000` |
| `PUBLIC_URL` | The address of your live link, with `https://` |
| `PHONE_CONTACTS` | The only phones it may call: `My phone:+919800000000,Riya:+919811111111` |

Set all five, or none. **Only calls set up with the passcode can ring a phone,** and only the
contacts in that list. The page shows their names, never their numbers. There's one phone
call at a time, and at most 25 a day.

Only add people who agreed to a test call. India has strict rules for automated calls, so
check them before you call a business.

</details>

<details>
<summary><b>Run the checks</b></summary>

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

</details>

## Credits

I started Pukaar on December 25, 2026, for the Sarvam Year-End Hackathon. I'm building it
with help from Claude Code. Every name, address and number in this repo is made up.
