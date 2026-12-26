"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import type { Brief, NumberCheck } from "@/lib/api";
import {
  BrandMark,
  IconCheck,
  IconCopy,
  IconFileText,
  IconHash,
  IconMapPin,
  IconRadio,
  IconUser,
  IconZap,
} from "./icons";
import { type LineState, VoiceLine } from "./voice-line";

export const clock = (seconds: number) =>
  `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;

function Head({
  operator = false,
  children,
}: {
  operator?: boolean;
  children?: React.ReactNode;
}) {
  return (
    <header className="head">
      <Link href="/" className="brand" aria-label="Pukaar home">
        <BrandMark className={operator ? "brand-mark operator" : "brand-mark"} size={30} />
        <span className="brand-wordmark">
          <span className="brand-hi" lang="hi">पुकार</span>
          <span className="brand-en">Pukaar</span>
        </span>
      </Link>
      {children && <div className="head-right">{children}</div>}
    </header>
  );
}

/** A page with a headline and primary task. The operator's pages shift to peacock teal. */
export function Hero({
  title,
  operator = false,
  wide = false,
  eyebrow,
  headerRight,
  children,
}: {
  title: React.ReactNode;
  operator?: boolean;
  wide?: boolean;
  eyebrow?: React.ReactNode;
  headerRight?: React.ReactNode;
  children?: React.ReactNode;
}) {
  const classes = ["page", operator && "for-operator", wide && "is-wide"].filter(Boolean).join(" ");
  return (
    <div className={classes}>
      <Head operator={operator}>{headerRight}</Head>
      {wide ? (
        <div className="hero-wide">
          {children}
        </div>
      ) : (
        <div className="hero">
          {eyebrow && <div className="eyebrow">{eyebrow}</div>}
          <h1 aria-live="polite">{title}</h1>
          {children}
        </div>
      )}
    </div>
  );
}

/** The call console. Keeps a steady layout from connecting through result so nothing jumps.
    Both names hang from the shirorekha phone line above the live status pill. */
export function Sheet({
  title,
  seconds,
  line,
  children,
}: {
  title: string;
  seconds?: number;
  line: LineState;
  children: React.ReactNode;
}) {
  const isLive = line.live && !line.recorded;
  return (
    <div className="page sheet">
      <header className="line-head">
        <div className="voice-bar">
          <Link href="/" className="voice-anchor is-agent" aria-label="Pukaar home">
            <BrandMark size={26} className="brand-mark" />
            <span className="voice-name-stack">
              <span className="voice-hi" lang="hi">पुकार</span>
              <span className="voice-sub">Pukaar</span>
            </span>
          </Link>
          <VoiceLine state={line} />
          <div className="voice-anchor is-operator">
            <span className="voice-name-stack align-right">
              <span className="voice-hi" lang="hi">हेल्पलाइन</span>
              <span className="voice-sub">Helpline</span>
            </span>
          </div>
        </div>
        <p className="sr-only">Pukaar and the helpline</p>
        <div className="state" data-agreed={line.agreed ? "true" : undefined}>
          {isLive && <span className="live-dot" aria-hidden="true" />}
          {line.recorded && (
            <span className="state-chip">
              <IconRadio size={13} />
              Recorded
            </span>
          )}
          <h1 aria-live="polite">{title}</h1>
          {seconds !== undefined && (
            <>
              <span className="state-sep" aria-hidden="true" />
              <p className="time" role={line.live ? "timer" : undefined}>
                <span className="sr-only">Call time </span>
                {clock(seconds)}
              </p>
            </>
          )}
        </div>
      </header>
      <div className="frame">{children}</div>
    </div>
  );
}

export function Field({
  label,
  icon,
  children,
}: {
  label: string;
  icon?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <div className="field">
      <span className="label">
        {icon}
        <span>{label}</span>
      </span>
      {children}
    </div>
  );
}

export function FilledBrief({ brief, lang }: { brief: Brief; lang?: string }) {
  return (
    <aside className="side" aria-label="Call brief">
      <div className="dossier-head">
        <span className="dossier-title">Call brief</span>
        <span className="dossier-tag">
          <IconZap size={12} />
          Electricity
        </span>
      </div>
      <div className="dossier-fields">
        <Field label="Name" icon={<IconUser size={13} />}>
          <p lang={lang}>{brief.caller_name}</p>
        </Field>
        <Field label="Consumer number" icon={<IconHash size={13} />}>
          <p className="digits mono">{brief.consumer_number}</p>
        </Field>
        <Field label="Address" icon={<IconMapPin size={13} />}>
          <p lang={lang}>{brief.address}</p>
        </Field>
        <Field label="Problem" icon={<IconFileText size={13} />}>
          <p lang={lang}>{brief.problem}</p>
        </Field>
      </div>
    </aside>
  );
}

const STEPS = [
  { key: "said", text: "The operator said it", who: "operator" },
  { key: "read_back", text: "Pukaar read it back", who: "agent" },
  { key: "confirmed", text: "The operator said yes", who: "operator" },
] as const;

/** Architectural Verification Dock. The number stays outlined until the operator says yes,
    then locks into solid dark-ink tiles with one-click copy. */
export function NumberRow({ check, missing }: { check: NumberCheck; missing: boolean }) {
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => setCopied(false), 2200);
    return () => clearTimeout(timer);
  }, [copied]);

  const badge = check.confirmed
    ? { label: "Verified 3×", cls: "verify-badge is-confirmed" }
    : check.number
      ? { label: "Verifying…", cls: "verify-badge is-pending" }
      : missing
        ? { label: "Unconfirmed", cls: "verify-badge is-missing" }
        : { label: "Listening", cls: "verify-badge is-idle" };

  function copyNumber() {
    if (!check.number) return;
    navigator.clipboard.writeText(check.number).then(
      () => setCopied(true),
      () => setCopied(false),
    );
  }

  return (
    <div className={`number-row ${check.confirmed ? "is-confirmed" : ""}`}>
      <div className={`complaint-number ${check.confirmed ? "confirmed" : ""}`}>
        <div className="number-head">
          <span className="label">Complaint number</span>
          <span className={badge.cls}>
            {check.confirmed && <IconCheck size={12} />}
            {badge.label}
          </span>
        </div>

        <div className="number-display">
          {check.number ? (
            <>
              <span className="sr-only">
                {check.number}, {check.confirmed ? "confirmed" : "not confirmed yet"}
              </span>
              <div
                className="tiles"
                aria-hidden="true"
                style={{ "--count": check.number.length } as React.CSSProperties}
              >
                {[...check.number].map((character, i) => (
                  <span key={`${i}${character}`} style={{ "--i": i } as React.CSSProperties}>
                    {character}
                  </span>
                ))}
              </div>
              {check.confirmed && (
                <button
                  type="button"
                  className={`copy-num-btn ${copied ? "is-copied" : ""}`}
                  onClick={copyNumber}
                  aria-label="Copy complaint number"
                >
                  {copied ? <IconCheck size={15} /> : <IconCopy size={15} />}
                  <span>{copied ? "Copied" : "Copy"}</span>
                </button>
              )}
            </>
          ) : missing ? (
            <p className="no-number red">Not confirmed</p>
          ) : (
            <p className="no-number">Appears when the operator says it</p>
          )}
        </div>
      </div>

      <ol className="steps">
        {STEPS.map(({ key, text, who }) => {
          const done = check[key];
          return (
            <li key={key} className={done ? "ticked" : undefined} data-who={who}>
              <span className="step-node" aria-hidden="true">
                <svg viewBox="0 0 24 24">
                  <circle cx="12" cy="12" r="10.5" />
                  {done && <path d="M7.2 12.4l3.3 3.3 6.5-6.9" />}
                </svg>
              </span>
              <span className="step-label">
                {text}
                <span className="sr-only">{done ? ": done" : ": not yet"}</span>
              </span>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
