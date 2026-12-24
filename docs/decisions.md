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

The voice can change without a code change. If the variable is empty, the
server will use a default model.

## 2026-12-25: Time limit and passcode

Each session will end after 3 minutes, and starting one will need a passcode.
Both keep API costs under control if the link gets shared.
