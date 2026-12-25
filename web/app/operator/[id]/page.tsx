"use client";

import { useParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { getOperatorState, messageOf } from "@/lib/api";
import { type VoiceCall, joinCall } from "@/lib/voice";
import { Hero } from "../../sheet";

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
  const [cutShort, setCutShort] = useState(false);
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

  function end() {
    setStep("ended");
    getOperatorState(id).then(
      (state) => setCutShort(state.cut_short),
      () => setCutShort(true),
    );
  }

  async function join() {
    setStep("joining");
    setError("");
    try {
      call.current = await joinCall(id, speaker.current!, end);
      setStep("talking");
    } catch (problem) {
      setError(explain(problem));
      setStep("ready");
    }
  }

  return (
    <>
      <audio ref={speaker} />
      {step === "loading" && <Hero operator title="Loading…" />}
      {step === "closed" && (
        <Hero operator title="This link is not open">
          <p>{error || "It was already used or has expired. Ask for a new one."}</p>
        </Hero>
      )}
      {(step === "ready" || step === "joining") && (
        <Hero operator title="You are the helpline operator">
          <p>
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
        </Hero>
      )}
      {step === "talking" && (
        <Hero operator title="You are on the call">
          <ol>
            <li>Ask for the name, address and consumer number.</li>
            <li>Give a made-up complaint number, and check it when it is read back.</li>
            <li>Say when the problem will be fixed.</li>
          </ol>
          <p>The call ends by itself after 3 minutes.</p>
          <button className="end" onClick={() => call.current?.hangUp()}>
            End the call
          </button>
        </Hero>
      )}
      {step === "ended" && (
        <Hero operator title={cutShort ? "The call was cut short" : "The call has ended"}>
          <p>
            {cutShort
              ? "There was a technical problem. To try again, ask for a new link."
              : "Thank you. You can close this page."}
          </p>
        </Hero>
      )}
    </>
  );
}
