"use client";

import Image from "next/image";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { getOperatorState, messageOf } from "@/lib/api";
import { type VoiceCall, joinCall } from "@/lib/voice";
import {
  IconAlertCircle,
  IconArrowRight,
  IconCheck,
  IconClock,
  IconHeadphones,
  IconMic,
  IconPhone,
  IconPhoneOff,
  IconShieldCheck,
} from "../../icons";
import { Hero, clock } from "../../sheet";

type Step = "loading" | "ready" | "joining" | "talking" | "ended" | "closed";

function explain(problem: unknown): string {
  if (problem instanceof DOMException) {
    if (problem.name === "NotAllowedError") return "Please allow the microphone, then try again.";
    if (problem.name === "NotFoundError") return "No microphone was found.";
  }
  return messageOf(problem);
}

const GUIDE_ITEMS = [
  {
    step: "01",
    text: "Use headphones if you can so Pukaar doesn't hear itself.",
    icon: <IconHeadphones size={15} />,
  },
  {
    step: "02",
    text: "Ask for the name, address and consumer number.",
    icon: <IconMic size={15} />,
  },
  {
    step: "03",
    text: "Give a made-up complaint number, and verify it when read back.",
    icon: <IconShieldCheck size={15} />,
  },
  {
    step: "04",
    text: "Say when the problem will be fixed.",
    icon: <IconClock size={15} />,
  },
];

export default function OperatorPage() {
  const { id } = useParams<{ id: string }>();
  const [step, setStep] = useState<Step>("loading");
  const [error, setError] = useState("");
  const [cutShort, setCutShort] = useState(false);
  const [elapsed, setElapsed] = useState(0);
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

  useEffect(() => {
    if (step !== "talking") return;
    const startedAt = Date.now();
    const timer = setInterval(() => {
      setElapsed(Math.floor((Date.now() - startedAt) / 1000));
    }, 1000);
    return () => {
      clearInterval(timer);
      setElapsed(0);
    };
  }, [step]);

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
      {step === "loading" && (
        <Hero operator title="Loading…">
          <div className="loading-strip">
            <span className="eq-wave teal" aria-hidden="true">
              <i />
              <i />
              <i />
            </span>
            <p className="muted">Checking operator link</p>
          </div>
        </Hero>
      )}

      {step === "closed" && (
        <Hero
          operator
          title="This link is not open"
          eyebrow={
            <span className="status-badge teal">
              <IconClock size={13} />
              Link unavailable
            </span>
          }
        >
          <p className="hero-lead">
            {error || "It was already used or has expired. Ask the caller for a new one."}
          </p>
          <Link href="/" className="btn-primary teal">
            <span>Go to Pukaar home</span>
            <IconArrowRight size={16} />
          </Link>
        </Hero>
      )}

      {(step === "ready" || step === "joining") && (
        <Hero
          operator
          title="You are the helpline operator"
          eyebrow={
            <span className="status-badge teal">
              <IconHeadphones size={13} />
              Helpline Operator
            </span>
          }
        >
          <p className="hero-lead">
            An AI assistant will call you in Hindi with an electricity complaint. This is a demo, and
            your words are written down for the caller.
          </p>

          <div className="operator-card">
            <div className="operator-art-wrap">
              <Image
                src="/images/operator-studio.jpg"
                alt=""
                width={640}
                height={360}
                priority
                className="operator-art"
              />
            </div>

            <ol className="guide-grid">
              {GUIDE_ITEMS.map(({ step: num, text, icon }) => (
                <li key={num}>
                  <div className="guide-head">
                    <span className="guide-num mono">{num}</span>
                    <span className="guide-icon">{icon}</span>
                  </div>
                  <p>{text}</p>
                </li>
              ))}
            </ol>

            {error && (
              <div className="banner banner-error" role="alert">
                <IconAlertCircle size={16} />
                <span>{error}</span>
              </div>
            )}

            <div className="operator-actions">
              <button
                type="button"
                className="btn-primary teal"
                disabled={step === "joining"}
                onClick={join}
              >
                {step === "joining" ? (
                  <>
                    <span className="spinner" aria-hidden="true" />
                    <span>Connecting…</span>
                  </>
                ) : (
                  <>
                    <IconPhone size={17} />
                    <span>Answer the call</span>
                  </>
                )}
              </button>
            </div>
          </div>
        </Hero>
      )}

      {step === "talking" && (
        <Hero
          operator
          title="You are on the call"
          eyebrow={
            <span className="live-mic-pill">
              <span className="dot-teal-live" aria-hidden="true" />
              <IconMic size={13} />
              <span>Live</span>
              <span className="sep">·</span>
              <span className="mono">{clock(elapsed)}</span>
            </span>
          }
        >
          <div className="operator-card talking">
            <ol className="guide-grid compact">
              {GUIDE_ITEMS.slice(1).map(({ step: num, text, icon }) => (
                <li key={num}>
                  <div className="guide-head">
                    <span className="guide-num mono">{num}</span>
                    <span className="guide-icon">{icon}</span>
                  </div>
                  <p>{text}</p>
                </li>
              ))}
            </ol>

            <div className="operator-footer">
              <p className="intro-note">
                <IconClock size={14} />
                <span>The call ends automatically after 3 minutes.</span>
              </p>
              <button
                type="button"
                className="btn-danger"
                onClick={() => call.current?.hangUp()}
              >
                <IconPhoneOff size={16} />
                <span>End the call</span>
              </button>
            </div>
          </div>
        </Hero>
      )}

      {step === "ended" && (
        <Hero
          operator
          title={cutShort ? "The call was cut short" : "The call has ended"}
          eyebrow={
            <span className={`status-badge ${cutShort ? "alert" : "teal"}`}>
              {cutShort ? <IconAlertCircle size={13} /> : <IconCheck size={13} />}
              {cutShort ? "Interrupted" : "Completed"}
            </span>
          }
        >
          <p className="hero-lead">
            {cutShort
              ? "There was a technical problem. To try again, ask the caller for a new link."
              : "Thank you for helping test Pukaar. You can close this page."}
          </p>
        </Hero>
      )}
    </>
  );
}
