"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { ArrowLeft, CircleHelp, X, Play, LoaderCircle, ArrowUpRight } from "lucide-react";
import { createDemo, messageOf, saveCallKey, savedPasscode } from "@/lib/api";
import { allowSound } from "@/lib/listen";

function Signal() {
  return (
    <svg
      className="signal"
      viewBox="0 0 40 40"
      fill="none"
      stroke="currentColor"
      strokeWidth="5.7"
      strokeLinecap="round"
      aria-hidden
    >
      <path d="M4 17v7" />
      <path d="M12 10v20" />
      <path d="M20 4v32" />
      <path d="M28 13v14" />
      <path d="M36 17v6" />
    </svg>
  );
}

export function LiveDemo({ passcode }: { passcode?: string }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const router = useRouter();
  async function watchCall() {
    setError("");
    setBusy(true);
    try {
      allowSound();
      const { id, key } = await createDemo(passcode ?? savedPasscode());
      saveCallKey(id, key);
      router.push(`/calls/${id}`);
    } catch (e) {
      if (passcode === undefined) router.push("/demo");
      else {
        setError(messageOf(e));
        setBusy(false);
      }
    }
  }
  return (
    <>
      <button className="pill dark" disabled={busy || passcode === ""} onClick={watchCall}>
        {busy ? (
          <LoaderCircle className="spin" size={15} />
        ) : (
          <Play size={13} fill="currentColor" />
        )}
        {busy ? "Connecting…" : "Live demo"}
      </button>
      {error && <p role="alert">{error}</p>}
    </>
  );
}

function Guide() {
  const dialog = useRef<HTMLDialogElement>(null);
  return (
    <>
      <button
        className="guide-trigger"
        onClick={() => dialog.current?.showModal()}
        aria-label="How it works"
      >
        <CircleHelp size={17} />
        <span>How it works</span>
      </button>
      <dialog
        ref={dialog}
        className="guide"
        aria-labelledby="guide-title"
        onClick={(event) => {
          if (event.target === dialog.current) dialog.current.close();
        }}
      >
        <div>
          <button className="close" onClick={() => dialog.current?.close()} aria-label="Close">
            <X size={18} />
          </button>
          <Signal />
          <h2 id="guide-title">How Pukaar works</h2>
          <p>
            Pukaar makes an electricity complaint call on your behalf. This demo never dials a
            utility company.
          </p>
          <ol>
            <li>
              Explore Call, Missed call, SMS or WhatsApp for a simulated billing issue. Send a
              sample receipt and choose where you want the result.
            </li>
            <li>
              On Web, write in any of 11 languages. Use made-up details and check the brief before
              Pukaar speaks.
            </li>
            <li>
              Invite a friend to play the operator through a one-time link. Follow the Hindi
              conversation in your language.
            </li>
            <li>
              Pukaar reads back the complaint number. Code checks the transcript for confirmation
              and a follow-up date.
            </li>
          </ol>
          <p>
            Short on time? The live demo uses a simulated operator. If live calls are unavailable,
            you’ll see the recording.
          </p>
          <Link href="/phone" onClick={() => dialog.current?.close()}>
            Try the call and WhatsApp demo <ArrowUpRight size={16} />
          </Link>
          <Link href="/demo" onClick={() => dialog.current?.close()}>
            Watch the recorded call <ArrowUpRight size={16} />
          </Link>
          <small>
            Built with Sarvam 105B, Saaras, Bulbul and Mayura for the Sarvam Year-End Hackathon.
          </small>
        </div>
      </dialog>
    </>
  );
}

export function Header() {
  const path = usePathname();
  return (
    <header className="shell mast">
      <Link className="wordmark" href="/" aria-label="Pukaar home">
        <Signal />
        Pukaar
      </Link>
      {path === "/" ? (
        <nav aria-label="Main">
          <Guide />
          <LiveDemo />
        </nav>
      ) : (
        <Link className="back" href="/">
          <ArrowLeft size={16} /> Back home
        </Link>
      )}
    </header>
  );
}
