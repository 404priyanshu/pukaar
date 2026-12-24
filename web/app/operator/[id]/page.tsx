"use client";

import { useParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { getOperatorState, messageOf } from "@/lib/api";
import { type VoiceCall, joinCall } from "@/lib/voice";

type Step = "loading" | "ready" | "joining" | "talking" | "ended" | "closed";

function explain(problem: unknown): string {
  if (problem instanceof DOMException) {
    if (problem.name === "NotAllowedError") return "Please allow the microphone, then try again.";
    if (problem.name === "NotFoundError") return "No microphone was found.";
  }
  return messageOf(problem);
}

export default function OperatorPage() {
  const { id } = useParams<{ id: string }>();
  const [step, setStep] = useState<Step>("loading");
  const [error, setError] = useState("");
  const speaker = useRef<HTMLAudioElement>(null);
  const call = useRef<VoiceCall | null>(null);

  useEffect(() => {
    getOperatorState(id).then(
      (state) => setStep(state.status === "waiting" && !state.link_expired ? "ready" : "closed"),
      (problem) => {
        setError(messageOf(problem));
        setStep("closed");
      },
    );
    return () => call.current?.hangUp();
  }, [id]);

  async function join() {
    setStep("joining");
    setError("");
    try {
      call.current = await joinCall(id, speaker.current!, () => setStep("ended"));
      setStep("talking");
    } catch (problem) {
      setError(explain(problem));
      setStep("ready");
    }
  }

  return (
    <div className="stack">
      <audio ref={speaker} />
      {step === "loading" && <h1>Loading…</h1>}
      {step === "closed" && (
        <>
          <h1>This link is not open</h1>
          <p className="lead">{error || "It was already used or has expired. Ask for a new one."}</p>
        </>
      )}
      {(step === "ready" || step === "joining") && (
        <>
          <h1>You are the helpline operator</h1>
          <p className="lead">
            An AI assistant will call you in Hindi with an electricity complaint. This is a demo, and
            your words are written down for the caller.
          </p>
          <ol>
            <li>Use headphones if you can.</li>
            <li>Ask for the name, address and consumer number.</li>
            <li>Give a made-up complaint number, and check it when it is read back.</li>
            <li>Say when the problem will be fixed.</li>
          </ol>
          {error && <p role="alert">{error}</p>}
          <button disabled={step === "joining"} onClick={join}>
            {step === "joining" ? "Connecting…" : "Answer the call"}
          </button>
        </>
      )}
      {step === "talking" && (
        <>
          <h1>You are on the call</h1>
          <p className="lead">The call ends by itself after 3 minutes.</p>
          <button className="end" onClick={() => call.current?.hangUp()}>
            End the call
          </button>
        </>
      )}
      {step === "ended" && (
        <>
          <h1>The call has ended</h1>
          <p className="lead">Thank you. You can close this page.</p>
        </>
      )}
    </div>
  );
}
