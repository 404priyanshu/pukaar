# Decisions

A few lines for each real choice, newest last.

## 2026-12-25: One repo, two folders

The server lives in `server/` and the web page in `web/`. There are no
microservices. The project is small, and one repo is easier to run and review.

## 2026-12-25: Pipecat with Sarvam

Pipecat runs the voice pipeline, and Sarvam provides speech to text, the
language model and the voice. Sarvam is built for Indian languages, and using
one provider means one API key.

## 2026-12-25: Local WebRTC for audio

Audio goes straight between the browser and the server. This needs no phone
provider or hosted audio service, so there are no extra accounts or costs.

## 2026-12-25: Voice model set by an environment variable

The voice can change without a code change. The default is `bulbul:v4-flash`. If
another voice is set, the server makes it say one word before each call. If there
is no sound, the call uses the default. A voice that fails in the middle of a
call is not replaced. The call ends instead.

## 2026-12-25: Time limit and passcode

Each call ends after 3 minutes. Writing a brief, starting a call and seeing a
result need a passcode. Both keep API costs under control. The operator has no
passcode. Their link is hard to guess, works for one call and expires after 30
minutes.

## 2026-12-25: Sarvam decides when the operator has finished speaking

Sarvam's speech to text already detects speech, and its docs advise against
adding a second detector. The pause length stays at Sarvam's default because
people pause while reading out numbers. We will tune it after test calls.

## 2026-12-25: Reasoning is off for the language model

With reasoning on, the model can stay silent for several seconds before it
replies. That is too long on a call.

## 2026-12-25: Fixed lines are not written by the model

The opening line and the "can you hear me" line are fixed text. The consumer
number is turned into Hindi digit words in code. This keeps them the same on
every call.

## 2026-12-25: Code checks the complaint number, not the model

The language model suggests a complaint number. Code then checks the transcript:
the operator said it, the agent read it back, and the operator said yes. If a
step is missing, the card says "Needs you". This can reject a correct number,
but a wrong number is worse.

## 2026-12-25: The follow-up date must come from the operator's words

The model points to the operator's exact words, and code turns them into a date.
Vague words such as "soon" give no date.

## 2026-12-25: Calls are kept in memory

There is no database. Calls and transcripts are gone when the server stops. That
is enough for a demo and keeps no personal data.

## 2026-12-25: Logs leave out the conversation

Pipecat's debug logs print every word of a call, so only important events are
logged. The API key, the passcode and any voice set in `.env` are hidden.

## 2026-12-25: A broken call ends early

If the agent should speak but stays silent for 8 seconds, the call ends. It also
ends when a Sarvam connection is lost and cannot be opened again. One rule covers
a stuck model, a silent voice and a lost connection. A number that was confirmed
before the problem still counts.

## 2026-12-25: The design is two voices

A call is two people talking, so the page has two colours. Pukaar is pink and speaks from
the left. The operator is teal and speaks from the right. The page glows on the side of
the person who spoke last, and on both sides when they agree on the number. There is one
theme and no dark mode, so the product looks the same everywhere.

## 2026-12-25: The number is an outline until the operator says yes

The page shows the complaint number during the call, with one tick for each step: the
operator said it, Pukaar read it back, the operator said yes. Code finds the number in the
transcript, not the model. When it is not sure which number it heard, it shows nothing,
because a wrong tick is worse than a late one. After the call, the result card decides.

## 2026-12-25: The user checks the Hindi before the call

A user who writes in Tamil may not read Hindi, so a wrong translation would go unnoticed.
Before the call, the page shows what Pukaar will say, translated back from the Hindi alone.
Changing a detail means checking it again. The numbers in the Hindi must match the numbers
that the user wrote, or there is no call.

## 2026-12-25: Two models translate

We compared both on made-up complaints and call lines. Sarvam 105B kept the meaning of
spoken lines and took about 0.3 seconds. Mayura took about 1.5 seconds and sometimes changed
the meaning, for example "since 8 last night" became "since 2009". Mayura was right on the
short written sentences of the result card, so it translates the card.

## 2026-12-25: Translations are only for reading

The number and date checks always use the Hindi words of the call. If a translated line has
a number that nobody said, the page shows only the Hindi. If translation stops working, the
call goes on without it.

## 2026-12-25: A live link needs a daily limit

Anyone can try the live link without a passcode, so strangers could use up the Sarvam
credits. There is a limit for each day, for each visitor and for calls at the same time. A
call counts when the operator joins, because only then does it cost anything. A waiting call
holds its place. The count is saved in a file, because a host can restart the server at any
time. The file has only times, not who called. The limit for each visitor uses an address
that can be faked, so the limit for everyone is the one that protects the credits.

## 2026-12-25: Each call has its own key

The operator link has the call's id. Without a passcode, the operator could have used that
id to open the caller's page. Now only the browser that set up the call gets the key to it.
Calls are deleted after a day.

## 2026-12-25: One image, and a relay for the audio

The web page and the server run in one Docker image, so there is one link and one place for
the secrets. Most hosts only let web traffic in, and WebRTC audio cannot get through. So
both sides connect out to Cloudflare's TURN relay, and the server uses the normal HTTPS
port. On one computer there is no relay, and audio still goes straight across. We chose this
over sending audio through a WebSocket, because the tested voice code stays the same.
