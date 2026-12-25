# Why Pukaar works this way

The main choices behind Pukaar, and the reason for each. They were made on December 25,
2026, unless a date is given.

**The short version**

- A wrong complaint number is worse than no number, so code checks it, not the AI.
- You see what Pukaar will say before it says it.
- A call that goes wrong ends early and tells you.
- Keep little: no database, no recordings, no conversations in the logs.

## Getting the number right

**Code checks the number, not the model.** The model only suggests a number. Code then
looks in the transcript for three things: the operator said it, Pukaar read it back, and
the operator said yes. If one is missing, the result says "Needs you". This can reject a
correct number, and that's the better mistake to make.

**Code also reads the number back.** In a test call, the model read back the consumer number
instead of the new complaint number. Now code finds the number in what the operator said and
speaks that line itself. The model only does it when code isn't sure which number it heard.

**The live number stays an outline until the operator says yes.** Each step gets a tick
as it happens. If the code isn't sure which number it heard, it shows nothing, because a
wrong tick is worse than a late one. After the call, the final result decides.

**The follow-up date comes from the operator's own words.** The model points to the exact
words, and code turns them into a date. Vague words such as "soon" give no date.

## The conversation

**Pipecat runs the call, and Sarvam does the listening, thinking and speaking.** Sarvam is
built for Indian languages, and one provider means one API key.

**Some lines are fixed.** The opening line and "can you hear me?" are not written by the
model. Code turns the consumer number into Hindi digit words. They come out the same on
every call.

**The model doesn't stop to reason.** With reasoning on, it can go silent for several
seconds. That's too long on a phone call.

**Sarvam decides when the operator has finished speaking.** Its docs advise against adding
a second detector. The pause length stays at the default, because people pause while they
read out numbers. We'll tune it after test calls.

**A broken call ends early.** If Pukaar should speak but stays silent for 8 seconds, the
call ends. It also ends when a lost Sarvam connection can't be opened again. A number
confirmed before the problem still counts.

**The voice can change without a code change.** It's set by an environment variable. A
different voice has to say one word before each call. If there's no sound, the call uses
the default, `bulbul:v4-flash`. A voice that fails in the middle of a call isn't replaced.
The call ends instead.

**Pukaar hangs up after its own goodbye** *(December 26, 2026)*. It waits two seconds for a last
word, and a new question keeps the call open. Only a "नमस्ते" that comes with thanks counts, because
the call also starts with one. Before that, code asks when the problem will be fixed, if nobody
said it. The model sometimes forgot.

## Languages

**You check the Hindi before the call.** Someone who writes in Tamil may not read Hindi, so
a wrong translation would go unnoticed. The page shows what Pukaar will say, translated
back from the Hindi alone. Change a detail, and you check it again. If a number in the Hindi
doesn't match what you wrote, there's no call.

**Two models translate.** We compared them on made-up complaints and call lines. Sarvam 105B
kept the meaning of spoken lines and took about 0.3 seconds. Mayura took about 1.5 seconds
and sometimes changed the meaning: "since 8 last night" became "since 2009". So 105B translates
the call and its summary. Mayura turned a power cut into "non-payment of electricity" there, so
it only translates the short, fixed notes on the result.

**Translations are only for reading.** The number and date checks always use the Hindi. If a
translated line has a number nobody said, you see only the Hindi. If translation stops
working, the call goes on without it.

## Privacy

**Calls are kept in memory.** There's no database. Calls and transcripts are gone after a
day, or when the server stops. That's enough for a demo.

**Logs leave out the conversation.** Pipecat's debug logs print every word of a call, so only
important events are logged. The API key, the passcode and any voice set in `.env` are
hidden.

**Each call has its own key.** The operator's link contains the call's id. Without a passcode,
that id could have opened the caller's page too. Now only the browser that set up the call
has the key to it.

## Cost and going online

**Calls are short, and starting one needs a passcode.** Each call ends after 3 minutes. The
operator needs no passcode, because their link is hard to guess, works once and expires after
30 minutes.

**Public calls have a daily limit.** Anyone can try a live link without a passcode, so
strangers could use up the Sarvam credits. There's a limit for each day, for each visitor and
for calls at the same time. A call counts once the operator joins, because only then does it
cost much. A waiting call holds its place.

**The daily count is saved in a file.** A host can restart the server at any time. The file has
only times, not who called. A visitor's address can be faked, so the limit for everyone is the
one that protects the credits.

**Audio goes straight between the browser and the server.** On one computer, WebRTC needs no
phone provider, no extra account and no extra cost.

**Online, the audio goes through a relay.** Most hosts only let web traffic in, and WebRTC can't
get through. So both sides connect out to Cloudflare's TURN relay. We chose this over sending
audio through a WebSocket, because the tested voice code stays the same.

## The live demo

**Anyone can watch a call, and an AI plays the helpline** *(December 26, 2026)*. Before, a visitor
needed a friend to play the operator, and most people would leave. Pukaar's side is the real thing:
it hears the operator through speech to text and doesn't know that it's a demo. The operator
follows simple rules. It gives a wrong number first and then corrects it, because catching that is
what Pukaar is for. The number is new each time.

**If a live call isn't possible, the page plays a recorded one** *(December 26, 2026)*. It says that
it's a recording. Live demo calls have their own daily limits, and end when nobody listens.

**The line moves with the real sound** *(December 26, 2026)*. Hindi letters hang from a line on top.
On the call page that line runs between the two names and is the phone line. It moves with the loudness
of each voice, not with a loop.

## Calling real phones

**Pukaar can only call phones on a fixed list** *(December 26, 2026)*. The list is in the
server's settings, and the page sends a name, never a number. Without that, anyone who got the
passcode could use Pukaar to call strangers. Public visitors can't ring a phone at all.

**Vobiz carries the phone calls** *(December 26, 2026)*. It gives Indian numbers to individuals
and sends the call's audio over a WebSocket. So the same voice code works on the phone and in the
browser. Twilio's free trial blocks that kind of audio.

## Design and code

**The design is two voices.** Pukaar is pink and speaks from the left. The operator is teal and
speaks from the right. The page glows on the side that spoke last, and on both sides when they
agree on the number. There's one theme and no dark mode, so it looks the same everywhere.

**One repo, two folders.** The server is in `server/` and the web page is in `web/`. The project
is small, so there are no microservices.

**One Docker image for both.** That means one link, and one place for the secrets.
